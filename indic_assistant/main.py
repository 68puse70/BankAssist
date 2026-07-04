import re
import time
import uuid
import sys
import numpy as np
import traceback
import torch
import requests
from typing import Optional
from pathlib import Path

# Reconfigure stdout/stderr on Windows to prevent UnicodeEncodeError for Indic text
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger
from indic_assistant.speech.microphone import MicrophoneStream
from indic_assistant.speech.vad import VADManager
from indic_assistant.speech.stt import SpeechToText
from indic_assistant.translation.translator import Translator
from indic_assistant.utils.audio import AudioPlayer
from indic_assistant.tts.factory import get_tts_engine
from indic_assistant.memory.manager import MemoryManager
from indic_assistant.storage.db import DatabaseManager

def strip_markdown(text: str) -> str:
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    text = re.sub(r'(?<!\*)\*(?!\*)(.+?)\*(?!\*)', r'\1', text)
    text = re.sub(r'(?<!_)_(?!_)(.+?)_(?!_)', r'\1', text)
    text = re.sub(r'~~(.+?)~~', r'\1', text)
    text = re.sub(r'`(.+?)`', r'\1', text)
    text = re.sub(r'```[\s\S]*?```', '', text)
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    text = re.sub(r'!\[([^\]]*)\]\([^)]+\)', r'\1', text)
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^>\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^[-*+]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^\d+\.\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'^---+$', '', text, flags=re.MULTILINE)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

# Mapping of speaker names to optimal descriptive prompts
SPEAKER_DESCRIPTIONS = {
    "Rohit": "Rohit speaks Hindi at a moderate pace with a clear Indian accent and monotone tone. The recording is very high quality with no background noise.",
    "Madhur": "Madhur is a male speaker with a low-pitched, calm voice who speaks Hindi at a normal pace with a clear Indian accent. The recording is very high quality with no background noise.",
    "Aditi": "Aditi speaks Hindi at a normal pace in a calm, moderate-pitched voice with a clear Indian accent. The recording is very high quality with no background noise.",
    "Karan": "Karan speaks Hindi with a clear Indian accent in an engaging, high-pitched voice at a slightly faster pace than normal. The recording is very high quality with no background noise.",
    "Sushma": "Sushma speaks Hindi with a clear Indian accent in a soft, warm voice at a slightly faster pace than normal. The recording is very close with no background noise.",
}

