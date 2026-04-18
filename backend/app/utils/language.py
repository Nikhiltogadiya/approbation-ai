"""Language detection using fastText lid218e via fast-langdetect.

Detects 217 languages including reliable Farsi vs Arabic discrimination.
Returns ISO 639-1 language codes (e.g., 'de', 'en', 'fa', 'ar').
"""

from fast_langdetect import detect


def detect_language(text: str, min_length: int = 20) -> str | None:
    """Detect the primary language of a text.

    Args:
        text: The text to analyze
        min_length: Minimum text length for reliable detection

    Returns:
        ISO 639-1 language code (e.g., 'de', 'en', 'fa', 'ar') or None
    """
    if not text or len(text.strip()) < min_length:
        return None

    try:
        result = detect(text)
        # fast-langdetect returns [{"lang": "xx", "score": 0.99}, ...]
        if isinstance(result, list) and result:
            return result[0].get("lang", None)
        elif isinstance(result, dict):
            return result.get("lang", None)
        return None
    except Exception:
        return None


def is_german_or_english(lang_code: str | None) -> bool:
    """Check if the detected language is German or English (acceptable languages)."""
    return lang_code in ("de", "en")


def needs_translation(lang_code: str | None) -> bool:
    """Check if a document in this language requires a certified German translation."""
    if lang_code is None:
        return False
    return lang_code not in ("de", "en")
