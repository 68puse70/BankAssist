"""
Voice Chat WebSocket Endpoint
==============================
Real-time voice conversation via WebSocket.
Supports: audio streaming, barge-in, speaker change, session management.
"""

import base64
import json
import re
import uuid
import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, File, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.conversation.session_manager import SessionManager
from app.conversation.state import ConversationState
from app.conversation.graph import ConversationGraph
from app.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter()


class VoiceChatSession:
    """Manages a single voice chat WebSocket session."""
    
    def __init__(
        self,
        session_id: str,
        user_id: str,
        language: str = "hi",
        speaker: str = "Rohit",
    ):
        self.session_id = session_id
        self.user_id = user_id
        self.language = language
        self.speaker = speaker
        self.session_manager = SessionManager()
        self.graph = ConversationGraph()
        self.conversation_history = []
        self._tts_playing = False
        self._barge_in = False
        self._ws: Optional[WebSocket] = None
        
        # Initialize session
        self.sess = self.session_manager.get_or_create_session(session_id, user_id)
    
    async def handle_audio(self, audio_b64: str) -> dict:
        """Process incoming audio chunk and return transcription."""
        # For now, return placeholder - full STT would be done server-side
        return {"type": "audio_received", "status": "ok"}
    
    async def process_text(self, text: str) -> dict:
        """Process text through RAG pipeline and return response."""
        try:
            # Translate to English if needed
            # (In production, use the Translator class)
            english_query = text  # Placeholder
            
            # Run conversation graph
            state = ConversationState(
                session_id=self.session_id,
                user_id=self.user_id,
                user_query=english_query,
            )
            state["conversation_history"] = self.conversation_history
            
            state = self.graph.run(state, self.sess.memory_manager)
            
            en_response = state.get("final_answer", "I couldn't find an answer.")
            
            # Update conversation history
            self.conversation_history.append({"role": "user", "content": english_query})
            self.conversation_history.append({"role": "assistant", "content": en_response})
            
            return {
                "type": "response",
                "text": en_response,
                "language": self.language,
            }
        except Exception as e:
            logger.error(f"Error processing text: {e}")
            return {"type": "error", "message": str(e)}


