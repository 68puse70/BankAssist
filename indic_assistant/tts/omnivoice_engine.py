"""
OmniVoice Local GPU TTS Engine
===============================
Runs the k2-fsa/OmniVoice zero-shot multilingual TTS model locally on CUDA GPU.
Supports all 11+ Indic and global languages used by BankAssist.

Exposes the exact same interface as TTSEngine (indic-parler-tts) so all callers
(main.py, voice_loop.py, voice_chat.py, etc.) work without any modifications.
"""

import os
import re
import torch
import numpy as np

# Prevent Windows symlink privilege error and HF-XET download hangs on Windows OS
os.environ["HF_HUB_DISABLE_SYMLINKS"] = "1"
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "0"

from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger

try:
    from omnivoice import OmniVoice
except ImportError:
    OmniVoice = None

# ISO Language code mapping for all languages supported by BankAssist
LANGUAGE_CODE_MAP = {
    "hi": "Hindi",
    "en": "English",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "mr": "Marathi",
    "gu": "Gujarati",
    "bn": "Bengali",
    "pa": "Panjabi",
    "ur": "Urdu",
}


class OmniVoiceTTSEngine:
    """Local GPU TTS Engine using OmniVoice (k2-fsa/OmniVoice)."""

    DEFAULT_SAMPLE_RATE = 24000

    def __init__(self):
        if OmniVoice is None:
            raise ImportError(
                "The 'omnivoice' library is not installed. "
                "Please run: pip install omnivoice"
            )

        self.model_name = Config.OMNIVOICE_HF_SPACE or "k2-fsa/OmniVoice"
        self.device = Config.TTS_DEVICE if hasattr(Config, "TTS_DEVICE") else "cuda"
        
        # Check CUDA availability
        if self.device == "cuda" and not torch.cuda.is_available():
            logger.warning("CUDA requested for OmniVoice but not available — falling back to CPU.")
            self.device = "cpu"

        # Determine target language for synthesis
        raw_lang = getattr(Config, "OMNIVOICE_LANGUAGE", Config.TTS_LANGUAGE)
        self.language = LANGUAGE_CODE_MAP.get(raw_lang, raw_lang)
        self.speed = float(getattr(Config, "OMNIVOICE_SPEED", 1.0))
        self.sampling_rate = self.DEFAULT_SAMPLE_RATE

        logger.info(f"Loading local OmniVoice model '{self.model_name}' on device: {self.device}...")
        
        try:
            # OmniVoice diffusion decoding requires float32 to prevent float16 NaN overflows
            dtype = torch.float32
            self.model = OmniVoice.from_pretrained(self.model_name).to(self.device, dtype=dtype)
            logger.info("Local OmniVoice GPU engine initialized successfully.")
        except Exception as e:
            logger.error(f"Error initializing local OmniVoice model: {e}")
            raise

    # ------------------------------------------------------------------
    # Text cleaning
    # ------------------------------------------------------------------
    def clean_text_for_tts(self, text: str) -> str:
        """Sanitizer for TTS input text before synthesis."""
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
        text = re.sub(r'(?<!\*)\*(?!\*)(.+?)\*(?!\*)', r'\1', text)
        text = re.sub(r'__(.+?)__', r'\1', text)
        text = re.sub(r'(?<!_)_(?!_)(.+?)_(?!_)', r'\1', text)
        text = re.sub(r'~~(.+?)~~', r'\1', text)
        text = re.sub(r'`(.+?)`', r'\1', text)
        text = re.sub(r'```[\s\S]*?```', '', text)
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)

        text = re.sub(r'https?://\S+', ' website ', text)
        text = re.sub(r'www\.\S+', ' website ', text)
        text = re.sub(r'\S+@\S+\.\S+', '', text)
        text = re.sub(r'<[^>]+>', '', text)
        text = re.sub(r'[\U0001F300-\U0001F9FF\u2600-\u26FF\u2700-\u27BF]', '', text)

        text = re.sub(r'\[?\s*(?:source|स्रोत)\s*[\d,\s]*\]?', '', text, flags=re.IGNORECASE)
        text = re.sub(r'📄\s*\*.*?\*', '', text, flags=re.DOTALL)
        text = re.sub(r'पर आधारित:.*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'Based on:.*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'\[\s*\]', '', text)

        text = text.replace("₹", " rupees ")
        text = text.replace("$", " dollars ")
        text = text.replace("%", " percent ")
        text = text.replace("&", " and ")
        text = text.replace("+", " plus ")
        text = text.replace("=", " equals ")
        text = text.replace("@", " at ")
        text = text.replace("#", " number ")

        text = re.sub(r'^\s*\d+[\.\)]\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*[-•·*]\s+', '', text, flags=re.MULTILINE)

        text = re.sub(r'\.{3,}', " ", text)
        text = re.sub(r'[()\[\]{}<>]', " ", text)
        text = re.sub(r'["#$%\'*/:;<=>@\[\\\]^_`{|}~\xa0]', " ", text)

        return re.sub(r'\s+', ' ', text).strip()

    # ------------------------------------------------------------------
    # Text chunking
    # ------------------------------------------------------------------
    def chunk_text(self, text: str, chunk_size: int = 18) -> list[str]:
        """Splits text into natural phrase chunks for optimal TTS prosody."""
        raw_blocks = re.split(r'[\u0964\u0965\n\r!?]+', text)
        raw_sentences = []
        for block in raw_blocks:
            block_clean = block.strip()
            if not block_clean:
                continue
            if len(block_clean.split()) > chunk_size:
                sub_clauses = re.split(r'[,;:\-–—]+', block_clean)
                for clause in sub_clauses:
                    cl_clean = clause.strip()
                    if cl_clean:
                        raw_sentences.append(cl_clean)
            else:
                raw_sentences.append(block_clean)

        chunks = []
        for sent in raw_sentences:
            words = sent.split()
            if not words:
                continue
            if len(words) <= chunk_size:
                chunks.append(sent)
            else:
                for i in range(0, len(words), chunk_size):
                    sub = " ".join(words[i:i + chunk_size])
                    if sub.strip():
                        chunks.append(sub)
        return chunks

    # ------------------------------------------------------------------
    # Core streaming generation
    # ------------------------------------------------------------------
    def generate_streaming(
        self,
        text: str,
        speaker_desc: str,
        callback,
        max_chunks: int | None = None,
    ) -> None:
        """Synthesises speech chunks locally on GPU and calls callback with float32 numpy arrays."""
        if not text.strip():
            logger.warning("Empty text — skipping OmniVoice TTS.")
            return

        logger.info(f"Local OmniVoice TTS generating for: '{text[:200]}'")

        text = self.clean_text_for_tts(text)

        chunks = self.chunk_text(text)
        if max_chunks is not None:
            chunks = chunks[:max_chunks]
            logger.info(f"Text split into {len(chunks)} chunks (capped at {max_chunks})")
        else:
            logger.info(f"Text split into {len(chunks)} chunks for full audio speech")

        # Determine target language from current config or fallback to default
        current_lang_code = getattr(Config, "TTS_LANGUAGE", "hi")
        target_language_name = LANGUAGE_CODE_MAP.get(current_lang_code, self.language)

        for idx, chunk in enumerate(chunks):
            if not chunk.strip():
                continue
            logger.info(f"Synthesising chunk {idx + 1}/{len(chunks)}: '{chunk[:100]}'")
            try:
                with torch.no_grad():
                    # Generate speech audio with OmniVoice
                    results = self.model.generate(
                        text=chunk,
                        language=target_language_name,
                        speed=self.speed,
                    )
                
                if results and len(results) > 0:
                    audio_data = results[0]
                    if isinstance(audio_data, torch.Tensor):
                        audio_np = audio_data.detach().cpu().to(torch.float32).numpy()
                    else:
                        audio_np = np.array(audio_data, dtype=np.float32)

                    if audio_np.ndim > 1:
                        audio_np = audio_np.flatten()

                    if len(audio_np) > 0:
                        # Trim trailing zeros safely
                        non_zero = np.trim_zeros(audio_np, 'b')
                        if len(non_zero) > 0:
                            audio_np = non_zero

                        # Add 250ms silence buffer at the end of each phrase chunk
                        silence = np.zeros(int(0.25 * self.sampling_rate), dtype=np.float32)
                        audio_np = np.concatenate([audio_np, silence])

                        logger.info(f"Chunk {idx + 1} synthesized ({len(audio_np) / self.sampling_rate:.2f}s).")
                        callback(audio_np)
                    else:
                        logger.warning(f"Chunk {idx + 1} produced zero audio length — skipping callback.")

            except Exception as e:
                logger.error(f"Error generating speech for chunk '{chunk[:100]}': {e}")
            finally:
                if self.device == "cuda":
                    torch.cuda.empty_cache()
