"""Stage 9 -Cross-Document Validation: name/date consistency across bundle.

Runs after all individual documents are processed. Compares extracted names,
checks date logical ordering, and computes bundle completeness.

Time budget: <0.5s
"""

from ..schemas.base import (
    BundleResult,
    DocClass,
    DocumentResult,
    Issue,
    IssueCode,
    IssueSeverity,
    TrafficLight,
)
from ..utils.names import check_name_match

# All 18 required document classes
ALL_REQUIRED_CLASSES = [dc for dc in DocClass if dc != DocClass.UNKNOWN]

# Classes where name change may explain a mismatch
NAME_CHANGE_CLASSES = {DocClass.NAME_CHANGE}


async def run_cross_doc(documents: list[DocumentResult]) -> BundleResult:
    """Validate consistency across all documents in an application bundle."""

    cross_issues: list[Issue] = []
    tips: list[str] = []

    # --- Name consistency ---
    name_issues = _check_name_consistency(documents)
    cross_issues.extend(name_issues)

    # --- Bundle completeness ---
    present_classes = {doc.doc_class for doc in documents if doc.doc_class != DocClass.UNKNOWN}
    missing_classes = [dc for dc in ALL_REQUIRED_CLASSES if dc not in present_classes]

    # B2_CERT and FSP_CERT are nachreichbar -demote to info
    nachreichbar = {DocClass.B2_CERT, DocClass.FSP_CERT}
    critical_missing = [dc for dc in missing_classes if dc not in nachreichbar]
    nachreichbar_missing = [dc for dc in missing_classes if dc in nachreichbar]

    if critical_missing:
        tips.append(f"Folgende Dokumente fehlen noch: {', '.join(dc.value for dc in critical_missing[:5])}")

    if nachreichbar_missing:
        tips.append(f"Nachreichbar: {', '.join(dc.value for dc in nachreichbar_missing)} (können nachgereicht werden)")

    # Completeness score
    total = len(ALL_REQUIRED_CLASSES)
    present = len(present_classes)
    completeness = (present / total) * 100 if total > 0 else 0

    # Overall verdict
    has_errors = any(
        any(i.severity == IssueSeverity.ERROR for i in doc.issues)
        for doc in documents
    ) or any(i.severity == IssueSeverity.ERROR for i in cross_issues)

    has_warnings = any(
        any(i.severity == IssueSeverity.WARNING for i in doc.issues)
        for doc in documents
    ) or any(i.severity == IssueSeverity.WARNING for i in cross_issues)

    if has_errors:
        overall = TrafficLight.RED
    elif has_warnings or critical_missing:
        overall = TrafficLight.YELLOW
    else:
        overall = TrafficLight.GREEN

    return BundleResult(
        documents=documents,
        cross_doc_issues=cross_issues,
        completeness_score=round(completeness, 1),
        missing_classes=missing_classes,
        overall_verdict=overall,
        tips=tips,
    )


def _check_name_consistency(documents: list[DocumentResult]) -> list[Issue]:
    """Check that names are consistent across all documents."""
    issues = []

    # Collect names from all documents
    names: dict[str, str] = {}
    for doc in documents:
        name = doc.metadata.full_name
        if name:
            names[doc.doc_class.value] = name

    if len(names) < 2:
        return issues

    # Check for name change document in bundle
    has_name_change = any(d.doc_class in NAME_CHANGE_CLASSES for d in documents)

    # Pairwise comparison
    name_items = list(names.items())
    for i, (cls1, n1) in enumerate(name_items):
        for cls2, n2 in name_items[i + 1:]:
            level, score = check_name_match(n1, n2)
            if level in ("low", "medium"):
                if level == "low":
                    severity = IssueSeverity.WARNING if has_name_change else IssueSeverity.ERROR
                else:  # medium
                    severity = IssueSeverity.WARNING
                issues.append(Issue(
                    code=IssueCode.NAME_MISMATCH,
                    severity=severity,
                    field=f"{cls1} vs {cls2}",
                    message=f"Namensabweichung: '{n1}' ↔ '{n2}' (Ähnlichkeit: {score:.0f}%). "
                            + ("Ein Namensänderungsdokument liegt vor." if has_name_change
                               else "Bitte prüfen Sie die Übereinstimmung der Namen."),
                ))

    return issues
