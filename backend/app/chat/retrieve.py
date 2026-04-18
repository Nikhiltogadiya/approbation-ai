"""Retrieval layer: pulls config entries relevant to a ChatIntent.

No LLM, no vector database -just deterministic dictionary lookups against
doc_classes.yaml, rules.yaml, and hague_members.json. Returns a string
snippet suitable for pasting into the answer generator's system prompt.
"""

import json
from pathlib import Path

import yaml

from ..config import CONFIG_DIR, get_doc_classes_config, get_hague_members, get_rules_config
from ..schemas.base import DocClass
from .intent import ChatIntent


# Human-friendly labels for the 18 classes, used for list_all_documents intent.
DOC_CLASS_LABELS = {
    "ANTRAG_APPROBATION": "Antrag auf Approbation (application form)",
    "NACHWEIS_ZUSTAENDIGKEIT": "Nachweis der Zuständigkeit (proof of jurisdiction)",
    "CV_SIGNED": "Tabellarischer Lebenslauf (signed CV)",
    "DIPLOMA": "Ausbildungsnachweis / Medical Degree",
    "CURRICULUM": "Studienplan / Curriculum",
    "ARBEITSZEUGNIS": "Arbeitszeugnis (employment certificate)",
    "LICENSE": "Berufslizenz (professional license from home country)",
    "PASSPORT": "Reisepass (passport)",
    "MELDEBESCHEINIGUNG": "Meldebescheinigung (residence registration)",
    "BIRTH_CERT": "Geburtsurkunde (birth certificate)",
    "NAME_CHANGE": "Heiratsurkunde / Namensänderung (marriage / name change)",
    "EU_FUEHRUNGSZEUGNIS": "Europäisches Führungszeugnis (German police clearance)",
    "HEIMAT_FUEHRUNGSZEUGNIS": "Führungszeugnis Heimatland (police clearance home country)",
    "GOOD_STANDING": "Certificate of Good Standing",
    "AERZTLICHE_BESCHEINIGUNG": "Ärztliche Bescheinigung (health certificate)",
    "B2_CERT": "Sprachzertifikat B2 (German language cert)",
    "FSP_CERT": "Fachsprachprüfung / FSP (medical language exam)",
    "PROMOTIONSURKUNDE": "Promotionsurkunde (doctoral degree)",
}


def _yaml_snippet(data: dict) -> str:
    """Format a dict as a compact YAML snippet for inclusion in the prompt."""
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, default_flow_style=False)


def get_document_info(doc_class: DocClass) -> dict:
    """Return the doc_classes.yaml entry + applicable rules for a class."""
    doc_classes = get_doc_classes_config()
    rules = get_rules_config()

    class_key = doc_class.value
    info = {
        "doc_class": class_key,
        "requirements": doc_classes.get(class_key, {}),
        "applicable_rules": rules.get(class_key, {}).get("applicable_rules", []),
    }
    return info


def retrieve_for_intent(intent: ChatIntent) -> tuple[str, bool]:
    """Build a context snippet for the answer generator.

    Returns:
        (context_text, contains_bundesland_conditional)
        The boolean tells the generator whether to append the Bundesland disclaimer.
    """
    if intent.intent == "list_all_documents":
        # If the user cares about a specific filter (e.g., "which ones need
        # certified copies?"), prepend the keyword snippet so the LLM can pick
        # the relevant subset from the full list.
        return _context_all_documents(), False

    if intent.intent == "multi_document_comparison" and intent.doc_classes:
        return _context_multi_documents(intent.doc_classes)

    if intent.intent == "document_requirements" and intent.doc_classes:
        # When classifier returns multiple classes under this intent, still handle
        # all of them rather than losing data.
        if len(intent.doc_classes) == 1:
            return _context_document_requirements(intent.doc_classes[0])
        return _context_multi_documents(intent.doc_classes)

    if intent.intent == "specific_rule" and intent.doc_classes:
        if len(intent.doc_classes) == 1:
            return _context_specific_rule(intent.doc_classes[0], intent.topic_keywords)
        return _context_multi_documents(intent.doc_classes)

    if intent.intent == "apostille_country" and intent.country_code:
        return _context_apostille_country(intent.country_code), False

    if intent.intent == "concept_explanation":
        return _context_concept(intent.topic_keywords), False

    if intent.intent == "process_overview":
        return _context_process_overview(), True  # process overview touches BL-variant rules

    if intent.intent == "roadmap_intake":
        return _context_roadmap_intake(intent.language), False

    # out_of_scope or missing context
    return "", False


