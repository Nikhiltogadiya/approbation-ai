"""Build the physical-envelope checklist: which documents go in, tick-boxes, and
notes about pre-submission verification."""

from __future__ import annotations

import html

from .schemas import ApplicantData, ChecklistRequest, ChecklistResponse
from .templates import authority_profile


# The 18 KI-Check document classes with short labels per language. Kept in sync
# with the other frontend/backend labelers.
_DOC_LABELS = {
    "ANTRAG_APPROBATION": {
        "de": "Antrag auf Approbation (unterschrieben)",
        "en": "Approbation application form (signed)",
    },
    "CV_SIGNED": {"de": "Tabellarischer Lebenslauf (unterschrieben)", "en": "Tabular CV (signed)"},
    "DIPLOMA": {"de": "Diplom / Medical Degree (beglaubigte Kopie + Übersetzung + ggf. Apostille)", "en": "Medical diploma (certified copy + translation + apostille if required)"},
    "CURRICULUM": {"de": "Studienplan / Transcript (beglaubigte Kopie + Übersetzung)", "en": "Study curriculum / transcript (certified copy + translation)"},
    "ARBEITSZEUGNIS": {"de": "Arbeitszeugnisse (beglaubigte Kopien + Übersetzung)", "en": "Employment certificates (certified copies + translation)"},
    "LICENSE": {"de": "Berufslizenz Heimatland (beglaubigte Kopie + Apostille + Übersetzung)", "en": "Home-country medical license (certified copy + apostille + translation)"},
    "PASSPORT": {"de": "Reisepass (beglaubigte Kopie, aktuell gültig)", "en": "Passport (certified copy, currently valid)"},
    "MELDEBESCHEINIGUNG": {"de": "Meldebescheinigung", "en": "Residence registration (Meldebescheinigung)"},
    "BIRTH_CERT": {"de": "Geburtsurkunde (beglaubigte Kopie + ggf. Apostille + Übersetzung)", "en": "Birth certificate (certified copy + apostille if non-EU + translation)"},
    "NAME_CHANGE": {"de": "Heiratsurkunde / Namensänderung (beglaubigte Kopie + Übersetzung)", "en": "Marriage certificate / name change (certified copy + translation)"},
    "EU_FUEHRUNGSZEUGNIS": {"de": "Europäisches Führungszeugnis (Belegart O, Original, max. 90 Tage alt)", "en": "European police clearance (Belegart O, original, max 90 days old)"},
    "HEIMAT_FUEHRUNGSZEUGNIS": {"de": "Führungszeugnis Heimatland (Original, max. 90 Tage alt, ggf. Apostille + Übersetzung)", "en": "Home-country police clearance (original, max 90 days old, apostille + translation if required)"},
    "GOOD_STANDING": {"de": "Certificate of Good Standing (Original, max. 90 Tage alt, ggf. Übersetzung)", "en": "Certificate of Good Standing (original, max 90 days old, translation if needed)"},
    "AERZTLICHE_BESCHEINIGUNG": {"de": "Ärztliche Bescheinigung über die gesundheitliche Eignung (Original, max. 90 Tage alt)", "en": "Medical fitness certificate (original, max 90 days old)"},
    "B2_CERT": {"de": "Deutsches Sprachzertifikat ab B2 (beglaubigte Kopie, max. 3 Jahre alt)", "en": "German language certificate B2+ (certified copy, max 3 years old)"},
    "FSP_CERT": {"de": "Fachsprachprüfung (FSP) bestanden - nachreichbar", "en": "FSP medical language exam passed - may be submitted later"},
    "PROMOTIONSURKUNDE": {"de": "Promotionsurkunde (beglaubigte Kopie + ggf. Apostille + Übersetzung)", "en": "Doctoral degree certificate (certified copy + apostille + translation if required)"},
}


# Base set of enclosures we always expect. The UI may add more.
_CORE_DOC_ORDER = [
    "ANTRAG_APPROBATION",
    "PASSPORT",
    "CV_SIGNED",
    "DIPLOMA",
    "CURRICULUM",
    "ARBEITSZEUGNIS",
    "LICENSE",
    "MELDEBESCHEINIGUNG",
    "BIRTH_CERT",
    "NAME_CHANGE",
    "EU_FUEHRUNGSZEUGNIS",
    "HEIMAT_FUEHRUNGSZEUGNIS",
    "GOOD_STANDING",
    "AERZTLICHE_BESCHEINIGUNG",
    "B2_CERT",
    "FSP_CERT",
    "PROMOTIONSURKUNDE",
]


