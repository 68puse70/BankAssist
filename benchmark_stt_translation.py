"""Benchmarking utility for the existing STT + Translation pipeline.

Measures audio duration, STT latency, translation latency, total latency,
and Real-Time Factor (RTF) for audio files or live microphone input.

Usage:
    python benchmark_stt_translation.py
    python benchmark_stt_translation.py --dir test_audio --language ta
    python benchmark_stt_translation.py --output results.csv
    python benchmark_stt_translation.py --mic --max-utterances 10
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

import numpy as np
import scipy.signal as signal
import soundfile as sf

from indic_assistant.speech.microphone import MicrophoneStream
from indic_assistant.speech.stt import SpeechToText
from indic_assistant.speech.vad import VADManager
from indic_assistant.translation.translator import Translator
from indic_assistant.utils.config import Config
from indic_assistant.utils.logger import logger

SUPPORTED_EXTENSIONS = frozenset({".wav", ".flac", ".ogg", ".mp3"})
CSV_FIELDS = [
    "filename",
    "audio_duration",
    "stt_latency",
    "translation_latency",
    "total_latency",
    "rtf",
    "transcript",
    "translation",
]


@dataclass
class BenchmarkResult:
    filename: str
    audio_duration: float
    stt_latency: float
    translation_latency: float
    total_latency: float
    rtf: float
    transcript: str
    translation: str


def run_mic_benchmark(
    language: str,
    max_utterances: int,
    output_path: Path,
) -> List[BenchmarkResult]:
    """Record speech from the microphone and benchmark STT + translation for
    each utterance.

    Uses the existing ``MicrophoneStream``, ``VADManager``, ``SpeechToText``,
    and ``Translator`` with zero modifications to the pipeline code.
    """
    SAMPLE_RATE = 16_000

    logger.info("Initialising STT engine (first load may take ~60 s on CPU)…")
    stt = SpeechToText()
    translator = Translator()
    vad = VADManager(threshold=Config.VAD_THRESHOLD)
    mic = MicrophoneStream(rate=SAMPLE_RATE)

    results: List[BenchmarkResult] = []
    utterance_count = 0

    print(f"\n{'=' * 70}")
    print("  MICROPHONE BENCHMARK MODE")
    print(f"{'=' * 70}")
    print(f"  Language:        {language}")
    print(f"  Max utterances:  {max_utterances}")
    print(f"  Speak into your microphone — silence for ~0.8 s finalises each utterance.")
    print(f"  Press Ctrl+C at any time to stop early.\n")

    mic.start()
    try:
        while utterance_count < max_utterances:
            utterance_count += 1
            print(f"  [{utterance_count}/{max_utterances}] Speak now…", end="", flush=True)

            speech_segment = None
            for chunk in mic.get_audio_chunks():
                segment = vad.process_chunk(chunk)
                if segment is not None:
                    speech_segment = segment
                    break

            if speech_segment is None or len(speech_segment) == 0:
                print("  No speech detected.")
                vad.reset()
                continue

            duration = len(speech_segment) / SAMPLE_RATE
            print(f"\r  [{utterance_count}/{max_utterances}] Captured {duration:.2f} s of speech.")

            t0 = time.perf_counter()
            try:
                transcript = stt.transcribe(speech_segment, language)
            except Exception:
                logger.exception("STT failed for utterance %d", utterance_count)
                transcript = ""
            stt_latency = time.perf_counter() - t0

            t0 = time.perf_counter()
            try:
                translation = translator.translate_to_english(transcript, language)
            except Exception:
                logger.exception("Translation failed for utterance %d", utterance_count)
                translation = ""
            translation_latency = time.perf_counter() - t0

            total_latency = stt_latency + translation_latency
            rtf = total_latency / duration if duration > 0 else 0.0

            result = BenchmarkResult(
                filename=f"mic_{utterance_count}.wav",
                audio_duration=duration,
                stt_latency=stt_latency,
                translation_latency=translation_latency,
                total_latency=total_latency,
                rtf=rtf,
                transcript=transcript,
                translation=translation,
            )
            results.append(result)
            _print_report(result)

            vad.reset()

    except KeyboardInterrupt:
        print("\n  Benchmark stopped by user.")

    finally:
        mic.close()

    logger.info("Captured %d utterance(s).", utterance_count)
    return results


def load_audio(file_path: Path) -> tuple[np.ndarray, float]:
    """Load audio from *file_path* and return a 16 kHz float32 mono array
    plus the original duration in seconds.

    Multi-channel files are averaged to mono.  Non-16 kHz audio is resampled
    with SciPy's FFT-based resampler, matching ``app.py:load_audio_for_stt``.
    """
    data, samplerate = sf.read(str(file_path))
    duration = len(data) / samplerate
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    if samplerate != 16_000:
        num_samples = int(len(data) * 16_000 / samplerate)
        data = signal.resample(data, num_samples)
    return data.astype(np.float32), duration


def run_benchmark(
    audio_dir: Path,
    language: str,
    output_path: Path,
) -> List[BenchmarkResult]:
    """Process every supported audio file in *audio_dir*, measure STT +
    translation latencies, and return the results.

    The STT engine is initialised once before the loop so that model-loading
    time does not influence per-file measurements.
    """
    audio_files = sorted(
        f for f in audio_dir.iterdir()
        if f.suffix.lower() in SUPPORTED_EXTENSIONS
    )

    if not audio_files:
        logger.warning("No supported audio files found in %s", audio_dir)
        return []

    logger.info("Initialising STT engine (first load may take ~60 s on CPU)…")
    stt = SpeechToText()
    translator = Translator()

    logger.info("Found %d audio file(s).  Starting benchmark…", len(audio_files))
    results: List[BenchmarkResult] = []

    for file_path in audio_files:
        try:
            audio_array, duration = load_audio(file_path)
        except Exception:
            logger.exception("Skipping %s — could not load audio", file_path.name)
            continue

        logger.info("Processing: %s  (%.2f s)", file_path.name, duration)

        t0 = time.perf_counter()
        try:
            transcript = stt.transcribe(audio_array, language)
        except Exception:
            logger.exception("STT failed for %s", file_path.name)
            transcript = ""
        stt_latency = time.perf_counter() - t0

        t0 = time.perf_counter()
        try:
            translation = translator.translate_to_english(transcript, language)
        except Exception:
            logger.exception("Translation failed for %s", file_path.name)
            translation = ""
        translation_latency = time.perf_counter() - t0

        total_latency = stt_latency + translation_latency
        rtf = total_latency / duration if duration > 0 else 0.0

        result = BenchmarkResult(
            filename=file_path.name,
            audio_duration=duration,
            stt_latency=stt_latency,
            translation_latency=translation_latency,
            total_latency=total_latency,
            rtf=rtf,
            transcript=transcript,
            translation=translation,
        )
        results.append(result)
        _print_report(result)

    return results


def _print_report(result: BenchmarkResult) -> None:
    """Print a single file's benchmark result to stdout."""
    sep = "=" * 70
    print(f"\n{sep}")
    print(f"  File:               {result.filename}")
    print(f"  Audio Duration:     {result.audio_duration:.2f} s")
    print(f"  STT Latency:        {result.stt_latency:.2f} s")
    print(f"  Translation Latency: {result.translation_latency:.2f} s")
    print(f"  Total Latency:      {result.total_latency:.2f} s")
    print(f"  RTF:                {result.rtf:.2f} x")
    print(f"  Transcript:         {result.transcript}")
    print(f"  Translation:        {result.translation}")
    print(sep)


