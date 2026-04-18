"""Apostille / Hague Convention validation utilities."""

from ..config import get_hague_members


def is_hague_member(country_code: str) -> bool:
    """Check if a country is a Hague Convention member (apostille accepted)."""
    members = get_hague_members()
    return country_code.upper() in members


def needs_legalization(country_code: str) -> bool:
    """Check if a country requires consular legalization instead of apostille."""
    return not is_hague_member(country_code)


def get_legalization_note(country_code: str) -> str | None:
    """Get a note about legalization requirements for non-Hague countries."""
    if is_hague_member(country_code):
        return None

    notes = {
        "IR": "Iran ist kein Mitglied des Haager Übereinkommens. Eine konsularische Legalisation ist erforderlich.",
        "EG": "Ägypten ist kein Mitglied des Haager Übereinkommens. Eine konsularische Legalisation ist erforderlich.",
        "IQ": "Irak ist kein Mitglied des Haager Übereinkommens. Eine konsularische Legalisation ist erforderlich.",
        "AF": "Afghanistan ist kein Mitglied des Haager Übereinkommens. Eine konsularische Legalisation ist erforderlich.",
        "SY": "Syrien ist kein Mitglied des Haager Übereinkommens. Eine konsularische Legalisation ist erforderlich.",
    }
    return notes.get(country_code.upper(),
        f"Land '{country_code}' ist möglicherweise kein Mitglied des Haager Übereinkommens. Bitte prüfen Sie die Legalisationsanforderungen.")
