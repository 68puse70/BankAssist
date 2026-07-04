from dataclasses import dataclass, field


@dataclass
class FormatterConfig:
    remove_citations: bool = True
    rewrite_lists: bool = True
    rewrite_headings: bool = True
    conversational_rewrite: bool = True
    expand_abbreviations: bool = False
    add_friendly_ending: bool = True
    use_ssml: bool = False
    target_sentence_length: int = 15
    enable_validation: bool = True
    strict_language_purity: bool = True

    # Protection
    protect_identifiers: bool = True
    protect_bank_names: bool = True
    protect_urls: bool = True

    # Debug
    debug_mode: bool = False