class MultilingualAssistant:
    """Core orchestrator for the Multilingual AI Voice Assistant."""

    def __init__(self):
        Config.validate()
        
        self.session_id = f"session_{uuid.uuid4().hex[:8]}"
        self.db = DatabaseManager()
        self.memory = MemoryManager()
        self.translator = Translator()
        
        # TTS Engine (load first so we know the correct sampling rate)
        self.tts = get_tts_engine()
        
        # Audio Player (Playback)
        self.player = AudioPlayer(channels=1, sample_rate=self.tts.sampling_rate)
        
        # STT Engine
        self.stt = SpeechToText()
        
        # VAD Manager
        self.vad = VADManager(threshold=Config.VAD_THRESHOLD)
        
        # Microphone input stream (16kHz for VAD/STT)
        self.mic = MicrophoneStream(rate=Config.VAD_SAMPLING_RATE)
        
        # Cache speaker details
        self.speaker_desc = SPEAKER_DESCRIPTIONS.get(Config.TTS_SPEAKER, SPEAKER_DESCRIPTIONS["Rohit"])
        self.target_lang = Config.TTS_LANGUAGE
        self.source_lang = Config.STT_LANGUAGE

        # RAG Session Manager (Python integration mode)
        self.rag_session_manager = None
        if Config.RAG_ENABLED:
            if Config.RAG_INTEGRATION_MODE == "python":
                logger.info("Initializing RAG SessionManager (Python in-process mode)...")
                from app.conversation.session_manager import SessionManager
                self.rag_session_manager = SessionManager()
            elif Config.RAG_INTEGRATION_MODE == "api":
                logger.info(f"RAG voice integration enabled using API mode: {Config.RAG_API_URL}")

    def run(self):
        """Starts the main assistant orchestrator loop."""
        logger.info(f"=== Starting Multilingual Voice Assistant [Session ID: {self.session_id}] ===")
        print("\n=======================================================")
        print("Multilingual AI Voice Assistant is Ready.")
        print(f"Target Language: {self.target_lang.upper()} (Speaker: {Config.TTS_SPEAKER})")
        print("Speak into your microphone. Press Ctrl+C or type 'exit' to quit.")
        print("=======================================================\n")
        
        self.db.start_session(self.session_id)
        self.mic.start()
        
        try:
            # We iterate over microphone audio chunks in a loop
            for chunk in self.mic.get_audio_chunks():
                # 1. Skip VAD checks and discard mic input while assistant is speaking to prevent echo feedback loop
                if self.player.is_playing:
                    self.vad.reset()
                    continue

                # 2. Regular VAD processing when assistant is silent
                speech_segment = self.vad.process_chunk(chunk)
                if speech_segment is not None:
                    # User finished a sentence, process it
                    self.process_turn(speech_segment)

        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received.")
        except Exception as e:
            logger.error(f"Unexpected error in main orchestrator loop: {e}")
            logger.error(traceback.format_exc())
        finally:
            self.shutdown()

    def check_barge_in_chunk(self, chunk: bytes) -> bool:
        """Lightweight check to see if incoming audio chunk indicates speech during playback."""
        # Standard format is PCM16 (2 bytes per sample)
        # We perform simple energy check first (faster than running full VAD model on every single small chunk during playback)
        audio_data = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32768.0
        energy = np.sqrt(np.mean(audio_data**2))
        
        # If energy is high, confirm with Silero VAD
        if energy > 0.03: 
            tensor_chunk = torch.from_numpy(audio_data).to(self.vad.device)
            with torch.no_grad():
                prob = self.vad.model(tensor_chunk, self.vad.sampling_rate).item()
            return prob > self.vad.threshold
        return False

    def process_turn(self, speech_segment: np.ndarray):
        """Processes one complete speech turn from user input to assistant speech response."""
        start_time = time.time()
        errors = None
        retries = 0
        
        # Fallback values
        original_text = ""
        english_translation = ""
        llm_response = ""
        translated_response = ""
        confidence = None

        try:
            # 1. Speech to Text
            original_text = self.stt.transcribe(speech_segment, self.source_lang)
            if not original_text.strip():
                logger.info("Transcription was empty. Ignoring turn.")
                return

            print(f"\nUser [{self.source_lang}]: {original_text}")

            # 2. Translate to English
            english_translation = self.translator.translate_to_english(original_text, self.source_lang)
            logger.info(f"English translation: '{english_translation}'")

            # 3. Query RAG or LLM
            llm_prompt = english_translation  # Default for logging
            
            if Config.RAG_ENABLED:
                if Config.RAG_INTEGRATION_MODE == "python":
                    logger.info("Querying local RAG pipeline...")
                    state = self.rag_session_manager.process_message(
                        session_id=self.session_id,
                        user_id=Config.RAG_USER_ID,
                        message=english_translation
                    )
                    llm_response = state.get("final_answer", "")
                    conf_res = state.get("confidence_result")
                    confidence = conf_res.overall_confidence if conf_res else 0.0
                    llm_prompt = state.get("rewritten_query", english_translation)
                    
                    if state.get("should_refuse", False):
                        logger.warning(f"RAG pipeline refused query. Reason: {state.get('refusal_reason', 'unknown')}")
                else:
                    logger.info("Querying RAG FastAPI backend...")
                    try:
                        url = f"{Config.RAG_API_URL}/chat"
                        payload = {
                            "session_id": self.session_id,
                            "user_id": Config.RAG_USER_ID,
                            "message": english_translation,
                            "stream": False
                        }
                        response = requests.post(url, json=payload, timeout=180)
                        if response.status_code == 200:
                            data = response.json()
                            llm_response = data.get("answer", "")
                            confidence = data.get("confidence", 0.0)
                        else:
                            logger.error(f"RAG API returned status code {response.status_code}: {response.text}")
                            llm_response = "I'm sorry, I encountered an error connecting to the banking service."
                            errors = f"RAG API error status: {response.status_code}"
                    except Exception as e:
                        logger.error(f"Failed to query RAG API: {e}")
                        llm_response = "I'm sorry, I was unable to reach the banking service."
                        errors = str(e)
            else:
                logger.error("RAG pipeline is disabled. Non-RAG query mode is not supported.")
                llm_response = "I'm sorry, the bank assistant RAG connection is currently disabled."

            print(f"Assistant [en]: {llm_response}")

            # 4. Translate Response back to target Indian language
            clean_llm_response = strip_markdown(llm_response)
            translated_response = self.translator.translate_from_english(clean_llm_response, self.target_lang)
            print(f"Assistant [{self.target_lang}]: {translated_response}")

            # 5. Format response for natural speech before TTS
            from indic_assistant.speech.speech_formatter import format_for_tts
            speech_text = format_for_tts(translated_response, language=self.target_lang)

            # 6. Playback: TTS Engine synthesis (streams chunks to play callback)
            # This callback gets executed whenever a chunk of audio is ready
            def play_callback(audio_chunk):
                self.player.play(audio_chunk)

            self.tts.generate_streaming(speech_text, self.speaker_desc, play_callback)

        except Exception as e:
            errors = str(e)
            logger.error(f"Error processing interaction turn: {e}")
            logger.error(traceback.format_exc())
        finally:
            latency_ms = (time.time() - start_time) * 1000
            # Log turn incrementally in SQLite database
            self.db.log_interaction(
                session_id=self.session_id,
                original_text=original_text,
                english_translation=english_translation,
                llm_prompt=llm_prompt if 'llm_prompt' in locals() else english_translation,
                llm_response=llm_response,
                translated_response=translated_response,
                latency_ms=latency_ms,
                confidence=confidence,
                errors=errors,
                retries=retries
            )

    def shutdown(self):
        """Gracefully shuts down microphone, playback, and saves session summary on exit."""
        logger.info("Shutting down Assistant...")
        print("\nExiting Assistant...")
        
        # Stop recording
        try:
            self.mic.close()
        except Exception:
            pass

        # Stop playback
        try:
            self.player.close()
        except Exception:
            pass

        # Generate exit summary
        try:
            summary = None
            if Config.RAG_ENABLED:
                if Config.RAG_INTEGRATION_MODE == "python":
                    logger.info("Closing RAG session and generating summary locally...")
                    if self.rag_session_manager:
                        results = self.rag_session_manager.close_session(self.session_id)
                        summary = results.get("summary")
                else:
                    logger.info("Closing RAG session and generating summary via API...")
                    try:
                        url = f"{Config.RAG_API_URL}/session/{self.session_id}/close"
                        response = requests.post(url, timeout=90)
                        if response.status_code == 200:
                            summary = response.json().get("summary")
                        else:
                            logger.error(f"RAG summary API returned status code {response.status_code}")
                    except Exception as e:
                        logger.error(f"Failed to query RAG summary API: {e}")
            
            if not summary:
                logger.info("Falling back to default offline summary message...")
                summary = "Conversation session ended. (RAG summary service offline)"
            
            print("\n================ Session Summary ================")
            print(summary)
            print("=================================================")
            
            self.db.end_session(self.session_id, summary)
        except Exception as e:
            logger.error(f"Failed during exit summary generation: {e}")

        logger.info("Assistant shutdown complete.")

if __name__ == "__main__":
    assistant = MultilingualAssistant()
    assistant.run()
