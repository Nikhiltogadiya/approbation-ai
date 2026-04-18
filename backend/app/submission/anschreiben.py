"""Render the Anschreiben as HTML and plain text, using template placeholders only.

NO LLM CALLS. Every sentence is drawn from the YAML templates and only well-defined
placeholders like {{applicant_full_name}} are substituted. This is a deliberate
design choice: an AI-generated legal letter has a much worse downside (wrong legal
citation, hallucinated clause) than upside. Humans can edit the result before
downloading.
"""

from __future__ import annotations

import html
import re
from datetime import date

from .schemas import AnschreibenRequest, AnschreibenResponse, ApplicantData
from .templates import authority_profile, load_template


# Matches {{placeholder_name}} with optional whitespace inside the braces.
_PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")


def _format_address_block(applicant: ApplicantData) -> list[str]:
    lines: list[str] = []
    name = " ".join(part for part in [applicant.first_names, applicant.last_name] if part).strip()
    if applicant.name_suffix:
        name = f"{applicant.name_suffix} {name}"
    if name:
        lines.append(name)
    if applicant.street:
        line = applicant.street
        if applicant.address_suffix:
            line = f"{line}, {applicant.address_suffix}"
        lines.append(line)
    plz_city = " ".join(part for part in [applicant.postal_code, applicant.city] if part).strip()
    if plz_city:
        lines.append(plz_city)
    return lines


def _format_date_de(iso_date: str | None) -> str:
    """Render a YYYY-MM-DD string as a German-style 'DD.MM.YYYY'."""
    if not iso_date:
        iso_date = date.today().isoformat()
    try:
        parts = iso_date.split("-")
        return f"{parts[2]}.{parts[1]}.{parts[0]}"
    except (IndexError, ValueError):
        return iso_date


def _substitute(template: str, substitutions: dict[str, str]) -> str:
    """Replace every {{key}} occurrence with substitutions[key]. Missing keys
    leave the placeholder visible so the user can see what needs filling."""
    def repl(match: re.Match) -> str:
        key = match.group(1)
        return substitutions.get(key, match.group(0))
    return _PLACEHOLDER_RE.sub(repl, template)


def _all_placeholders_empty(template_text: str, substitutions: dict[str, str]) -> bool:
    """Return True when every placeholder in the template substitutes to an
    empty string. Used to decide whether an optional line (like the Berlin
    Aktenzeichen header) should be suppressed entirely when its only values
    are missing, rather than rendered as a bare label ('Ihr Zeichen:')."""
    placeholders = _PLACEHOLDER_RE.findall(template_text)
    if not placeholders:
        return False
    return all(not (substitutions.get(p) or "").strip() for p in placeholders)


def _country_name_de(country_code: str, base: dict) -> str:
    names = base.get("country_names_de", {})
    return names.get(country_code.upper(), country_code.upper())


def _gender_title(gender: str, base: dict, language: str) -> str:
    key = "gender_titles_de" if language == "de" else "gender_titles_en"
    titles = base.get(key, {})
    return titles.get(gender, titles.get("unspecified", "Arzt / Ärztin"))


def _eu_statement(is_eu: bool, base: dict, language: str) -> str:
    key = "eu_statement_de" if language == "de" else "eu_statement_en"
    stmts = base.get(key, {})
    return stmts.get("eu" if is_eu else "non_eu", "")


