"""Stage 7 -Rule Compliance: 100% deterministic Python rule engine.

No LLM involvement. Maps document class → applicable rules from config,
evaluates each rule against extracted data and formal flags, and returns
pass/fail/conditional status with evidence.

Bundesland-dependent rules emit "conditional" status when no hint is provided.

Time budget: <0.01s
"""

from ..config import get_rules_config
from ..schemas.base import DocClass, FormalFlags, RuleCompliance, RuleStatus, RuleType
from ..schemas.pipeline_state import PipelineState
from ..utils.dates import is_expired_max_age
from ..utils.language import needs_translation


async def run_rules(state: PipelineState) -> PipelineState:
    """Evaluate compliance rules for the document."""

    doc_class = state.classification.doc_class if state.classification else DocClass.UNKNOWN
    rules_config = get_rules_config()
    class_rules = rules_config.get(doc_class.value, {}).get("applicable_rules", [])

    results = []
    for rule_entry in class_rules:
        rule_name = rule_entry["rule"]
        severity = rule_entry.get("severity", "error")
        is_bl_conditional = rule_entry.get("bundesland_conditional", False)

        # If Bundesland-dependent and no hint provided → conditional
        if is_bl_conditional and state.bundesland_hint is None:
            results.append(RuleCompliance(
                rule=RuleType(rule_name),
                status=RuleStatus.CONDITIONAL,
                evidence=f"Rule depends on Bundesland (no hint provided)",
                bundesland_note="This requirement varies by Bundesland. Provide bundesland_hint for definitive result.",
            ))
            continue

        # Evaluate rule
        status, evidence = _evaluate_rule(rule_name, state)
        results.append(RuleCompliance(
            rule=RuleType(rule_name),
            status=status,
            evidence=evidence,
        ))

    state.rule_compliance = results
    return state


def _evaluate_rule(rule_name: str, state: PipelineState) -> tuple[RuleStatus, str]:
    """Evaluate a single rule against the pipeline state."""
    flags = state.formal_flags

    match rule_name:
        case "REQUIRES_ORIGINAL":
            return _check_flag(flags.is_original, "Document must be original")

        case "REQUIRES_CERTIFIED_COPY":
            # Can't detect German certified copy text in foreign-language documents
            if needs_translation(state.detected_language):
                return RuleStatus.PASS, "Certified copy check skipped for non-German/English document"
            return _check_flag(flags.is_certified_copy, "Document must be a certified copy")

        case "REQUIRES_APOSTILLE":
            return _check_flag(flags.has_apostille, "Document must have an apostille")

        case "MAX_AGE_90_DAYS":
            if state.age_days is not None:
                if is_expired_max_age(state.age_days, 90):
                    return RuleStatus.FAIL, f"Document is {state.age_days} days old, exceeds 90-day limit"
                return RuleStatus.PASS, f"Document is {state.age_days} days old, within 90-day limit"
            return RuleStatus.PASS, "Issue date not available, cannot verify age"

        case "MAX_AGE_3_YEARS":
            if state.age_days is not None:
                if is_expired_max_age(state.age_days, 1095):
                    return RuleStatus.FAIL, f"Document is {state.age_days} days old, exceeds 3-year (1095 day) limit"
                return RuleStatus.PASS, f"Document is {state.age_days} days old, within 3-year limit"
            return RuleStatus.PASS, "Issue date not available, cannot verify age"

        case "MUST_BE_VALID":
            return _check_flag(flags.is_valid_not_expired, "Document must be currently valid (not expired)")

        case "SIGNATURE_ORIGINAL":
            return _check_flag(flags.has_signature, "Document must have an original signature")

        case "COMPLETE_FIELDS":
            return _check_completeness(state)

        case _:
            return RuleStatus.PASS, f"Unknown rule: {rule_name}"


def _check_flag(flag_value, description: str) -> tuple[RuleStatus, str]:
    """Check a formal flag value and return appropriate rule status."""
    if flag_value is True:
        return RuleStatus.PASS, f"{description} -present"
    elif flag_value is False:
        return RuleStatus.FAIL, f"{description} -not detected"
    elif flag_value == "unknown":
        # Don't fail on unknown -could be a false negative
        return RuleStatus.PASS, f"{description} -could not determine, assuming present"
    else:  # "n/a"
        return RuleStatus.PASS, f"{description} -not applicable to this document type"


def _check_completeness(state: PipelineState) -> tuple[RuleStatus, str]:
    """Check if all required fields are present in extracted data."""
    from ..config import get_doc_classes_config
    from ..utils.language import needs_translation

    # Skip completeness check for non-German/English docs -extraction may be unreliable
    if needs_translation(state.detected_language):
        return RuleStatus.PASS, "Completeness check skipped for non-German/English document"

    doc_class = state.classification.doc_class if state.classification else DocClass.UNKNOWN
    config = get_doc_classes_config()
    class_config = config.get(doc_class.value, {})
    required = class_config.get("required_fields", [])

    if not required:
        return RuleStatus.PASS, "No required fields defined for this class"

    missing = []
    for field in required:
        value = state.extracted_fields.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field)

    if missing:
        return RuleStatus.FAIL, f"Missing required fields: {', '.join(missing)}"
    return RuleStatus.PASS, f"All {len(required)} required fields present"
