import io
import os
import sys
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("tts_server")

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

import torch
import numpy as np
import soundfile as sf
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

app = FastAPI(title="Remote TTS Server")

# ---------------------------------------------------------------------------
# Config from environment
# ---------------------------------------------------------------------------
API_KEY = os.getenv("TTS_API_KEY", "")
MODEL_NAME = os.getenv("TTS_MODEL", "ai4bharat/indic-parler-tts")
DEVICE = os.getenv("TTS_DEVICE", "cuda")

# ---------------------------------------------------------------------------
# Lazy-loaded TTS engine
# ---------------------------------------------------------------------------
_engine = None


def get_engine():
    global _engine
    if _engine is not None:
        return _engine
    logger.info(f"Loading TTS model {MODEL_NAME} on {DEVICE}...")
    from transformers import AutoTokenizer, AutoFeatureExtractor
    from parler_tts import ParlerTTSForConditionalGeneration

    torch_dtype = torch.bfloat16 if DEVICE == "cuda" and torch.cuda.is_bf16_supported() else torch.float32
    model = ParlerTTSForConditionalGeneration.from_pretrained(
        MODEL_NAME, attn_implementation="eager", torch_dtype=torch_dtype
    ).to(device=DEVICE, dtype=torch_dtype)
    if getattr(model, "generation_config", None) is None:
        from transformers import GenerationConfig
        try:
            model.generation_config = GenerationConfig.from_pretrained(MODEL_NAME)
        except Exception:
            model.generation_config = GenerationConfig.from_model_config(model.config)
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    desc_tokenizer = AutoTokenizer.from_pretrained("google/flan-t5-large")
    fe = AutoFeatureExtractor.from_pretrained(MODEL_NAME)
    sr = model.audio_encoder.config.sampling_rate
    _engine = {"model": model, "tokenizer": tokenizer, "desc_tokenizer": desc_tokenizer,
               "feature_extractor": fe, "sampling_rate": sr, "device": DEVICE, "torch_dtype": torch_dtype}
    logger.info(f"TTS model loaded (sampling_rate={sr})")
    return _engine


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------
class TTSRequest(BaseModel):
    text: str
    speaker_desc: str = "A male speaker speaks at a moderate pace with a clear, monotone tone. The recording is very high quality with no background noise."
    language: str = "hi"


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# TTS endpoint
# ---------------------------------------------------------------------------
@app.post("/tts")
async def synthesize(body: TTSRequest, request: Request):
    if API_KEY:
        key = request.headers.get("X-API-Key", "")
        if key != API_KEY:
            raise HTTPException(status_code=401, detail="Invalid API key")

    engine = get_engine()
    model = engine["model"]
    tokenizer = engine["tokenizer"]
    desc_tokenizer = engine["desc_tokenizer"]
    sr = engine["sampling_rate"]
    device = engine["device"]
    torch_dtype = engine["torch_dtype"]

    text = body.text
    speaker_desc = body.speaker_desc
    language = body.language

    import nltk
    nltk.download("punkt_tab", quiet=True)

    # clean text inline (same logic as TTSEngine.clean_text_for_tts)
    import re
    text_clean = text
    text_clean = re.sub(r'\*\*(.+?)\*\*', r'\1', text_clean)
    text_clean = re.sub(r'(?<!\*)\*(?!\*)(.+?)\*(?!\*)', r'\1', text_clean)
    text_clean = re.sub(r'__(.+?)__', r'\1', text_clean)
    text_clean = re.sub(r'(?<!_)_(?!_)(.+?)_(?!_)', r'\1', text_clean)
    text_clean = re.sub(r'~~(.+?)~~', r'\1', text_clean)
    text_clean = re.sub(r'`(.+?)`', r'\1', text_clean)
    text_clean = re.sub(r'```[\s\S]*?```', '', text_clean)
    text_clean = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text_clean)
    text_clean = re.sub(r'https?://\S+', '', text_clean)
    text_clean = re.sub(r'www\.\S+', '', text_clean)
    text_clean = re.sub(r'\S+@\S+\.\S+', '', text_clean)
    text_clean = re.sub(r'<[^>]+>', '', text_clean)
    text_clean = text_clean.replace("₹", " रुपये ")
    text_clean = text_clean.replace("Rs.", " रुपये ")
    text_clean = text_clean.replace("Rs", " रुपये ")
    text_clean = text_clean.replace("%", " प्रतिशत ")
    text_clean = text_clean.replace("/", " या ")
    text_clean = text_clean.replace("&", " और ")
    text_clean = text_clean.replace("+", " प्लस ")
    text_clean = text_clean.replace("=", " बराबर ")
    text_clean = text_clean.replace("@", " एट ")
    text_clean = text_clean.replace("#", " नंबर ")
    if language == "hi":
        abbrev_map = {"RBI": "आरबीआई", "UBI": "यूबीआई", "ATM": "एटीएम", "SMS": "एसएमएस",
                      "OTP": "ओटीपी", "FD": "एफडी", "RD": "आरडी", "EMI": "ईएमआई",
                      "UPI": "यूपीआई", "KYC": "केवाईसी", "PAN": "पैन", "PIN": "पिन", "PDF": "पीडीएफ"}
        for k, v in abbrev_map.items():
            text_clean = re.sub(r'\b' + k + r'\b', v, text_clean, flags=re.IGNORECASE)
    if language == "en":
        text_clean = re.sub(r'\b(\d+)(st|nd|rd|th)\b', lambda m: _num_to_words(m.group(1)) + m.group(2), text_clean)
        text_clean = re.sub(r'\b(\d+)\.(\d+)\b', lambda m: _num_to_words(m.group(1)) + " point " + _num_to_words(m.group(2)), text_clean)
        text_clean = re.sub(r'\b\d{1,3}(?:,\d{3})+\b', lambda m: " " + _num_to_words(m.group(0).replace(",", "")) + " ", text_clean)
        text_clean = re.sub(r'\b\d+\b', lambda m: " " + _num_to_words(m.group(0)) + " ", text_clean)
    else:
        digit_word = {"0": "शून्य", "1": "एक", "2": "दो", "3": "तीन", "4": "चार",
                      "5": "पाँच", "6": "छह", "7": "सात", "8": "आठ", "9": "नौ"}
        for d, w in digit_word.items():
            text_clean = text_clean.replace(d, f" {w} ")
    text_clean = re.sub(r'\.{3,}', " ", text_clean)
    text_clean = re.sub(r'[()\[\]{}<>]', " ", text_clean)
    text_clean = re.sub(r'[^\w\s.\!?,\-;\':]', " ", text_clean)
    text_clean = re.sub(r'\s+', ' ', text_clean).strip()

    if not text_clean:
        raise HTTPException(status_code=400, detail="Empty text after cleaning")

    logger.info(f"Generating TTS: text_len={len(text_clean)}, language={language}")

    desc_inputs = desc_tokenizer(speaker_desc, return_tensors="pt").to(device)

    # chunk text
    sentences = nltk.sent_tokenize(text_clean)
    chunks = []
    for sent in sentences:
        words = sent.split()
        if len(words) <= 25:
            chunks.append(sent)
        else:
            for i in range(0, len(words), 25):
                chunks.append(" ".join(words[i:i + 25]))
    logger.info(f"Text split into {len(chunks)} chunks")

    audio_parts = []
    for idx, chunk in enumerate(chunks):
        if not chunk.strip():
            continue
        logger.info(f"Chunk {idx+1}/{len(chunks)}")
        prompt_inputs = tokenizer(chunk, return_tensors="pt").to(device)
        with torch.no_grad():
            generation = model.generate(
                input_ids=desc_inputs.input_ids,
                attention_mask=desc_inputs.attention_mask,
                prompt_input_ids=prompt_inputs.input_ids,
                prompt_attention_mask=prompt_inputs.attention_mask,
                do_sample=True,
                return_dict_in_generate=True,
                return_legacy_cache=True,
                max_new_tokens=4096,
            )
        if hasattr(generation, "sequences") and hasattr(generation, "audios_length"):
            audio = generation.sequences[0, : generation.audios_length[0]]
            audio_np = audio.to(torch.float32).cpu().numpy().squeeze()
            if audio_np.ndim > 1:
                audio_np = audio_np.flatten()
            audio_parts.append(audio_np)

    if not audio_parts:
        raise HTTPException(status_code=500, detail="No audio generated")

    full_audio = np.concatenate(audio_parts)
    logger.info(f"TTS done: {len(full_audio)/sr:.2f}s audio")

    buf = io.BytesIO()
    sf.write(buf, full_audio, sr, format="WAV", subtype="PCM_16")
    buf.seek(0)
    return Response(content=buf.read(), media_type="audio/wav")


# ---------------------------------------------------------------------------
# Number-to-words helper (duplicated for self-containment)
# ---------------------------------------------------------------------------
def _num_to_words(num_str: str) -> str:
    num_str = num_str.lstrip("0")
    if not num_str:
        return "zero"
    n = int(num_str)
    if n == 0:
        return "zero"
    ones = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
            "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
            "seventeen", "eighteen", "nineteen"]
    tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    def _under_1000(num):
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


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8080"))
    host = os.getenv("HOST", "0.0.0.0")
    logger.info(f"Starting TTS server on {host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="info")
