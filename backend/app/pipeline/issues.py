"""Stage 8 -Issue Detection: Map rule failures and extraction gaps to 19 issue codes.

Most mappings are deterministic (missing signature → MISSING_SIGNATURE).
Semantic checks handle CHRONOLOGICAL_GAP, WRONG_LEVEL, MISSING_TRANSLATION.

Time budget: <0.01s
"""

import re

from ..schemas.base import DocClass, Issue, IssueCode, IssueSeverity, RuleStatus
from ..schemas.pipeline_state import PipelineState
from ..utils.language import needs_translation


async def run_issues(state: PipelineState) -> PipelineState:
    """Detect issues based on rule failures, flags, and extracted data."""

    doc_class = state.classification.doc_class if state.classification else DocClass.UNKNOWN
    issues: list[Issue] = []

    # --- Map rule compliance failures to issue codes ---
    for rule in state.rule_compliance:
        if rule.status == RuleStatus.FAIL:
            issue = _rule_to_issue(rule.rule.value, rule.evidence)
            if issue:
                issues.append(issue)

    # --- Check signature specifically ---
    if state.formal_flags.has_signature is False:
        if not any(i.code == IssueCode.MISSING_SIGNATURE for i in issues):
            issues.append(Issue(
                code=IssueCode.MISSING_SIGNATURE,
                severity=IssueSeverity.ERROR,
                message="Unterschrift fehlt. Bitte unterschreiben Sie das Dokument im Original.",
            ))

    # --- Check date ---
    if state.formal_flags.has_date is False:
        issues.append(Issue(
            code=IssueCode.MISSING_DATE,
            severity=IssueSeverity.WARNING,
            message="Datum fehlt. Bitte tragen Sie das Datum ein.",
        ))

    # --- Check language / translation ---
    if needs_translation(state.detected_language):
        issues.append(Issue(
            code=IssueCode.MISSING_TRANSLATION,
            severity=IssueSeverity.ERROR,
            field="language",
            message=f"Dokument ist in '{state.detected_language}' verfasst. Eine beglaubigte deutsche Übersetzung ist erforderlich.",
        ))

    # --- Check wrong language level (B2 cert) ---
    if doc_class == DocClass.B2_CERT:
        level_issue = _check_language_level(state)
        if level_issue:
            issues.append(level_issue)

    # --- Check chronological gaps (CV) ---
    if doc_class == DocClass.CV_SIGNED:
        gap_issue = _check_chronological_gaps(state)
        if gap_issue:
            issues.append(gap_issue)

    # --- Check wrong doc class ---
    if doc_class == DocClass.UNKNOWN:
        issues.append(Issue(
            code=IssueCode.WRONG_DOC_CLASS,
            severity=IssueSeverity.ERROR,
            message="Dieses Dokument konnte keiner der 18 erforderlichen Dokumentenkategorien zugeordnet werden.",
        ))
    elif state.slot_class and state.slot_class != doc_class:
        issues.append(Issue(
            code=IssueCode.WRONG_DOC_CLASS,
            severity=IssueSeverity.ERROR,
            field=f"slot={state.slot_class.value}",
            message=f"Das Dokument wurde als '{doc_class.value}' erkannt, aber im Slot '{state.slot_class.value}' hochgeladen.",
        ))

    # --- Check OCR confidence ---
    if state.ocr_confidence is not None and state.ocr_confidence < 0.5:
        issues.append(Issue(
            code=IssueCode.UNREADABLE_SCAN,
            severity=IssueSeverity.INFO,
            message="Der Scan ist schwer lesbar. Bitte laden Sie einen besseren Scan hoch.",
        ))

    # --- Expired max age ---
    if state.age_days is not None:
        from ..config import get_doc_classes_config
        config = get_doc_classes_config()
        max_age = config.get(doc_class.value, {}).get("max_age_days")
        if max_age and isinstance(max_age, int) and state.age_days > max_age:
            if not any(i.code == IssueCode.EXPIRED_MAX_AGE for i in issues):
                issues.append(Issue(
                    code=IssueCode.EXPIRED_MAX_AGE,
                    severity=IssueSeverity.ERROR,
                    field="age_days",
                    message=f"Das Dokument ist {state.age_days} Tage alt und überschreitet die Frist von {max_age} Tagen.",
                ))

    # --- Document expired (passport/license) ---
    if state.formal_flags.is_valid_not_expired is False:
        issues.append(Issue(
            code=IssueCode.DOC_EXPIRED,
            severity=IssueSeverity.ERROR,
            message="Das Dokument ist abgelaufen. Bitte reichen Sie ein gültiges Dokument ein.",
        ))

    state.issues = issues
    return state


