import nltk
import torch
import numpy as np
from transformers import AutoTokenizer, AutoFeatureExtractor
from parler_tts import ParlerTTSForConditionalGeneration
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
        
        logger.info(f"Loading TTS model {self.model_name} on device: {self.device}...")
        
        try:
            self.model = ParlerTTSForConditionalGeneration.from_pretrained(
                self.model_name,
                attn_implementation="eager",
                torch_dtype=torch.float32,
            ).to(self.device).to(dtype=torch.float32)

            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.description_tokenizer = AutoTokenizer.from_pretrained("google/flan-t5-large")
            self.feature_extractor = AutoFeatureExtractor.from_pretrained(self.model_name)
            self.sampling_rate = self.model.audio_encoder.config.sampling_rate
            logger.info("TTS engine initialized successfully.")
        except Exception as e:
            logger.error(f"Error initializing ParlerTTS: {e}")
            raise

    @staticmethod
    def _num_to_words_en(num_str: str) -> str:
        """Convert a numeric string to English words (e.g. '123' -> 'one hundred twenty three')."""
        num_str = num_str.lstrip('0')
        if not num_str:
            return "zero"
        n = int(num_str)
        if n == 0:
            return "zero"

        ones = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
                "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
                "seventeen", "eighteen", "nineteen"]
        tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]

        def _under_1000(num: int) -> str:
            res = []
            if num >= 100:
                res.append(f"{ones[num // 100]} hundred")
                num %= 100
            if num >= 20:
                res.append(tens[num // 10])
                r = num % 10
                if r:
                    res[-1] += f" {ones[r]}"
            elif num >= 10:
                res.append(ones[num])
            elif num > 0:
                res.append(ones[num])
            return " ".join(res)

        groups = []
        temp = n
        while temp > 0:
            groups.append(temp % 1000)
            temp //= 1000

        group_names = ["", "thousand", "million", "billion"]
        parts = []
        for i, g in enumerate(groups):
            if g:
                part = _under_1000(g)
                if group_names[i]:
                    part += f" {group_names[i]}"
                parts.append(part)
        return " ".join(reversed(parts))

    def clean_text_for_tts(self, text: str, language: str = "hi") -> str:
        """Normalize text for TTS — strip markup, emails, URLs, expand symbols, convert numbers to words."""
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

        # 2. Strip URLs and email addresses
        text = re.sub(r'https?://\S+', '', text)
        text = re.sub(r'www\.\S+', '', text)
        text = re.sub(r'\S+@\S+\.\S+', '', text)

        # 3. Strip HTML tags
        text = re.sub(r'<[^>]+>', '', text)

        # 4. Strip emojis and special symbols like ☑️📄
        text = re.sub(r'[\U0001F300-\U0001F9FF\u2600-\u26FF\u2700-\u27BF]', '', text)

        # 5. Remove bracket citations: [source 1], [स्रोत 1], [Source 1], etc.
        text = re.sub(r'\[?\s*(स्रोत|source|Source)\s*\d+\s*\]?', '', text)
        text = re.sub(r'\[?\s*Source\s*\d+\s*\]?', '', text)
        # Remove any remaining empty square brackets
        text = re.sub(r'\[\s*\]', '', text)

        # 6. Expand common abbreviations for target language
        text = text.replace("₹", " रुपये ")
        text = text.replace("Rs.", " रुपये ")
        text = text.replace("Rs", " रुपये ")
        text = text.replace("%", " प्रतिशत ")
        text = text.replace("/", " या ")
        text = text.replace("&", " और ")
        text = text.replace("+", " प्लस ")
        text = text.replace("=", " बराबर ")
        text = text.replace("@", " एट ")
        text = text.replace("#", " नंबर ")

        # 7. Abbreviations (non-English only)
        if language == "hi":
            abbrev_map = {
                "RBI": "आरबीआई", "UBI": "यूबीआई", "ATM": "एटीएम",
                "SMS": "एसएमएस", "OTP": "ओटीपी", "FD": "एफडी",
                "RD": "आरडी", "EMI": "ईएमआई", "UPI": "यूपीआई",
                "KYC": "केवाईसी", "PAN": "पैन", "PIN": "पिन",
                "PDF": "पीडीएफ", "OVD": "ओवीडी", "NREGA": "नरेगा",
            }
            for k, v in abbrev_map.items():
                text = re.sub(r'\b' + re.escape(k) + r'\b', v, text, flags=re.IGNORECASE)

        # 9. Number handling
        if language == "en":
            text = re.sub(r'\b(\d+)(st|nd|rd|th)\b', lambda m: self._num_to_words_en(m.group(1)) + m.group(2), text)
            text = re.sub(r'\b(\d+)\.(\d+)\b', lambda m: self._num_to_words_en(m.group(1)) + " point " + self._num_to_words_en(m.group(2)), text)
            text = re.sub(r'\b\d{1,3}(?:,\d{3})+\b', lambda m: " " + self._num_to_words_en(m.group(0).replace(",", "")) + " ", text)
            text = re.sub(r'\b\d+\b', lambda m: " " + self._num_to_words_en(m.group(0)) + " ", text)
        else:
            digit_to_word = {
                "0": "शून्य", "1": "एक", "2": "दो", "3": "तीन", "4": "चार",
                "5": "पाँच", "6": "छह", "7": "सात", "8": "आठ", "9": "नौ"
            }
            text = re.sub(r'(\d),(?=\d{3})', r'\1', text)
            for d, w in digit_to_word.items():
                text = text.replace(d, f" {w} ")

        # 10. Strip numbered list markers (e.g. "1. ", "2. ") and bullet points
        text = re.sub(r'^\s*\d+[\.\)]\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*[-•·*]\s+', '', text, flags=re.MULTILINE)

        # 11. Remove problematic punctuation (keep basic sentence punctuation for prosody)
        text = re.sub(r'\.{3,}', " ", text)
        text = re.sub(r'[()\[\]{}<>]', " ", text)
        # For non-English scripts, avoid [^\w\s...] which strips combining marks (matras, virama, etc.)
        if language == "en":
            text = re.sub(r'[^\w\s.\!?,\-;\':]', " ", text)
        else:
            text = re.sub(r'["#$%\'*+/:;<=>@\[\\\]^_`{|}~\xa0]', " ", text)

        # 12. Collapse whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    def chunk_text(self, text: str, chunk_size: int = 35) -> list[str]:
        """Splits text into sentences, then subdivides any sentence exceeding chunk_size words."""
        sentences = nltk.sent_tokenize(text)
        chunks = []
        for sent in sentences:
            words = sent.split()
            if len(words) <= chunk_size:
                chunks.append(sent)
            else:
                for i in range(0, len(words), chunk_size):
                    chunks.append(" ".join(words[i:i + chunk_size]))
        return chunks

    def generate_streaming(self, text: str, speaker_desc: str, callback) -> None:
        """
        Synthesises text chunks sequentially, and immediately executes the callback 
        with the generated numpy audio chunk to stream playback.
        """
        if not text.strip():
            logger.warning("Empty text — skipping TTS.")
            return

        logger.info(f"Generating TTS for: '{text[:200]}'")
        
        text = self.clean_text_for_tts(text, self.language)
        
        desc_inputs = self.description_tokenizer(speaker_desc, return_tensors="pt").to(self.device)
        chunks = self.chunk_text(text)
        logger.info(f"Text split into {len(chunks)} chunks")

        for idx, chunk in enumerate(chunks):
            if not chunk.strip():
                continue
            logger.info(f"Synthesising chunk {idx+1}/{len(chunks)}: '{chunk[:100]}'")
            try:
                prompt_inputs = self.tokenizer(chunk, return_tensors="pt").to(self.device)
                
                with torch.no_grad():
                    generation = self.model.generate(
                        input_ids=desc_inputs.input_ids,
                        attention_mask=desc_inputs.attention_mask,
                        prompt_input_ids=prompt_inputs.input_ids,
                        prompt_attention_mask=prompt_inputs.attention_mask,
                        do_sample=True,
                        temperature=0.6,
                        return_dict_in_generate=True,
                    )
                
                if hasattr(generation, "sequences") and hasattr(generation, "audios_length"):
                    audio = generation.sequences[0, : generation.audios_length[0]]
                    audio_np = audio.to(torch.float32).cpu().numpy().squeeze()
                    if audio_np.ndim > 1:
                        audio_np = audio_np.flatten()
                    
                    logger.info(f"Chunk {idx+1} synthesized ({len(audio_np)/self.sampling_rate:.2f}s).")
                    callback(audio_np)
            except Exception as e:
                logger.error(f"Error generating speech for chunk '{chunk[:100]}': {e}")