def _context_roadmap_intake(language: str) -> str:
    """Canned pointer so the answer LLM directs the user to the form."""
    if language == "de":
        return (
            "Der Nutzer wünscht eine personalisierte Roadmap. Weisen Sie darauf hin, dass "
            "unter /roadmap.html (Link: 'Plan your journey' auf der Startseite) ein kurzes "
            "Formular (Herkunftsland, Bundesland, Deutschniveau, EU-Status, geplantes "
            "Einreichedatum) zu einer maßgeschneiderten Schritt-für-Schritt-Planung führt. "
            "Verweisen Sie klar auf diesen Link und listen Sie nicht selbst alle Schritte auf."
        )
    return (
        "The user wants a personalized roadmap. Point them to the form at "
        "/roadmap.html (accessible via the 'Plan your journey' card on the homepage). "
        "Mention that they will be asked for their country of training, Bundesland, "
        "German level, EU status, and target submission date. Do NOT list the steps "
        "yourself -direct them to the form so the result is tailored to their situation."
    )


def _context_multi_documents(doc_classes: list[DocClass]) -> tuple[str, bool]:
    """Concatenate config entries for multiple document classes with separators."""
    # Deduplicate while preserving order.
    seen: set[DocClass] = set()
    ordered: list[DocClass] = []
    for dc in doc_classes:
        if dc not in seen:
            seen.add(dc)
            ordered.append(dc)

    blocks: list[str] = []
    any_conditional = False
    for dc in ordered:
        info = get_document_info(dc)
        snippet = _yaml_snippet(info)
        if _snippet_has_conditional(snippet):
            any_conditional = True
        label = DOC_CLASS_LABELS.get(dc.value, dc.value)
        blocks.append(f"### {dc.value} ({label})\n{snippet}")

    combined = "\n---\n".join(blocks)
    return combined, any_conditional


def _context_all_documents() -> str:
    """Return a numbered list of all 18 document classes with brief labels."""
    lines = ["The 18 document types required for the German Approbation process:\n"]
    doc_classes = get_doc_classes_config()
    for class_key, info in doc_classes.items():
        label = DOC_CLASS_LABELS.get(class_key, class_key)
        nachreichbar = info.get("nachreichbar", False)
        nachr_note = " [can be submitted later]" if nachreichbar is True else ""
        lines.append(f"- {label}{nachr_note}")
    return "\n".join(lines)


def _context_document_requirements(doc_class: DocClass) -> tuple[str, bool]:
    """Return the full config entry for one document class."""
    info = get_document_info(doc_class)
    snippet = _yaml_snippet(info)
    contains_conditional = _snippet_has_conditional(snippet)
    return snippet, contains_conditional


def _context_specific_rule(doc_class: DocClass, keywords: list[str]) -> tuple[str, bool]:
    """Same as document_requirements -the LLM picks out the relevant rule itself.

    We return the full entry because single rules often depend on context
    (e.g., max_age_days only makes sense alongside nachreichbar).
    """
    return _context_document_requirements(doc_class)