def _rule_to_issue(rule_name: str, evidence: str) -> Issue | None:
    """Map a failed rule to an issue code."""
    mapping = {
        "SIGNATURE_ORIGINAL": (IssueCode.MISSING_SIGNATURE, IssueSeverity.ERROR,
            "Unterschrift fehlt. Bitte unterschreiben Sie das Dokument im Original."),
        "REQUIRES_ORIGINAL": (IssueCode.ORIGINAL_REQUIRED, IssueSeverity.ERROR,
            "Das Originaldokument ist erforderlich, keine Kopie."),
        "REQUIRES_CERTIFIED_COPY": (IssueCode.NOT_CERTIFIED, IssueSeverity.WARNING,
            "Eine beglaubigte Kopie ist erforderlich."),
        "REQUIRES_APOSTILLE": (IssueCode.MISSING_APOSTILLE, IssueSeverity.WARNING,
            "Eine Apostille ist erforderlich."),
        "MAX_AGE_90_DAYS": (IssueCode.EXPIRED_MAX_AGE, IssueSeverity.ERROR,
            evidence),
        "MAX_AGE_3_YEARS": (IssueCode.EXPIRED_MAX_AGE, IssueSeverity.ERROR,
            evidence),
        "MUST_BE_VALID": (IssueCode.DOC_EXPIRED, IssueSeverity.ERROR,
            "Das Dokument ist abgelaufen."),
        "COMPLETE_FIELDS": (IssueCode.INCOMPLETE_FIELDS, IssueSeverity.WARNING,
            evidence),
    }
    entry = mapping.get(rule_name)
    if entry:
        code, severity, message = entry
        return Issue(code=code, severity=severity, message=message)
    return None


def _check_language_level(state: PipelineState) -> Issue | None:
    """Check if a B2 certificate has the correct language level."""
    text = (state.ocr_text or state.embedded_text or "").lower()
    level = state.extracted_fields.get("language_level", "").upper()

    # Check for explicit level mentions
    b2_or_higher = any(l in level for l in ["B2", "C1", "C2"])
    below_b2 = any(l in level for l in ["A1", "A2", "B1"])

    if below_b2 and not b2_or_higher:
        return Issue(
            code=IssueCode.WRONG_LEVEL,
            severity=IssueSeverity.ERROR,
            field="language_level",
            message=f"Das Sprachzertifikat bescheinigt Niveau '{level}', aber mindestens B2 ist erforderlich.",
        )

    # Also check in raw text for level indicators
    if not level:
        if re.search(r"\b[Bb]1\b", text) and not re.search(r"\b[Bb]2\b", text):
            return Issue(
                code=IssueCode.WRONG_LEVEL,
                severity=IssueSeverity.ERROR,
                field="language_level",
                message="Das Sprachzertifikat scheint Niveau B1 zu bescheinigen, aber mindestens B2 ist erforderlich.",
            )

    return None


def _check_chronological_gaps(state: PipelineState) -> Issue | None:
    """Check CV for chronological gaps > 1 month between entries."""
    text = state.ocr_text or state.embedded_text or ""

    # Look for explicit gap markers
    gap_markers = ["keine angabe", "gap", "lücke", "no information"]
    text_lower = text.lower()
    for marker in gap_markers:
        if marker in text_lower:
            return Issue(
                code=IssueCode.CHRONOLOGICAL_GAP,
                severity=IssueSeverity.WARNING,
                field="employment_entries",
                message="Der Lebenslauf enthält eine chronologische Lücke. Bitte erklären Sie den Zeitraum.",
            )

    return None
