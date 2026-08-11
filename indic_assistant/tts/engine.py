import nltk
import torch
import numpy as np
from transformers import AutoTokenizer, AutoFeatureExtractor
try:
    from parler_tts import ParlerTTSForConditionalGeneration
except ImportError:
    ParlerTTSForConditionalGeneration = None
from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger

nltk.download("punkt_tab", quiet=True)

class TTSEngine:
    """Manages synthesising speech using ai4bharat/indic-parler-tts."""

    def __init__(self):
        self.model_name = Config.TTS_MODEL
        self.device = Config.TTS_DEVICE
        self.speaker = Config.TTS_SPEAKER
        self.language = Config.TTS_LANGUAGE
        
        # Determine device settings
        if self.device == "cuda":
            if torch.cuda.is_available():
                logger.info("CUDA detected – running TTS on GPU.")
            else:
                logger.warning("CUDA requested but not available – falling back to CPU.")
                self.device = "cpu"
        
        self.on_cpu = self.device == "cpu"
        
        logger.info(f"Loading TTS model {self.model_name} on device: {self.device}...")
        
        try:
            dtype = torch.float16 if torch.cuda.is_available() else torch.float32
            attn = "eager"
            self.model = ParlerTTSForConditionalGeneration.from_pretrained(
                self.model_name,
                attn_implementation=attn,
                torch_dtype=dtype,
            ).to(self.device).to(dtype=dtype)

            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.description_tokenizer = AutoTokenizer.from_pretrained("google/flan-t5-large")
            self.feature_extractor = AutoFeatureExtractor.from_pretrained(self.model_name)
            self.sampling_rate = self.model.audio_encoder.config.sampling_rate
            logger.info("TTS engine initialized successfully.")
        except Exception as e:
            logger.error(f"Error initializing ParlerTTS: {e}")
            raise

    def clean_text_for_tts(self, text: str) -> str:
        """Basic safety sanitizer for TTS input.

        The speech formatter (format_for_tts) handles all language-specific
        number/abbreviation conversion before this is called, so this method
        only does language-agnostic cleanup.
        """
        import re

        # 1. Strip markdown formatting (bold, italic, code, strikethrough, links)
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
        text = re.sub(r'(?<!\*)\*(?!\*)(.+?)\*(?!\*)', r'\1', text)
        text = re.sub(r'__(.+?)__', r'\1', text)
        text = re.sub(r'(?<!_)_(?!_)(.+?)_(?!_)', r'\1', text)
        text = re.sub(r'~~(.+?)~~', r'\1', text)
        text = re.sub(r'`(.+?)`', r'\1', text)
        text = re.sub(r'```[\s\S]*?```', '', text)
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)

        # 2. Replace URLs/emails with generic placeholder
        text = re.sub(r'https?://\S+', ' website ', text)
        text = re.sub(r'www\.\S+', ' website ', text)
        text = re.sub(r'\S+@\S+\.\S+', '', text)

        # 3. Strip HTML tags
        text = re.sub(r'<[^>]+>', '', text)

        # 4. Strip emojis
        text = re.sub(r'[\U0001F300-\U0001F9FF\u2600-\u26FF\u2700-\u27BF]', '', text)

        # 5. Remove English and Hindi bracket citations like [source 1], [स्रोत 1], [स्रोत1], [Source 1, Source 2], etc.
        text = re.sub(r'\[?\s*(?:source|स्रोत)\s*[\d,\s]*\]?', '', text, flags=re.IGNORECASE)
        text = re.sub(r'📄\s*\*.*?\*', '', text, flags=re.DOTALL)
        text = re.sub(r'पर आधारित:.*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'Based on:.*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'\[\s*\]', '', text)

        # 6. Expand common symbols to spoken forms
        text = text.replace("₹", " rupees ")
        text = text.replace("$", " dollars ")
        text = text.replace("%", " percent ")
        text = text.replace("&", " and ")
        text = text.replace("+", " plus ")
        text = text.replace("=", " equals ")
        text = text.replace("@", " at ")
        text = text.replace("#", " number ")

        # 7. Strip numbered list markers and bullet points
        text = re.sub(r'^\s*\d+[\.\)]\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*[-•·*]\s+', '', text, flags=re.MULTILINE)

        # 8. Remove problematic punctuation (keep basic sentence punctuation for prosody)
        text = re.sub(r'\.{3,}', " ", text)
        text = re.sub(r'[()\[\]{}<>]', " ", text)
        text = re.sub(r'["#$%\'*/:;<=>@\[\\\]^_`{|}~\xa0]', " ", text)

        # 9. Collapse whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def chunk_text(self, text: str, chunk_size: int = 18) -> list[str]:
        """Splits text into natural sentence and phrase chunks for optimal TTS prosody."""
        import re
        # 1. Primary split on major sentence boundaries (Devanagari purna viram, newlines, ! ?)
        raw_blocks = re.split(r'[\u0964\u0965\n\r!?]+', text)
        
        # 2. Secondary split on clause boundaries (commas, semicolons, dashes) for long blocks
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

    def generate_streaming(self, text: str, speaker_desc: str, callback, max_chunks: int | None = None) -> None:
        """
        Synthesises text chunks sequentially, and immediately executes the callback 
        with the generated numpy audio chunk to stream playback.
        """
        if not text.strip():
            logger.warning("Empty text — skipping TTS.")
            return

        logger.info(f"Generating TTS for: '{text[:200]}'")
        
        text = self.clean_text_for_tts(text)
        
        desc_inputs = self.description_tokenizer(speaker_desc, return_tensors="pt").to(self.device)
        chunks = self.chunk_text(text)
        if max_chunks is not None:
            chunks = chunks[:max_chunks]
            logger.info(f"Text split into {len(chunks)} chunks (capped at {max_chunks} for voice speech)")
        else:
            logger.info(f"Text split into {len(chunks)} chunks for full audio speech")

        for idx, chunk in enumerate(chunks):
            if not chunk.strip():
                continue
            logger.info(f"Synthesising chunk {idx+1}/{len(chunks)}: '{chunk[:100]}'")
            try:
                prompt_inputs = self.tokenizer(chunk, return_tensors="pt").to(self.device)

                # Generous token budget so audio is NEVER cut off mid-sentence
                word_count = len(chunk.split())
                max_tokens = min(max(word_count * 30 + 128, 256), 1536)

                with torch.no_grad():
                    generation = self.model.generate(
                        input_ids=desc_inputs.input_ids,
                        attention_mask=desc_inputs.attention_mask,
                        prompt_input_ids=prompt_inputs.input_ids,
                        prompt_attention_mask=prompt_inputs.attention_mask,
                        max_new_tokens=max_tokens,
                        do_sample=True,
                        temperature=1.0,
                        return_dict_in_generate=True,
                    )
                
                if hasattr(generation, "sequences"):
                    audio = generation.sequences[0]
                    if hasattr(audio, "squeeze"):
                        audio = audio.squeeze()
                    audio_np = audio.to(torch.float32).cpu().numpy()
                    if audio_np.ndim > 1:
                        audio_np = audio_np.flatten()

                    # Trim trailing silent zero padding without cutting off speech
                    non_zero = np.trim_zeros(audio_np, 'b')
                    if len(non_zero) > 0:
                        audio_np = non_zero

                    # Add 250ms silence buffer at the end of each phrase chunk for smooth prosody
                    silence = np.zeros(int(0.25 * self.sampling_rate), dtype=np.float32)
                    audio_np = np.concatenate([audio_np, silence])

                    logger.info(f"Chunk {idx+1} synthesized ({len(audio_np)/self.sampling_rate:.2f}s).")
                    callback(audio_np)
            except Exception as e:
                logger.error(f"Error generating speech for chunk '{chunk[:100]}': {e}")