def _label(code: str, language: str) -> str:
    entry = _DOC_LABELS.get(code, {})
    return entry.get(language, entry.get("de", code))


def build_checklist(req: ChecklistRequest) -> ChecklistResponse:
    language = req.language
    profile = authority_profile(req.applicant.bundesland)
    uploaded = {u.upper() for u in req.uploaded_docs}

    items: list[dict] = []
    for code in _CORE_DOC_ORDER:
        items.append({
            "doc_class": code,
            "label": _label(code, language),
            "already_uploaded": code in uploaded,
            # FSP is the only document that is always nachreichbar regardless
            # of Bundesland, per the BÄO spec.
            "required_for_mailing": code != "FSP_CERT",
        })

    html_doc = _render_html(items, profile, language, req.applicant)

    warnings: list[str] = []
    if req.applicant.bundesland.upper() not in {"BE", "NW", "BY", "BW"}:
        warnings.append(
            "We don't have detailed data for this Bundesland - verify the list "
            "matches what your Approbationsbehörde actually requires before mailing."
            if language == "en" else
            "Für dieses Bundesland liegen uns keine detaillierten Daten vor - "
            "bitte die Liste mit den Anforderungen Ihrer Approbationsbehörde abgleichen."
        )

    return ChecklistResponse(
        language=language,
        bundesland=req.applicant.bundesland.upper(),
        authority_name=profile.get("authority_name", ""),
        html=html_doc,
        items=items,
        warnings=warnings,
    )


def _render_html(items: list[dict], profile: dict, language: str, applicant: ApplicantData) -> str:
    def esc(s: str) -> str:
        return html.escape(s or "")

    parts: list[str] = []
    parts.append('<div class="checklist-doc">')

    title = "Envelope Checklist" if language == "en" else "Checkliste für den Versandumschlag"
    parts.append(f"<h1>{esc(title)}</h1>")

    subheader = (
        f"For: {esc(applicant.first_names)} {esc(applicant.last_name)} → "
        f"{esc(profile.get('authority_name', ''))}"
        if language == "en"
        else
        f"Für: {esc(applicant.first_names)} {esc(applicant.last_name)} → "
        f"{esc(profile.get('authority_name', ''))}"
    )
    parts.append(f"<p class='checklist-sub'>{subheader}</p>")

    legend = ("Tick each item as you place it in the envelope. Items marked "
              "<em>nachreichbar</em> can be submitted later.") if language == "en" else (
              "Hake jedes Dokument ab, sobald es im Umschlag liegt. Mit "
              "<em>nachreichbar</em> gekennzeichnete Dokumente können später "
              "eingereicht werden.")
    parts.append(f"<p class='checklist-legend'>{legend}</p>")

    parts.append('<ol class="checklist-items">')
    for it in items:
        status_marks: list[str] = []
        if it["already_uploaded"]:
            tag = "uploaded in KI-Check" if language == "en" else "in KI-Check hochgeladen"
            status_marks.append(f'<span class="checklist-tag uploaded">{esc(tag)}</span>')
        if not it["required_for_mailing"]:
            tag = "may be submitted later" if language == "en" else "nachreichbar"
            status_marks.append(f'<span class="checklist-tag nachreichbar">{esc(tag)}</span>')

        tags_html = " ".join(status_marks)
        parts.append(
            f'<li><span class="checklist-box">☐</span> '
            f'<span class="checklist-label">{esc(it["label"])}</span> {tags_html}</li>'
        )
    parts.append("</ol>")

    # Final reminders
    reminder = (
        "<p class='checklist-remind'>Before mailing:</p>"
        "<ul class='checklist-final'>"
        "<li>Sign the Anschreiben and the Antrag by hand (original signatures).</li>"
        "<li>Keep a copy of the entire envelope for your records.</li>"
        "<li>Send as <strong>Einschreiben mit Rückschein</strong> (registered mail with return receipt).</li>"
        "<li>Write the Aktenzeichen (if assigned) on the envelope.</li>"
        "</ul>"
        if language == "en" else
        "<p class='checklist-remind'>Vor dem Versand:</p>"
        "<ul class='checklist-final'>"
        "<li>Das Anschreiben und den Antrag eigenhändig im Original unterschreiben.</li>"
        "<li>Eine Kopie des gesamten Umschlags für Ihre Unterlagen behalten.</li>"
        "<li>Versand per <strong>Einschreiben mit Rückschein</strong> empfohlen.</li>"
        "<li>Aktenzeichen (falls bereits vorhanden) auf den Umschlag schreiben.</li>"
        "</ul>"
    )
    parts.append(reminder)

    parts.append("</div>")
    return "\n".join(parts)
