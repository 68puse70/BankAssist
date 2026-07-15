"""
Voice Conversation Loop
========================
Main orchestrator for continuous voice conversation with RAG backend.
Handles: VAD -> STT -> Translate -> RAG -> Translate -> TTS -> Playback
With barge-in detection and conversation continuation.
"""

import time
import uuid
import threading
import requests
import logging
from typing import Optional, Callable

import numpy as np

from indic_assistant.speech.stt import SpeechToText
from indic_assistant.speech.vad import VADManager
from indic_assistant.speech.microphone import MicrophoneStream
from indic_assistant.speech.realtime_stt import RealtimeSTTProcessor
from indic_assistant.translation.translator import Translator
from indic_assistant.tts.factory import get_tts_engine
from indic_assistant.utils.audio import AudioPlayer
from indic_assistant.utils.config import Config
from indic_assistant.storage.db import DatabaseManager
from indic_assistant.speech.speech_formatter import format_for_tts
from indic_assistant.utils.logger import logger

# Speaker descriptions for TTS
SPEAKER_DESCRIPTIONS = {
    "Rohit": "Rohit speaks Hindi at a moderate pace with a clear Indian accent and monotone tone. The recording is very high quality with no background noise.",
    "Madhur": "Madhur is a male speaker with a low-pitched, calm voice who speaks Hindi at a normal pace with a clear Indian accent. The recording is very high quality with no background noise.",
    "Aditi": "Aditi speaks Hindi at a normal pace in a calm, moderate-pitched voice with a clear Indian accent. The recording is very high quality with no background noise.",
    "Karan": "Karan speaks Hindi with a clear Indian accent in an engaging, high-pitched voice at a slightly faster pace than normal. The recording is very high quality with no background noise.",
    "Sushma": "Sushma speaks Hindi with a clear Indian accent in a soft, warm voice at a slightly faster pace than normal. The recording is very close with no background noise.",
}


class BargeInException(Exception):
    """Exception raised when barge-in occurs during TTS playback."""
    pass


