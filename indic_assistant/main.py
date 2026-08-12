import re
import time
import uuid
import sys
import argparse
import requests
import traceback
import numpy as np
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
from indic_assistant.translation.translator import Translator
from indic_assistant.utils.audio import AudioPlayer
from indic_assistant.tts.factory import get_tts_engine
from indic_assistant.memory.manager import MemoryManager
from indic_assistant.storage.db import DatabaseManager
from indic_assistant.conversation.voice_loop import VoiceConversationLoop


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
        """Starts the main assistant orchestrator loop (text input)."""
        logger.info(f"=== Starting Multilingual Voice Assistant [Session ID: {self.session_id}] ===")
        print("\n=======================================================")
        print("Multilingual AI Voice Assistant is Ready.")
        print(f"Target Language: {self.target_lang.upper()} (Speaker: {Config.TTS_SPEAKER})")
        print("Type your question and press Enter. Type 'exit' to quit.")
        print("=======================================================\n")
        
        self.db.start_session(self.session_id)
        
        try:
            while True:
                try:
                    user_input = input(f"\nUser [{self.source_lang}] (or English): ")
                except (KeyboardInterrupt, EOFError):
                    break
                if user_input.strip().lower() == "exit":
                    break
                if not user_input.strip():
                    continue
                self.process_turn(user_input.strip())

        except Exception as e:
            logger.error(f"Unexpected error in main orchestrator loop: {e}")
            logger.error(traceback.format_exc())
        finally:
            self.shutdown()

    def process_turn(self, original_text: str):
        """Processes one complete interaction turn from text input to assistant speech response."""
        start_time = time.time()
        errors = None
        retries = 0
        
        # Fallback values
        english_translation = ""
        llm_response = ""
        translated_response = ""
        confidence = None

        try:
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
                        response = requests.post(url, json=payload, timeout=None)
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
        """Gracefully shuts down playback and saves session summary on exit."""
        logger.info("Shutting down Assistant...")
        print("\nExiting Assistant...")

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

    def run_live(self, language: str = "hi", speaker: str = "Rohit"):
        """Run live microphone conversation mode."""
        logger.info(f"=== Starting Live Voice Conversation [Session ID: {self.session_id}] ===")
        print("\n=======================================================")
        print("Live Voice Conversation Mode")
        print(f"Language: {language.upper()} | Speaker: {speaker}")
        print("Speak into microphone. Press Ctrl+C to exit.")
        print("=======================================================\n")
        
        # Override config for this session
        Config.LIVE_MODE_LANGUAGE = language
        Config.TTS_SPEAKER = speaker
        
        loop = VoiceConversationLoop(
            language=language,
            speaker=speaker,
            rag_api_url=Config.RAG_API_URL,
            user_id=Config.RAG_USER_ID,
            session_id=self.session_id,
        )
        
        # Set up callbacks for UI feedback
        def on_turn_complete(turn_data: dict):
            if turn_data.get("barge_in"):
                print("\n>>> Barge-in detected! Continuing conversation...")
            else:
                print(f"\nAssistant: {turn_data.get('response', '')}")
        
        def on_barge_in():
            print("\n>>> [Barge-in] User interrupted, listening...")
        
        loop.set_turn_complete_callback(on_turn_complete)
        loop.set_barge_in_callback(on_barge_in)
        
        loop.run()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Multilingual AI Voice Assistant")
    parser.add_argument("--live", action="store_true", help="Live microphone conversation mode")
    parser.add_argument("--lang", default="hi", help="Language code (hi, ta, te, kn, ml, mr, gu, bn, pa)")
    parser.add_argument("--speaker", default="Rohit", help="TTS speaker (Rohit, Madhur, Aditi, Karan, Sushma)")
    args = parser.parse_args()
    
    assistant = MultilingualAssistant()
    if args.live:
        assistant.run_live(language=args.lang, speaker=args.speaker)
    else:
        assistant.run()