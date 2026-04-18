"""Date parsing and age calculation utilities.

All age calculations use the fixed reference date 2026-04-16 to ensure
deterministic results matching the hackathon scoring system.
"""

import re
from datetime import date, datetime


# Fixed reference date for age calculations (hackathon spec)
REFERENCE_DATE = date(2026, 4, 16)

# Date patterns to detect in extracted text
DATE_PATTERNS = [
    # ISO: 2025-09-15
    re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"),
    # German: 15.09.2025 or 15.9.2025
    re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b"),
    # German short: 15.09.25
    re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{2})\b"),
    # Slash format: 15/09/2025
    re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"),
]


def parse_date(date_str: str | None) -> date | None:
    """Parse a date string in various formats to a date object.

    Supports: YYYY-MM-DD, DD.MM.YYYY, DD.MM.YY, DD/MM/YYYY
    """
    if not date_str:
        return None

    date_str = date_str.strip()

    # Try ISO format first
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        pass

    # Try German format DD.MM.YYYY
    try:
        return datetime.strptime(date_str, "%d.%m.%Y").date()
    except ValueError:
        pass

    # Try German short DD.MM.YY
    try:
        d = datetime.strptime(date_str, "%d.%m.%y").date()
        # Assume 2000s for years < 50, 1900s otherwise
        if d.year < 50:
            d = d.replace(year=d.year + 2000)
        return d
    except ValueError:
        pass

    # Try slash format DD/MM/YYYY
    try:
        return datetime.strptime(date_str, "%d/%m/%Y").date()
    except ValueError:
        pass

    return None


def compute_age_days(issue_date_str: str | None, reference: date = REFERENCE_DATE) -> int | None:
    """Compute the age of a document in days from issue date to reference date.

    Returns None if the date cannot be parsed.
    """
    issue_date = parse_date(issue_date_str)
    if issue_date is None:
        return None

    delta = reference - issue_date
    return delta.days


def is_expired_max_age(age_days: int | None, max_age_days: int) -> bool:
    """Check if a document exceeds its maximum age limit.

    Uses inclusive comparison: age_days <= max_age_days is valid.
    """
    if age_days is None:
        return False  # Can't determine -don't flag
    return age_days > max_age_days


def is_document_expired(expiry_date_str: str | None, reference: date = REFERENCE_DATE) -> bool:
    """Check if a document's own expiry date has passed."""
    expiry = parse_date(expiry_date_str)
    if expiry is None:
        return False
    return expiry < reference


def has_date_in_text(text: str) -> bool:
    """Check if any recognizable date format appears in text."""
    for pattern in DATE_PATTERNS:
        if pattern.search(text):
            return True
    return False
