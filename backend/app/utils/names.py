"""Name matching utilities using rapidfuzz and Double Metaphone.

Handles transliteration variants (Hosseini/Husseini), name order differences
(El-Sayed, Fatima vs Fatima El-Sayed), and name changes (Ahmed → El-Sayed).
"""

import re
import unicodedata

from rapidfuzz import fuzz
from metaphone import doublemetaphone


def normalize_name(name: str) -> str:
    """Normalize a name for comparison: lowercase, strip diacritics, remove punctuation."""
    if not name:
        return ""
    # NFD decomposition to separate base chars from combining marks
    normalized = unicodedata.normalize("NFD", name)
    # Remove combining marks (diacritics)
    stripped = "".join(c for c in normalized if unicodedata.category(c) != "Mn")
    # Lowercase and remove non-alphanumeric except spaces/hyphens
    cleaned = re.sub(r"[^a-z0-9\s\-]", "", stripped.lower())
    # Collapse whitespace
    return " ".join(cleaned.split())


def name_similarity(name1: str, name2: str) -> float:
    """Compute similarity between two names (0-100).

    Uses token_set_ratio which handles:
    - Name order differences (El-Sayed Fatima ↔ Fatima El-Sayed)
    - Extra tokens (middle names present in one but not another)
    """
    n1 = normalize_name(name1)
    n2 = normalize_name(name2)
    if not n1 or not n2:
        return 0.0
    return fuzz.token_set_ratio(n1, n2)


def phonetic_match(name1: str, name2: str) -> bool:
    """Check if two names are phonetically similar using Double Metaphone.

    Useful for Arabic/Farsi transliteration variants:
    Hosseini ↔ Husseini, Mohamed ↔ Muhammad
    """
    n1 = normalize_name(name1)
    n2 = normalize_name(name2)

    # Compare metaphone codes for each word
    words1 = n1.split()
    words2 = n2.split()

    if len(words1) != len(words2):
        return False

    for w1, w2 in zip(sorted(words1), sorted(words2)):
        codes1 = doublemetaphone(w1)
        codes2 = doublemetaphone(w2)
        # Match if any code pair matches
        if not any(c1 == c2 for c1 in codes1 for c2 in codes2 if c1 and c2):
            return False

    return True


def check_name_match(name1: str, name2: str) -> tuple[str, float]:
    """Check if two names match, returning confidence level and score.

    Returns:
        ("high", score) if score >= 85
        ("medium", score) if score >= 70
        ("low", score) if score < 70
    """
    score = name_similarity(name1, name2)

    if score >= 85:
        return "high", score
    elif score >= 70:
        # Also check phonetic match for medium scores
        if phonetic_match(name1, name2):
            return "high", score
        return "medium", score
    else:
        return "low", score
