"""Fill the official Antrag PDFs (Baden-Württemberg, Berlin LAGeSo) with the
applicant's data using pypdf.

Each Bundesland's PDF uses its own field names (in German). We map our internal
ApplicantData schema into each PDF's naming via hand-curated dictionaries below.

No creative interpretation happens here - this is pure field-by-field copying
of values the user has already reviewed and confirmed.
"""

from __future__ import annotations

import io
from datetime import date
from pathlib import Path

import pypdf

from .schemas import ApplicantData
from .templates import form_path_for


# ---------------------------------------------------------------------------
# Field maps. Keys are field names inside each PDF (exactly as stored in the
# AcroForm dictionary); values are the applicant-data keys we pull from.
# ---------------------------------------------------------------------------

def _format_dob_de(iso_date: str) -> str:
    """YYYY-MM-DD -> DD.MM.YYYY (the format German forms expect)."""
    try:
        y, m, d = iso_date.split("-")
        return f"{d}.{m}.{y}"
    except ValueError:
        return iso_date


def _gender_de(gender: str) -> str:
    return {
        "male": "männlich",
        "female": "weiblich",
        "diverse": "divers",
        "unspecified": "",
    }.get(gender, "")


def _today_de() -> str:
    today = date.today()
    return f"{today.day:02d}.{today.month:02d}.{today.year}"


def _ort_datum(applicant: ApplicantData) -> str:
    city = applicant.city or "[Ort]"
    if applicant.application_date:
        return f"{city}, den {_format_dob_de(applicant.application_date)}"
    return f"{city}, den {_today_de()}"


def _berlin_values(applicant: ApplicantData) -> dict[str, str]:
    """Values for Berlin LAGeSo's 21-field Antrag."""
    full_address = applicant.street
    if applicant.address_suffix:
        full_address = f"{full_address} ({applicant.address_suffix})"
    return {
        "name": applicant.last_name,
        "namenszusatz": applicant.name_suffix or "",
        "geburtsname": applicant.birth_name or "",
        "vorname": applicant.first_names,
        "geburtsdatum": _format_dob_de(applicant.date_of_birth),
        "geschlecht": _gender_de(applicant.gender),
        "staatsangehörigkeit": applicant.nationality,
        "geburtsort": applicant.place_of_birth,
        "straße": full_address,
        "adresszusatz": "",  # we already folded address_suffix into straße
        "plz": applicant.postal_code,
        "ort": applicant.city,
        "telefon": applicant.phone,
        "email": applicant.email,
        "ort_datum": _ort_datum(applicant),
        # Payment fields (überweisung / lastschrift / iban / bic / kontoinhaber / bank)
        # are deliberately left blank - the user should fill these by hand after they
        # decide on payment method. Leaving them empty avoids assuming anything.
    }


def _bw_values(applicant: ApplicantData) -> dict[str, str]:
    """Values for Baden-Württemberg's 55-field Antrag (non-EU variant)."""
    # The BW form has many Kontrollkästchen checkboxes, timeline fields (von / bis),
    # and slots for Aktenzeichen at other authorities. We only fill what we can
    # confidently populate from the applicant data - leaving the rest blank so the
    # user can complete them during review.
    return {
        "Familienname": applicant.last_name,
        "Vornamen": applicant.first_names,
        "Geburtsname": applicant.birth_name or "",
        "Geburtsdatum": _format_dob_de(applicant.date_of_birth),
        "Geburtsort": applicant.place_of_birth,
        "Staatsangehörigkeit": applicant.nationality,
        "Studienland": "",  # filled by the user from their diploma - we don't force a value
        "Postanschrift in Deutschland": _format_postal(applicant),
        "Telefonnummer": applicant.phone,
        "E-Mail-Adresse": applicant.email,
        "Aufenthalt in Deutschland seit": "",  # not in our data; user fills by hand
        "Ort_Datum": _ort_datum(applicant),
        "Datum18_af_date": _today_de(),
        "Aktenzeichen_Behoerde": applicant.aktenzeichen or "",
        # Timeline, checkboxes (1-16), secondary authorities, university details,
        # and enclosure lists (Unterlage_01..03) are intentionally left blank.
    }


def _format_postal(applicant: ApplicantData) -> str:
    parts = []
    if applicant.street:
        line = applicant.street
        if applicant.address_suffix:
            line = f"{line}, {applicant.address_suffix}"
        parts.append(line)
    plz_city = " ".join(x for x in [applicant.postal_code, applicant.city] if x)
    if plz_city:
        parts.append(plz_city)
    return ", ".join(parts)


_FIELD_BUILDERS = {
    "BE": _berlin_values,
    "BW": _bw_values,
}


def fill_antrag(applicant: ApplicantData) -> bytes:
    """Return the filled Antrag PDF as raw bytes.

    Raises ValueError if we don't have a fillable form for the requested Bundesland.
    """
    code = (applicant.bundesland or "").upper()
    source = form_path_for(code)
    if source is None:
        raise ValueError(
            f"No fillable Antrag PDF available for Bundesland {code!r}. "
            "Supported: BE (Berlin LAGeSo), BW (Baden-Württemberg)."
        )
    builder = _FIELD_BUILDERS.get(code)
    if builder is None:
        raise ValueError(f"No field-map builder registered for Bundesland {code!r}.")

    values = {k: v for k, v in builder(applicant).items() if v is not None}

    reader = pypdf.PdfReader(str(source))
    writer = pypdf.PdfWriter(clone_from=reader)
    for page in writer.pages:
        # Unmatched keys are ignored silently by pypdf - safe to pass the full dict
        # to every page.
        writer.update_page_form_field_values(page, values)

    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def list_filled_fields(applicant: ApplicantData) -> dict[str, str]:
    """Return the field-name → value map that WOULD be written, without running
    pypdf. Used by the frontend preview so the user sees exactly what will be
    poured into the form before they commit to a download."""
    code = (applicant.bundesland or "").upper()
    builder = _FIELD_BUILDERS.get(code)
    if not builder:
        return {}
    return {k: v for k, v in builder(applicant).items() if v}