@router.websocket("/voice/chat")
async def voice_chat_websocket(
    websocket: WebSocket,
    session_id: Optional[str] = Query(None),
    user_id: str = Query("voice_user"),
    language: str = Query("hi"),
    speaker: str = Query("Rohit"),
):
    """
    WebSocket endpoint for real-time voice conversation.
    
    Client sends:
    - {"type": "config", "session_id": "...", "language": "hi", "speaker": "Rohit"}
    - {"type": "audio", "audio": "base64_encoded_pcm16"}
    - {"type": "text", "text": "user message"}
    - {"type": "barge_in"}
    - {"type": "speaker_change", "speaker": "Aditi"}
    
    Server sends:
    - {"type": "status", "status": "connected/ready/processing"}
    - {"type": "transcription", "text": "..."}
    - {"type": "response", "text": "...", "audio": "base64_wav_chunk"}
    - {"type": "tts_chunk", "audio": "base64_wav_chunk"}
    - {"type": "tts_end"}
    - {"type": "error", "message": "..."}
    """
    await websocket.accept()
    logger.info(f"Voice WebSocket connected: session_id={session_id}, user_id={user_id}")
    
    if not session_id:
        session_id = f"voice_{uuid.uuid4().hex[:8]}"
    
    voice_session = VoiceChatSession(
        session_id=session_id,
        user_id=user_id,
        language=language,
        speaker=speaker,
    )
    voice_session._ws = websocket
    
    try:
        # Send ready status
        await websocket.send_json({
            "type": "status",
            "status": "ready",
            "session_id": session_id,
        })
        
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            
            if msg_type == "config":
                # Update session config
                voice_session.language = data.get("language", voice_session.language)
                voice_session.speaker = data.get("speaker", voice_session.speaker)
                await websocket.send_json({"type": "status", "status": "config_updated"})
                
            elif msg_type == "audio":
                # Receive audio chunk from client
                audio_b64 = data.get("audio")
                # In production: accumulate, run VAD+STT, then process
                await websocket.send_json({"type": "audio_received"})
                
            elif msg_type == "text":
                # Process text message through RAG
                text = data.get("text", "")
                result = await voice_session.process_text(text)
                await websocket.send_json(result)
                
            elif msg_type == "barge_in":
                # Handle barge-in during TTS
                voice_session._barge_in = True
                await websocket.send_json({"type": "barge_in_ack"})
                
            elif msg_type == "speaker_change":
                new_speaker = data.get("speaker")
                if new_speaker:
                    voice_session.speaker = new_speaker
                    await websocket.send_json({"type": "speaker_changed", "speaker": new_speaker})
                    
            elif msg_type == "end":
                # End session
                await websocket.send_json({"type": "status", "status": "ended"})
                break
                
            else:
                await websocket.send_json({"type": "error", "message": f"Unknown message type: {msg_type}"})
                
    except WebSocketDisconnect:
        logger.info(f"Voice WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"Voice WebSocket error: {e}")
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
    finally:
        logger.info(f"Voice session ended: {session_id}")


@router.post("/voice/session")
async def create_voice_session(
    user_id: str = "voice_user",
    language: str = "hi",
    speaker: str = "Rohit",
):
    """Create a new voice chat session (returns session_id for WebSocket)."""
    session_id = f"voice_{uuid.uuid4().hex[:8]}"
    return {
        "session_id": session_id,
        "user_id": user_id,
        "language": language,
        "speaker": speaker,
        "ws_url": f"/api/v1/voice/chat?session_id={session_id}&user_id={user_id}&language={language}&speaker={speaker}",
    }


@router.get("/voice/speakers")
async def list_speakers():
    """List available TTS speakers."""
    return {
        "speakers": [
            {"id": "Rohit", "name": "Rohit", "gender": "male", "style": "moderate, monotone"},
            {"id": "Madhur", "name": "Madhur", "gender": "male", "style": "calm, low-pitched"},
            {"id": "Aditi", "name": "Aditi", "gender": "female", "style": "calm, moderate"},
            {"id": "Karan", "name": "Karan", "gender": "male", "style": "engaging, high-pitched"},
            {"id": "Sushma", "name": "Sushma", "gender": "female", "style": "soft, warm"},
        ]
    }


@router.get("/voice/languages")
async def list_languages():
    """List supported languages for voice chat."""
    return {
        "languages": [
            {"code": "hi", "name": "Hindi", "native": "हिन्दी"},
            {"code": "ta", "name": "Tamil", "native": "தமிழ்"},
            {"code": "te", "name": "Telugu", "native": "తెలుగు"},
            {"code": "kn", "name": "Kannada", "native": "ಕನ್ನಡ"},
            {"code": "ml", "name": "Malayalam", "native": "മലയാളം"},
            {"code": "mr", "name": "Marathi", "native": "मराठी"},
            {"code": "gu", "name": "Gujarati", "native": "ગુજરાતી"},
            {"code": "bn", "name": "Bengali", "native": "বাংলা"},
            {"code": "pa", "name": "Punjabi", "native": "ਪੰਜਾਬੀ"},
            {"code": "en", "name": "English", "native": "English"},
        ]
    }


class TranslateRequest(BaseModel):
    text: str
    src_lang: str = "hi"
    tgt_lang: str = "en"


class TTSRequest(BaseModel):
    text: str
    language: str = "hi"
    speaker: str = "Rohit"


@router.post("/voice/transcribe")
async def transcribe_audio(
    file: UploadFile = File(None),
    language: str = "hi",
):
    """Transcribe audio file/bytes via server-side SpeechToText model."""
    try:
        from indic_assistant.speech.stt import SpeechToText  # noqa: PLC0415
        import soundfile as sf  # noqa: PLC0415
        import io  # noqa: PLC0415
        import numpy as np  # noqa: PLC0415
        import scipy.signal as signal  # noqa: PLC0415

        if not file:
            return JSONResponse(status_code=400, content={"error": "No audio file provided."})

        contents = await file.read()
        audio_data, samplerate = sf.read(io.BytesIO(contents))
        if len(audio_data.shape) > 1:
            audio_data = np.mean(audio_data, axis=1)
        if samplerate != 16000:
            num_samples = int(len(audio_data) * 16000 / samplerate)
            audio_data = signal.resample(audio_data, num_samples)
        audio_data = audio_data.astype(np.float32)

        stt = SpeechToText()
        text = stt.transcribe(audio_data, language)
        return {"text": text, "language": language}
    except Exception as exc:
        logger.error(f"Transcribe endpoint error: {exc}")
        return JSONResponse(status_code=500, content={"error": str(exc)})


@router.post("/voice/translate")
async def translate_text(req: TranslateRequest):
    """Translate text via server-side Translator model."""
    try:
        from indic_assistant.translation.translator import Translator  # noqa: PLC0415
        translator = Translator()
        if req.tgt_lang == "en":
            translated = translator.translate_to_english(req.text, req.src_lang)
        else:
            translated = translator.translate_from_english(req.text, req.tgt_lang)
        return {"translated_text": translated, "src_lang": req.src_lang, "tgt_lang": req.tgt_lang}
    except Exception as exc:
        logger.error(f"Translate endpoint error: {exc}")
        return JSONResponse(status_code=500, content={"error": str(exc)})


SPEAKER_DESCRIPTIONS = {
    "Rohit": "Rohit speaks Hindi at a normal pace in a moderate-pitched, monotone voice who speaks Hindi at a normal pace with a clear Indian accent. The recording is very high quality with no background noise.",
    "Madhur": "Madhur is a male speaker with a low-pitched, calm voice who speaks Hindi at a normal pace with a clear Indian accent. The recording is very high quality with no background noise.",
    "Aditi": "Aditi speaks Hindi at a normal pace in a calm, moderate-pitched voice with a clear Indian accent. The recording is very high quality with no background noise.",
    "Karan": "Karan speaks Hindi with a clear Indian accent in an engaging, high-pitched voice at a slightly faster pace than normal. The recording is very high quality with no background noise.",
    "Sushma": "Sushma speaks Hindi with a clear Indian accent in a soft, warm voice at a slightly faster pace than normal. The recording is very high quality with no background noise.",
}


@router.post("/voice/tts")
async def generate_tts(req: TTSRequest):
    """Generate TTS audio waveform bytes via server-side TTS engine."""
    try:
        from indic_assistant.tts.factory import get_tts_engine  # noqa: PLC0415
        import scipy.io.wavfile as wavfile  # noqa: PLC0415
        import numpy as np  # noqa: PLC0415
        import io  # noqa: PLC0415

        tts = get_tts_engine()
        speaker_desc = SPEAKER_DESCRIPTIONS.get(req.speaker, SPEAKER_DESCRIPTIONS["Rohit"])

        from indic_assistant.speech.speech_formatter import format_for_tts  # noqa: PLC0415

        # Format text for TTS (expand English abbreviations, symbols, numbers, and Devanagari rules)
        text_clean = format_for_tts(req.text, language=req.language)

        audio_chunks = []
        def collect_callback(chunk):
            audio_chunks.append(chunk)

        tts.generate_streaming(text_clean, speaker_desc, collect_callback)

        audio_b64 = ""
        if audio_chunks:
            full_audio = np.concatenate(audio_chunks)
            if np.issubdtype(full_audio.dtype, np.floating):
                max_val = np.max(np.abs(full_audio))
                if max_val > 0:
                    full_audio = (full_audio / max_val) * 32767
            buf = io.BytesIO()
            wavfile.write(buf, tts.sampling_rate, full_audio.astype(np.int16))
            audio_bytes = buf.getvalue()
            audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")

        return {"audio_b64": audio_b64, "language": req.language, "speaker": req.speaker}
    except Exception as exc:
        logger.error(f"TTS endpoint error: {exc}")
        return JSONResponse(status_code=500, content={"error": str(exc)})