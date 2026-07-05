from indic_assistant.speech.speech_formatter.config import FormatterConfig
from indic_assistant.speech.speech_formatter.registry import LanguageRegistry
from indic_assistant.speech.speech_formatter.speech_document import SpeechDocument
from indic_assistant.speech.speech_formatter import cleanup, numbers, banking, structure, conversational, endings, validation

from indic_assistant.speech.speech_formatter.languages.english import EnglishModule
from indic_assistant.speech.speech_formatter.languages.hindi import HindiModule
from indic_assistant.speech.speech_formatter.languages.marathi import MarathiModule
from indic_assistant.speech.speech_formatter.languages.bengali import BengaliModule
from indic_assistant.speech.speech_formatter.languages.gujarati import GujaratiModule
from indic_assistant.speech.speech_formatter.languages.punjabi import PunjabiModule
from indic_assistant.speech.speech_formatter.languages.tamil import TamilModule
from indic_assistant.speech.speech_formatter.languages.telugu import TeluguModule
from indic_assistant.speech.speech_formatter.languages.kannada import KannadaModule
from indic_assistant.speech.speech_formatter.languages.malayalam import MalayalamModule

LanguageRegistry.register(
    EnglishModule(), HindiModule(), MarathiModule(),
    BengaliModule(), GujaratiModule(), PunjabiModule(),
    TamilModule(), TeluguModule(), KannadaModule(), MalayalamModule(),
)


def format_for_tts(
    text: str,
    language: str = "en",
    config: FormatterConfig | None = None,
) -> str:
    if not text or not text.strip():
        return text

    cfg = config or FormatterConfig()
    lang = LanguageRegistry.get(language)

    doc = SpeechDocument.from_text(text, language)
    protection_registry = banking.ProtectionRegistry()

    # Stage 1: Cleanup
    doc.text = cleanup.clean(doc.text)

    # Stage 1b: Abbreviation expansion
    if cfg.expand_abbreviations:
        doc.text = cleanup.expand_abbreviations(doc.text, lang)

    # Stage 2: Protect banking identifiers + do-not-rewrite entities
    if cfg.protect_identifiers:
        doc.text, protection_registry = banking.protect_identifiers(
            doc.text, protection_registry
        )
    if cfg.protect_bank_names:
        doc.text, protection_registry = banking.protect_do_not_rewrite(
            doc.text, lang, protection_registry
        )
    if cfg.protect_urls:
        doc.text = cleanup.replace_urls(doc.text, language)
        doc.text = cleanup.strip_emails(doc.text)

    # Stage 3: Structure formatting (headings, lists, sentences, punctuation)
    doc.text = structure.format_structure(
        doc.text, lang, max_words=cfg.target_sentence_length
    )

    # Stage 4: Number normalization
    doc.text = numbers.apply_rendering(doc.text, lang)

    # Stage 5: Conversational rewriting
    if cfg.conversational_rewrite:
        doc.text = conversational.apply_conversational_rules(doc.text, lang)

    # Stage 6: Friendly ending
    if cfg.add_friendly_ending:
        doc.text = endings.add_friendly_ending(doc.text, lang)

    # Stage 7: Restore protected entities
    if cfg.protect_identifiers or cfg.protect_bank_names:
        doc.text = banking.restore_all(doc.text, protection_registry, lang)

    # Stage 8: Validation
    if cfg.enable_validation:
        validator = validation.Validator()
        vresult = validator.validate(doc.text, language)
        if not vresult.passed and cfg.debug_mode:
            import logging
            logging.warning(f"Validation issues: {vresult.issues}")

    # Stage 9: Final cleanup
    doc.text = cleanup.normalize_whitespace(doc.text)

    return doc.to_plain_text()
