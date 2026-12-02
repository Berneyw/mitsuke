"""Single source of truth for supported learning languages and sentence translation targets (toolkit-free)."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LangSpec:
    """Metadata and service identifiers for a supported learning language."""
    code: str
    name: str
    native_name: str
    bcp47: str
    ocr_capability: str
    wiktionary_key: str
    kaikki_lang: str
    dict_filename: str
    tts_prefix: str
    wikimedia_prefix: str
    space_delimited: bool
    audio_samples: tuple[str, ...]
    try_words: tuple[str, ...] = ()


LANGUAGES: dict[str, LangSpec] = {
    "de": LangSpec(
        code="de",
        name="German",
        native_name="Deutsch",
        bcp47="de-DE",
        ocr_capability="Language.OCR~~~de-DE",
        wiktionary_key="de",
        kaikki_lang="German",
        dict_filename="dict.sqlite",
        tts_prefix="de",
        wikimedia_prefix="De-",
        space_delimited=True,
        audio_samples=("Haus", "Abschlussball"),
        try_words=("räumt auf", "auf jeden Fall", "warten auf", "Kühlschrank"),
    ),
    "ja": LangSpec(
        code="ja",
        name="Japanese",
        native_name="日本語",
        bcp47="ja-JP",
        ocr_capability="Language.OCR~~~ja-JP",
        wiktionary_key="ja",
        kaikki_lang="Japanese",
        dict_filename="dict_ja.sqlite",
        tts_prefix="ja",
        wikimedia_prefix="Ja-",
        space_delimited=False,
        audio_samples=("猫", "図書館"),
        try_words=("猫", "図書館", "食べる", "ありがとう"),
    ),
    "ko": LangSpec(
        code="ko",
        name="Korean",
        native_name="한국어",
        bcp47="ko-KR",
        ocr_capability="Language.OCR~~~ko-KR",
        wiktionary_key="ko",
        kaikki_lang="Korean",
        dict_filename="dict_ko.sqlite",
        tts_prefix="ko",
        wikimedia_prefix="Ko-",
        space_delimited=True,
        audio_samples=("사랑", "도서관"),
        try_words=("사랑", "도서관", "먹다", "감사합니다"),
    ),
}

# Target languages offered for whole-sentence / whole-screen translation: (code, native label).
TARGET_LANGUAGES: list[tuple[str, str]] = [
    ("en", "English"),
    ("ru", "Русский"),
    ("uk", "Українська"),
    ("pl", "Polski"),
    ("tr", "Türkçe"),
    ("es", "Español"),
    ("fr", "Français"),
    ("it", "Italiano"),
    ("pt", "Português"),
    ("nl", "Nederlands"),
    ("cs", "Čeština"),
    ("ja", "日本語"),
    ("zh-CN", "中文"),
    ("ko", "한국어"),
]
TARGET_LANG_CODES: tuple[str, ...] = tuple(code for code, _ in TARGET_LANGUAGES)


def is_valid_lang(code: str) -> bool:
    """True when code is a supported learning language."""
    return isinstance(code, str) and code in LANGUAGES


def get_lang(code: str) -> LangSpec:
    """Returns the LangSpec for a supported learning language code."""
    if not isinstance(code, str) or code not in LANGUAGES:
        raise ValueError(f"Unsupported language: {code!r}")
    return LANGUAGES[code]


def dict_path(data_dir, code: str) -> Path:
    """Returns the SQLite dictionary file path for the given learning language."""
    return Path(data_dir) / get_lang(code).dict_filename