def _build_substitutions(
    req: AnschreibenRequest,
    base: dict,
) -> dict[str, str]:
    applicant = req.applicant
    language = req.language
    profile = authority_profile(applicant.bundesland)

    subs = {
        "applicant_first_names": applicant.first_names,
        "applicant_last_name": applicant.last_name,
        "applicant_full_name": " ".join(
            [p for p in [applicant.name_suffix, applicant.first_names, applicant.last_name] if p]
        ).strip(),
        "applicant_phone": applicant.phone or "[Telefonnummer]",
        "applicant_email": applicant.email or "[E-Mail]",
        "applicant_city": applicant.city or "[Stadt]",
        "applicant_address_block": "\n".join(_format_address_block(applicant)),
        "authority_name": profile.get("authority_name", ""),
        "authority_department": profile.get("department", ""),
        "authority_address_block": "\n".join(profile.get("address_lines", [])),
        "authority_website": profile.get("website") or "",
        "country_of_training_de": _country_name_de(applicant.country_of_training, base),
        "gender_title_de": _gender_title(applicant.gender, base, "de"),
        "gender_title_en": _gender_title(applicant.gender, base, language),
        "eu_statement_de": _eu_statement(applicant.is_eu_citizen, base, "de"),
        "eu_statement_en": _eu_statement(applicant.is_eu_citizen, base, "en"),
        "current_date_de": _format_date_de(applicant.application_date),
        "current_city": applicant.city or "[Stadt]",
        "aktenzeichen": applicant.aktenzeichen or "",
        "enclosures_list": "\n".join(f"- {e}" for e in req.enclosures) if req.enclosures else "",
    }
    return subs


def _render_plaintext(template: dict, subs: dict[str, str], language: str) -> str:
    greeting = template.get(f"greeting_{language}", "")
    subject = template.get(f"subject_{language}", "")
    body_lines = template.get(f"body_{language}", []) or []
    closing = template.get(f"closing_{language}", "")
    footer = template.get(f"footer_note_{language}", "")
    extra_header = template.get(f"extra_header_{language}", "")

    parts: list[str] = []
    if subject:
        parts.append(_substitute(subject, subs))
        parts.append("")
    if extra_header.strip() and not _all_placeholders_empty(extra_header, subs):
        rendered = _substitute(extra_header, subs).strip()
        if rendered and not _PLACEHOLDER_RE.search(rendered):
            parts.append(rendered)
            parts.append("")
    if greeting:
        parts.append(greeting)
        parts.append("")
    for para in body_lines:
        parts.append(_substitute(para, subs))
        parts.append("")
    parts.append(closing)
    parts.append("")
    parts.append("_______________________________________________")
    name = subs.get("applicant_full_name", "")
    if name:
        parts.append(name)
    if footer:
        parts.append("")
        parts.append(footer)
    return "\n".join(parts)


def _render_html(template: dict, subs: dict[str, str], language: str) -> str:
    greeting = template.get(f"greeting_{language}", "")
    subject = template.get(f"subject_{language}", "")
    body_lines = template.get(f"body_{language}", []) or []
    closing = template.get(f"closing_{language}", "")
    footer = template.get(f"footer_note_{language}", "")
    extra_header = template.get(f"extra_header_{language}", "")

    def esc(s: str) -> str:
        return html.escape(s)

    html_parts: list[str] = []
    html_parts.append('<div class="anschreiben">')

    # Sender address block (top-right of a German business letter).
    sender_lines = subs["applicant_address_block"].split("\n")
    html_parts.append('<div class="anschreiben-sender">')
    for line in sender_lines:
        if line.strip():
            html_parts.append(f"<div>{esc(line)}</div>")
    html_parts.append("</div>")

    # Authority address block (left side).
    html_parts.append('<div class="anschreiben-authority">')
    if subs["authority_name"]:
        html_parts.append(f"<div><strong>{esc(subs['authority_name'])}</strong></div>")
    if subs["authority_department"]:
        html_parts.append(f"<div>{esc(subs['authority_department'])}</div>")
    for line in subs["authority_address_block"].split("\n"):
        if line.strip():
            html_parts.append(f"<div>{esc(line)}</div>")
    html_parts.append("</div>")

    # Date line (right aligned, above subject).
    city = subs["current_city"]
    date_str = subs["current_date_de"]
    if city and date_str:
        html_parts.append(
            f'<div class="anschreiben-date">{esc(city)}, den {esc(date_str)}</div>'
        )

    # Optional extra header (e.g., Aktenzeichen line). Suppressed when all its
    # placeholders resolve to empty values.
    if extra_header.strip() and not _all_placeholders_empty(extra_header, subs):
        rendered = _substitute(extra_header, subs).strip()
        if rendered and not _PLACEHOLDER_RE.search(rendered):
            html_parts.append(
                f'<div class="anschreiben-extra-header">{esc(rendered)}</div>'
            )

    # Subject line.
    if subject:
        html_parts.append(
            f'<div class="anschreiben-subject"><strong>{esc(_substitute(subject, subs))}</strong></div>'
        )

    # Greeting.
    if greeting:
        html_parts.append(f'<p class="anschreiben-greeting">{esc(greeting)}</p>')

    # Body paragraphs.
    for para in body_lines:
        rendered = _substitute(para, subs)
        html_parts.append(f'<p class="anschreiben-para">{esc(rendered)}</p>')

    # Closing + signature line.
    if closing:
        html_parts.append(f'<p class="anschreiben-closing">{esc(closing)}</p>')
    html_parts.append('<div class="anschreiben-signature-line">__________________________</div>')
    full_name = subs.get("applicant_full_name", "")
    if full_name:
        html_parts.append(f'<div class="anschreiben-signature-name">{esc(full_name)}</div>')

    # Inline footer disclaimer.
    if footer:
        html_parts.append(f'<div class="anschreiben-footer">{esc(footer)}</div>')

    html_parts.append("</div>")
    return "\n".join(html_parts)