def print_summary(results: List[BenchmarkResult]) -> None:
    """Print aggregate statistics across all benchmarked files."""
    n = len(results)
    if n == 0:
        print("\n  No results to summarise.")
        return

    stt_latencies = [r.stt_latency for r in results]
    trans_latencies = [r.translation_latency for r in results]
    total_latencies = [r.total_latency for r in results]
    rtfs = [r.rtf for r in results]

    fastest = min(results, key=lambda r: r.total_latency)
    slowest = max(results, key=lambda r: r.total_latency)

    sep = "=" * 70
    print(f"\n{sep}")
    print("  SUMMARY  STATISTICS")
    print(sep)
    print(f"  Files processed:            {n}")
    print(f"  Avg STT Latency:           {sum(stt_latencies) / n:.2f} s")
    print(f"  Avg Translation Latency:    {sum(trans_latencies) / n:.2f} s")
    print(f"  Avg Total Latency:         {sum(total_latencies) / n:.2f} s")
    print(f"  Avg RTF:                   {sum(rtfs) / n:.2f} x")
    print(f"  Fastest file:              {fastest.filename}  ({fastest.total_latency:.2f} s)")
    print(f"  Slowest file:              {slowest.filename}  ({slowest.total_latency:.2f} s)")
    print(sep)


def save_csv(results: List[BenchmarkResult], path: Path) -> None:
    """Write benchmark results to a CSV file at *path*."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for r in results:
            row = asdict(r)
            row["audio_duration"] = f"{r.audio_duration:.3f}"
            row["stt_latency"] = f"{r.stt_latency:.3f}"
            row["translation_latency"] = f"{r.translation_latency:.3f}"
            row["total_latency"] = f"{r.total_latency:.3f}"
            row["rtf"] = f"{r.rtf:.3f}"
            writer.writerow(row)
    logger.info("Benchmark results saved to %s", path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Benchmark STT + Translation pipeline on audio files or via microphone.",
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path("test_audio"),
        help="Directory containing audio files (default: test_audio/)",
    )
    parser.add_argument(
        "--language",
        type=str,
        default="hi",
        help="Source language code, e.g. hi, ta, te (default: hi).  "
             "Must match Config.STT_LANGUAGE format.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("benchmark_results.csv"),
        help="Path for the output CSV file (default: benchmark_results.csv)",
    )
    parser.add_argument(
        "--mic",
        action="store_true",
        help="Use microphone input instead of audio files",
    )
    parser.add_argument(
        "--max-utterances",
        type=int,
        default=5,
        help="Maximum number of mic utterances to record (default: 5)",
    )
    args = parser.parse_args()

    if args.mic:
        results = run_mic_benchmark(
            language=args.language,
            max_utterances=args.max_utterances,
            output_path=args.output,
        )
    else:
        if not args.dir.is_dir():
            logger.error("Audio directory does not exist: %s", args.dir)
            sys.exit(1)

        results = run_benchmark(
            audio_dir=args.dir,
            language=args.language,
            output_path=args.output,
        )

    if results:
        print_summary(results)
        save_csv(results, args.output)


if __name__ == "__main__":
    main()
