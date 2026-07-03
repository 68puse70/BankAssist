"""
Quick TTS test — skips RAG entirely.
Usage: python test_tts_quick.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if sys.platform.startswith("win"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from indic_assistant.tts.engine import TTSEngine
import numpy as np
import scipy.io.wavfile as wavfile


SAMPLE_TEXTS = {
    "KYC": (
        "उपलब्ध कराए गए साक्ष्यों के आधार पर, यहां आपको केवाईसी "
        "आवश्यकताओं के बारे में जानने की आवश्यकता है। जब केवाईसी "
        "अनिवार्य रूप से आवश्यक हो, खाता-आधारित संबंध शुरू करने के समय "
        "₹50,000 के बराबर या उससे अधिक का लेन-देन होने पर केवाईसी "
        "कराना होगा।"
    ),
    "SHORT": "नमस्ते, आप कैसे हैं? यह एक परीक्षण है।",
    "BANKING": (
        "यूनियन बैंक ऑफ इंडिया में खाता खोलने के लिए आधार कार्ड, "
        "पैन कार्ड और पासपोर्ट साइज फोटो की आवश्यकता होती है। "
        "कृपया अपनी निकटतम शाखा में संपर्क करें।"
    ),
    "ALL": (
        "📄 RBI के नियमों के अनुसार KYC अनिवार्य है [स्रोत 1]। "
        "आपको ₹50,000 तक का लेन-देन करने पर OVD जमा करना होगा। "
        "इसमें 25% की दर से ब्याज लगेगा और 3.5% अतिरिक्त शुल्क होगा। "
        "कृपया https://bank.example.com पर जाएँ या 1800 22 2244 पर कॉल करें। "
        "PAN कार्ड, आधार कार्ड और पासपोर्ट साइज फोटो जरूरी है। "
        "UPI और ATM सेवाएँ 24×7 उपलब्ध हैं। "
        "FD पर 7.5% ब्याज मिलता है, RD पर 6.5%। "
        "EMI का विकल्प भी उपलब्ध है। "
        "OTP और SMS के माध्यम से लेन-देन की पुष्टि होती है। "
        "नरेगा जॉब कार्ड भी OVD के रूप में मान्य है। "
        "सावधानी: अपना PIN किसी से साझा न करें। "
        "PDF फॉर्म डाउनलोड करने के लिए हमारी वेबसाइट पर जाएँ। "
        "5 में से 3 ग्राहक इस सेवा से संतुष्ट हैं। "
        "टोल-फ्री हेल्पलाइन: 1800 123 4567।"
    ),
}


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Quick TTS test")
    parser.add_argument("--text", choices=list(SAMPLE_TEXTS.keys()), default="ALL",
                        help="Which sample text to use")
    parser.add_argument("--out", default="test_output.wav",
                        help="Output WAV file path")
    parser.add_argument("--speaker", default="Rohit",
                        help="Speaker name (Rohit, Madhur, Aditi, Karan, Sushma)")
    parser.add_argument("--preview", action="store_true",
                        help="Only show cleaned text, skip audio generation")
    args = parser.parse_args()

    SPEAKER_DESCRIPTIONS = {
        "Rohit": "Rohit speaks Hindi at a moderate pace with a clear Indian accent and monotone tone. The recording is very high quality with no background noise.",
        "Madhur": "Madhur is a male speaker with a low-pitched, calm voice who speaks Hindi at a normal pace with a clear Indian accent. The recording is very high quality with no background noise.",
        "Aditi": "Aditi speaks Hindi at a normal pace in a calm, moderate-pitched voice with a clear Indian accent. The recording is very high quality with no background noise.",
        "Karan": "Karan speaks Hindi with a clear Indian accent in an engaging, high-pitched voice at a slightly faster pace than normal. The recording is very high quality with no background noise.",
        "Sushma": "Sushma speaks Hindi with a clear Indian accent in a soft, warm voice at a slightly faster pace than normal. The recording is very close with no background noise.",
    }

    text = SAMPLE_TEXTS[args.text]
    desc = SPEAKER_DESCRIPTIONS.get(args.speaker, SPEAKER_DESCRIPTIONS["Rohit"])

    print(f"Speaker: {args.speaker}")
    print(f"Output: {args.out}")
    print()
    print("=== RAW TEXT ===")
    print(text)
    print()

    if args.preview:
        tts = TTSEngine()
        cleaned = tts.clean_text_for_tts(text, "hi")
        print("=== CLEANED TEXT ===")
        print(cleaned)
        print()
        print("Preview only — no audio generated. Use --preview to compare, or omit it to generate audio.")
        return

    print("Loading TTS engine...")
    tts = TTSEngine()

    audio_chunks = []
    def collect(chunk):
        audio_chunks.append(chunk)

    print("Generating audio...")
    tts.generate_streaming(text, desc, collect)

    if not audio_chunks:
        print("ERROR: No audio generated!")
        return

    full = np.concatenate(audio_chunks)
    peak = np.max(np.abs(full))
    if peak > 0:
        full_int16 = np.int16(full / peak * 32767)
    else:
        full_int16 = np.int16(full)
    wavfile.write(args.out, tts.sampling_rate, full_int16)

    duration = len(full) / tts.sampling_rate
    print(f"Done! {duration:.1f}s audio saved to '{args.out}'")


if __name__ == "__main__":
    main()