def _collect_warnings(req: AnschreibenRequest, template: dict) -> list[str]:
    warnings: list[str] = []
    applicant = req.applicant
    if not applicant.phone and not applicant.email:
        warnings.append(
            "Neither phone number nor email is set. The Approbationsbehörde "
            "needs at least one way to reach you - fill either field before "
            "downloading."
            if req.language == "en"
            else "Weder Telefonnummer noch E-Mail sind gesetzt. Die "
            "Approbationsbehörde benötigt mindestens einen Kontaktweg."
        )
    if not req.enclosures:
        warnings.append(
            "You haven't listed any enclosures. Make sure to add the list of "
            "documents you're mailing with the cover sheet."
            if req.language == "en"
            else "Es sind keine Anlagen aufgeführt. Ergänzen Sie die Liste "
            "der beigefügten Dokumente, bevor Sie versenden."
        )
    if applicant.bundesland.upper() not in {"BE", "NW", "BY", "BW"}:
        warnings.append(
            "We don't have a tailored template for this Bundesland - the letter "
            "uses our generic base template. Double-check the authority name, "
            "postal address, and legal citations yourself."
            if req.language == "en"
            else "Für dieses Bundesland liegt uns keine spezielle Vorlage vor - "
            "der Brief verwendet unsere allgemeine Basisvorlage. Bitte den "
            "Behördennamen, die Postanschrift und die Rechtsgrundlagen "
            "selbstständig prüfen."
        )
    return warnings


def render_anschreiben(req: AnschreibenRequest) -> AnschreibenResponse:
    """Main entry point. Builds the HTML, plain text, and checklist for the UI."""
    base = load_template(req.applicant.bundesland)  # merged template
    subs = _build_substitutions(req, base)
    html_doc = _render_html(base, subs, req.language)
    plain = _render_plaintext(base, subs, req.language)

    disclaimer = base.get(f"disclaimer_{req.language}", "").strip()
    checklist = base.get("review_checklist", []) or []
    profile = authority_profile(req.applicant.bundesland)
    aktenzeichen_hint = profile.get(
        f"aktenzeichen_hint_{req.language}",
        profile.get("aktenzeichen_hint_de", ""),
    )

    return AnschreibenResponse(
        language=req.language,
        bundesland=req.applicant.bundesland.upper(),
        authority_name=profile.get("authority_name", ""),
        authority_address_lines=list(profile.get("address_lines", [])),
        authority_website=profile.get("website"),
        html=html_doc,
        plain_text=plain,
        review_checklist=checklist,
        disclaimer=disclaimer,
        aktenzeichen_hint=aktenzeichen_hint,
        warnings=_collect_warnings(req, base),
    )
