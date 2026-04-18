"""JSON schema validator for pipeline output.

Validates that output conforms to the hackathon spec's DocumentResult schema.
Catches disqualifiers before submission.
"""

import json
import sys
from pathlib import Path

VALID_CLASSES = {
    "ANTRAG_APPROBATION", "NACHWEIS_ZUSTAENDIGKEIT", "CV_SIGNED", "DIPLOMA",
    "CURRICULUM", "ARBEITSZEUGNIS", "LICENSE", "PASSPORT", "MELDEBESCHEINIGUNG",
    "BIRTH_CERT", "NAME_CHANGE", "EU_FUEHRUNGSZEUGNIS", "HEIMAT_FUEHRUNGSZEUGNIS",
    "GOOD_STANDING", "AERZTLICHE_BESCHEINIGUNG", "B2_CERT", "FSP_CERT",
    "PROMOTIONSURKUNDE", "UNKNOWN",
}

VALID_SEVERITIES = {"error", "warning", "info"}
VALID_RULE_STATUSES = {"pass", "fail", "conditional"}
VALID_FLAG_VALUES = {True, False, "n/a", "unknown"}


def validate_output(data: dict) -> list[str]:
    """Validate a DocumentResult dict against the spec. Returns list of errors."""
    errors = []

    # Required fields
    if "doc_class" not in data:
        errors.append("Missing required field: doc_class")
    elif data["doc_class"] not in VALID_CLASSES:
        errors.append(f"DISQUALIFIER: doc_class '{data['doc_class']}' not in enum")

    if "confidence" not in data:
        errors.append("Missing required field: confidence")
    elif not (0 <= data["confidence"] <= 1):
        errors.append(f"confidence {data['confidence']} out of range [0, 1]")

    # Formal flags
    flags = data.get("formal_flags", {})
    for field in ["has_signature", "has_date", "has_apostille", "is_certified_copy",
                   "is_original", "has_official_stamp", "is_valid_not_expired"]:
        val = flags.get(field)
        if val is not None and val not in VALID_FLAG_VALUES:
            errors.append(f"formal_flags.{field} has invalid value: {val}")

    # Issues
    for i, issue in enumerate(data.get("issues", [])):
        if "code" not in issue:
            errors.append(f"issues[{i}] missing code")
        if "severity" not in issue:
            errors.append(f"issues[{i}] missing severity")
        elif issue["severity"] not in VALID_SEVERITIES:
            errors.append(f"issues[{i}] invalid severity: {issue['severity']}")
        if "message" not in issue:
            errors.append(f"issues[{i}] missing message")

    # Rule compliance
    for i, rule in enumerate(data.get("rule_compliance", [])):
        if "status" not in rule:
            errors.append(f"rule_compliance[{i}] missing status")
        elif rule["status"] not in VALID_RULE_STATUSES:
            errors.append(f"rule_compliance[{i}] invalid status: {rule['status']}")

    # Runtime check
    runtime = data.get("processing_time_seconds", 0)
    if runtime and runtime > 30:
        errors.append(f"DISQUALIFIER: runtime {runtime:.1f}s exceeds 30s SLA")

    return errors


def validate_file(file_path: str) -> list[str]:
    """Validate a JSON output file."""
    path = Path(file_path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [f"DISQUALIFIER: Invalid JSON -{e}"]
    except FileNotFoundError:
        return [f"File not found: {file_path}"]

    return validate_output(data)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python validate_output.py <output.json> [output2.json ...]")
        sys.exit(1)

    all_valid = True
    for path in sys.argv[1:]:
        errors = validate_file(path)
        if errors:
            print(f"\n{path}: INVALID")
            for e in errors:
                print(f"  - {e}")
            all_valid = False
        else:
            print(f"{path}: VALID")

    sys.exit(0 if all_valid else 1)