def _context_apostille_country(country_code: str) -> str:
    """Check whether a country is a Hague Convention member."""
    members = get_hague_members()
    code = country_code.upper().strip()
    path = CONFIG_DIR / "hague_members.json"
    with open(path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    is_member = code in members
    return (
        f"Country code queried: {code}\n"
        f"Is Hague Apostille Convention member: {is_member}\n"
        f"Context: {meta['description']}\n"
        f"Data as of: {meta['last_updated']}\n\n"
        f"If is_member is true, documents from this country can be authenticated "
        f"with an apostille. If false, the documents typically need consular "
        f"legalization instead -tell the user to confirm with the responsible "
        f"German authority."
    )


# Canned explanations for recurring concepts. These are ground truth definitions
# the LLM should use verbatim rather than paraphrase from its training data.
CONCEPT_DEFINITIONS = {
    "certified_copy": (
        "A certified copy (beglaubigte Kopie) is a photocopy of an original document "
        "that has been officially verified by a notary (Notar), the issuing authority, "
        "or a public agency (Bürgeramt, Rathaus). The certification includes a stamp, "
        "signature, and date confirming the copy matches the original."
    ),
    "apostille": (
        "An apostille is a certificate defined by the 1961 Hague Convention that "
        "authenticates the origin of a public document for use in another member "
        "country. For documents issued outside of Germany, an apostille (or consular "
        "legalization if the country is not a Hague member) is often required before "
        "they are accepted by German authorities."
    ),
    "original_signature": (
        "An original signature (Originalunterschrift / eigenhändige Unterschrift) is "
        "a handwritten signature on the physical document itself, not a photocopy or "
        "scan. Documents like the Approbation application and the CV must be signed "
        "in original by the applicant."
    ),
    "belegart_o": (
        "Belegart O ('behördlich') is the type of Führungszeugnis that is sent "
        "directly by the Bundesamt für Justiz to the requesting authority (the "
        "Approbationsbehörde), not to the applicant. Belegart N ('privat') is sent "
        "to the private individual and is not accepted for the Approbation process."
    ),
    "nachreichbar": (
        "A document is 'nachreichbar' if it can be submitted after the main "
        "application -typically the B2 and FSP language certificates. Which "
        "documents are nachreichbar can depend on the Bundesland."
    ),
    "max_age_days": (
        "Some documents (like the Führungszeugnis, Good Standing certificate, and "
        "Ärztliche Bescheinigung) must be recent -usually no older than 90 days "
        "at the time of submission. The B2 certificate has a longer validity of "
        "three years."
    ),
    "approbationsbehoerde": (
        "The Approbationsbehörde is the state-level authority responsible for "
        "issuing medical licenses. Each German Bundesland has its own "
        "Approbationsbehörde (for example, Bezirksregierung in NRW, LAGeSo in "
        "Berlin)."
    ),
}


def _context_concept(keywords: list[str]) -> str:
    """Return a concept definition if one of the keywords matches a known term."""
    if not keywords:
        return ""

    # Normalize keywords: lowercase, no umlauts, no spaces.
    normalized = [k.lower().replace(" ", "_").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue") for k in keywords]

    matched_defs = []
    for key, definition in CONCEPT_DEFINITIONS.items():
        if any(key in nk or nk in key for nk in normalized):
            matched_defs.append(f"{key}: {definition}")

    if matched_defs:
        return "Relevant definitions from the KI-Check knowledge base:\n\n" + "\n\n".join(matched_defs)

    # No match -return all definitions as fallback; LLM picks the most relevant.
    return "Possibly relevant definitions:\n\n" + "\n\n".join(
        f"{k}: {v}" for k, v in CONCEPT_DEFINITIONS.items()
    )


def _context_process_overview() -> str:
    """Return a high-level summary of the Approbation process."""
    return (
        "High-level overview of the German Approbation process for foreign-trained doctors:\n\n"
        "1. Apply to the Approbationsbehörde in the Bundesland where you plan to work.\n"
        "2. Submit 18 document types (see list_all_documents for full list).\n"
        "3. Documents from outside Germany usually need a certified copy and, depending "
        "   on the country and Bundesland, an apostille or consular legalization.\n"
        "4. Some documents have a max age (Führungszeugnis / Good Standing / Ärztliche "
        "   Bescheinigung: 90 days; B2 certificate: 3 years).\n"
        "5. The B2 language certificate and the FSP (Fachsprachprüfung) can generally "
        "   be submitted later (nachreichbar).\n"
        "6. The authority reviews the documents and -if your qualification is equivalent "
        "   to the German Medical Degree -issues the Approbation.\n\n"
        "Important: specific steps, fees, and processing times vary by Bundesland. "
        "Only the Approbationsbehörde responsible for your case can give you a binding "
        "answer on those details."
    )


def _snippet_has_conditional(snippet: str) -> bool:
    """Detect bundesland_conditional flags in a YAML snippet."""
    lower = snippet.lower()
    return (
        "bundesland_conditional: true" in lower
        or "bundesland_conditional: 'true'" in lower
        or ": conditional" in lower
        or "nachreichbar: conditional" in lower
    )
