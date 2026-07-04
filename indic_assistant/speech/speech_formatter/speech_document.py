from dataclasses import dataclass, field
from typing import Literal


SegmentType = Literal[
    "speech",
    "pause",
    "emphasis",
    "identifier",
    "protected",
]


@dataclass
class SpeechSegment:
    text: str
    segment_type: SegmentType = "speech"
    prosody: dict | None = None
    lang: str | None = None


@dataclass
class SpeechDocument:
    text: str
    language: str
    segments: list[SpeechSegment] = field(default_factory=list)

    def to_plain_text(self) -> str:
        if self.segments:
            return " ".join(s.text for s in self.segments if s.text)
        return self.text

    def to_ssml(self) -> str:
        parts = ["<speak>"]
        for seg in self.segments or [SpeechSegment(text=self.text)]:
            if seg.segment_type == "pause":
                parts.append(f'<break time="{seg.text}s"/>')
            elif seg.segment_type == "emphasis":
                parts.append(f"<emphasis level='strong'>{seg.text}</emphasis>")
            else:
                lang_attr = f' xml:lang="{seg.lang}"' if seg.lang else ""
                parts.append(f"<s{lang_attr}>{seg.text}</s>")
        parts.append("</speak>")
        return "".join(parts)

    @classmethod
    def from_text(cls, text: str, language: str) -> "SpeechDocument":
        return cls(text=text, language=language)
