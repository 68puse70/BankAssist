from importlib import import_module

from .speech_formatter import format_for_tts

_SPEECH_EXPORTS = {
    "SpeechToText": ".stt",
    "VADManager": ".vad",
    "VADState": ".vad",
    "MicrophoneStream": ".microphone",
    "find_default_input_device": ".microphone",
    "RealtimeSTTProcessor": ".realtime_stt",
    "RealtimeSTTLoop": ".realtime_stt",
}
__all__ = ["format_for_tts", *_SPEECH_EXPORTS]


def __getattr__(name: str):
    module_name = _SPEECH_EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    return getattr(import_module(module_name, __name__), name)