class VoiceConversationLoop:
    """
    Main orchestrator for continuous voice conversation with RAG backend.
    
    Flow per turn:
    1. Wait for speech utterance (via RealtimeSTTProcessor)
    2. Translate to English
    3. Query RAG API with conversation history
    4. Translate response back to target language
    5. Format for TTS and stream playback with barge-in detection
    6. Log interaction (including barge_in flag)
    7. Loop to step 1 (continuation after barge-in)
    """
    
    def __init__(
        self,
        language: str = "hi",
        speaker: str = "Rohit",
        rag_api_url: Optional[str] = None,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ):
        self.language = language
        self.speaker = speaker
        self.rag_api_url = rag_api_url or Config.RAG_API_URL
        self.user_id = user_id or Config.RAG_USER_ID
        self.session_id = session_id or f"voice_{uuid.uuid4().hex[:8]}"
        
        # Core components
        self.stt = SpeechToText()
        self.tts = get_tts_engine()  # CPU mode via config
        self.player = AudioPlayer(channels=1, sample_rate=self.tts.sampling_rate)
        self.vad = VADManager()
        self.mic = MicrophoneStream()
        self.translator = Translator()
        self.db = DatabaseManager()
        
        # Conversation state
        self.conversation_history: list[dict] = []  # [{"role": "user/assistant", "content": "..."}]
        self._current_turn_audio: list[np.ndarray] = []
        self._barge_in_occurred = False
        self._stt_processor: Optional[RealtimeSTTProcessor] = None
        
        # Speaker management
        self.speaker_descriptions = SPEAKER_DESCRIPTIONS
        self._speaker_desc = self.speaker_descriptions.get(speaker, self.speaker_descriptions["Rohit"])
        
        # Callbacks
        self._on_turn_complete: Optional[Callable[[dict], None]] = None
        self._on_barge_in: Optional[Callable[[], None]] = None
    
    def run(self) -> None:
        """
        Start the voice conversation loop. Blocks until interrupted.
        """
        logger.info(f"Starting voice conversation session: {self.session_id}")
        logger.info(f"Language: {self.language}, Speaker: {self.speaker}")
        
        # Initialize database session
        self.db.start_session(self.session_id)
        
        # Load models (STT first, TTS loads lazily)
        logger.info("Loading STT model (CPU)...")
        self.stt._load_model()
        
        # Create and start STT processor
        self._stt_processor = RealtimeSTTProcessor(
            stt_engine=self.stt,
            vad_manager=self.vad,
            microphone_stream=self.mic,
            language=self.language,
            on_utterance=self._on_user_utterance,
            on_barge_in=self._on_barge_in_detected,
        )
        self._stt_processor.start()
        
        try:
            # Keep main thread alive
            while True:
                time.sleep(0.1)
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        finally:
            self.shutdown()
    
    def _on_user_utterance(self, transcription: str) -> None:
        """
        Callback when user speech is transcribed.
        Runs the full RAG pipeline and speaks the response.
        """
        logger.info(f"User [{self.language}]: {transcription}")
        
        # Translate to English for RAG
        en_query = self.translator.translate_to_english(transcription, self.language)
        logger.info(f"Query (EN): {en_query}")
        
        # Add to conversation history for context
        self.conversation_history.append({"role": "user", "content": en_query})
        
        # Query RAG
        en_response = self._query_rag(en_query)
        logger.info(f"Response (EN): {en_response}")
        
        # Translate back to target language
        response = self.translator.translate_from_english(en_response, self.language)
        logger.info(f"Response [{self.language}]: {response}")
        
        # Add to conversation history for continuation
        self.conversation_history.append({"role": "assistant", "content": en_response})
        
        # Speak response (with barge-in detection)
        self._speak_response(response, en_query, en_response, transcription)
    
    def _query_rag(self, query: str) -> str:
        """Query the RAG API endpoint."""
        try:
            payload = {
                "session_id": self.session_id,
                "user_id": self.user_id,
                "message": query,
                "stream": False,
            }
            resp = requests.post(
                f"{self.rag_api_url}/chat",
                json=payload,
                timeout=180,
            )
            if resp.status_code == 200:
                return resp.json().get("answer", "I couldn't find an answer.")
            else:
                logger.error(f"RAG API error: {resp.status_code} - {resp.text}")
                return "Sorry, the banking service is currently unavailable."
        except requests.exceptions.Timeout:
            logger.error("RAG API timeout")
            return "The request timed out. Please try again."
        except Exception as e:
            logger.error(f"RAG query failed: {e}")
            return "I encountered an error connecting to the banking service."
    
    def _speak_response(
        self,
        text: str,
        en_query: str,
        en_response: str,
        original_transcription: str,
    ) -> None:
        """
        Stream TTS playback with barge-in detection.
        Logs interaction to database (even if barge-in occurs).
        """
        self._current_turn_audio = []
        self._barge_in_occurred = False
        
        # Format text for TTS (numbers, abbreviations, etc.)
        formatted = format_for_tts(text, self.language)
        
        # Notify STT processor that TTS is starting (enables barge-in detection)
        if self._stt_processor:
            self._stt_processor.set_tts_playing(True)
        
        def on_chunk(chunk: np.ndarray) -> None:
            self._current_turn_audio.append(chunk)
            self.player.play(chunk)
            
            # Check for barge-in via VAD (handled by STT processor callback)
            # The _on_barge_in_detected will be called if user speaks during playback
        
        try:
            self.tts.generate_streaming(formatted, self._speaker_desc, on_chunk)
            
            # Wait for playback to complete
            while self.player.is_playing:
                time.sleep(0.05)
                
        except BargeInException:
            logger.info("Playback interrupted by barge-in")
        except Exception as e:
            logger.error(f"TTS playback error: {e}")
        finally:
            # TTS done - disable barge-in detection
            if self._stt_processor:
                self._stt_processor.set_tts_playing(False)
            
            # ALWAYS log the interaction (even if barge-in occurred)
            self._log_interaction(
                en_query=en_query,
                en_response=en_response,
                translated_response=text,
                original_transcription=original_transcription,
            )
            
            # Clear audio buffer
            self._current_turn_audio = []
            
            # Callback for turn completion
            if self._on_turn_complete:
                try:
                    self._on_turn_complete({
                        "query": original_transcription,
                        "en_query": en_query,
                        "en_response": en_response,
                        "response": text,
                        "barge_in": self._barge_in_occurred,
                    })
                except Exception as e:
                    logger.error(f"Turn complete callback error: {e}")
    
    def _on_barge_in_detected(self) -> None:
        """Called when user speaks during TTS playback."""
        logger.info("Barge-in detected! Interrupting TTS...")
        self._barge_in_occurred = True
        self.player.stop()  # Immediate interrupt
        raise BargeInException()
    
    def _log_interaction(
        self,
        en_query: str,
        en_response: str,
        translated_response: str,
        original_transcription: str,
    ) -> None:
        """Log interaction to SQLite with barge_in flag."""
        try:
            self.db.log_interaction(
                session_id=self.session_id,
                original_text=original_transcription,
                english_translation=en_query,
                llm_response=en_response,
                translated_response=translated_response,
                latency_ms=0,  # Could add timing
                confidence=0.0,
                barge_in=self._barge_in_occurred,
            )
            logger.debug(f"Interaction logged (barge_in={self._barge_in_occurred})")
        except Exception as e:
            logger.error(f"Failed to log interaction: {e}")
    
    def change_speaker(self, speaker: str) -> bool:
        """Change TTS speaker mid-session."""
        if speaker in self.speaker_descriptions:
            self.speaker = speaker
            self._speaker_desc = self.speaker_descriptions[speaker]
            logger.info(f"Speaker changed to: {speaker}")
            return True
        logger.warning(f"Unknown speaker: {speaker}")
        return False
    
    def set_turn_complete_callback(self, callback: Callable[[dict], None]) -> None:
        """Set callback fired when a conversation turn completes."""
        self._on_turn_complete = callback
    
    def set_barge_in_callback(self, callback: Callable[[], None]) -> None:
        """Set callback fired when barge-in is detected."""
        self._on_barge_in = callback
    
    def shutdown(self) -> None:
        """Graceful shutdown with session summary."""
        logger.info("Shutting down voice conversation...")
        
        # Stop STT processor
        if self._stt_processor:
            self._stt_processor.stop()
        
        # Stop audio
        self.player.close()
        
        # Unload STT model
        try:
            self.stt.unload_model()
        except Exception:
            pass
        
        # Generate session summary via RAG
        try:
            requests.post(f"{self.rag_api_url}/session/{self.session_id}/close", timeout=30)
        except Exception:
            pass
        
        # End database session
        self.db.end_session(self.session_id)
        
        logger.info("Voice conversation ended")