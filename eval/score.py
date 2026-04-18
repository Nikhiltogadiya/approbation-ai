"""Evaluation harness: compute per-document and aggregate scores.

Scoring formula (from hackathon spec):
  A) Classification: 3 pts exact match, 1 pt sibling class
  B) Formal flags: 1 pt per correct flag, capped at 3
  C) Issue detection: F1 score x 3
  D) Tip actionability: 1 pt (judge-scored, not automatable)

Disqualifiers: non-enum doc_class, non-JSON output, runtime > 30s
"""

import json
import sys
from pathlib import Path


# Known sibling class pairs (partial credit for close classification)
SIBLING_PAIRS = {
    ("EU_FUEHRUNGSZEUGNIS", "HEIMAT_FUEHRUNGSZEUGNIS"),
    ("HEIMAT_FUEHRUNGSZEUGNIS", "EU_FUEHRUNGSZEUGNIS"),
    ("B2_CERT", "FSP_CERT"),
    ("FSP_CERT", "B2_CERT"),
    ("DIPLOMA", "PROMOTIONSURKUNDE"),
    ("PROMOTIONSURKUNDE", "DIPLOMA"),
}

# Valid DocClass enum values
VALID_CLASSES = {
    "ANTRAG_APPROBATION", "NACHWEIS_ZUSTAENDIGKEIT", "CV_SIGNED", "DIPLOMA",
    "CURRICULUM", "ARBEITSZEUGNIS", "LICENSE", "PASSPORT", "MELDEBESCHEINIGUNG",
    "BIRTH_CERT", "NAME_CHANGE", "EU_FUEHRUNGSZEUGNIS", "HEIMAT_FUEHRUNGSZEUGNIS",
    "GOOD_STANDING", "AERZTLICHE_BESCHEINIGUNG", "B2_CERT", "FSP_CERT",
    "PROMOTIONSURKUNDE", "UNKNOWN",
}

# Scored flag fields
SCORED_FLAGS = [
    "has_signature", "has_date", "has_apostille",
    "is_certified_copy", "is_original", "has_official_stamp",
]


def check_disqualifiers(predicted: dict) -> list[str]:
    """Check for disqualifying conditions."""
    issues = []
    doc_class = predicted.get("doc_class", "")
    if doc_class not in VALID_CLASSES:
        issues.append(f"Invalid doc_class: '{doc_class}' not in enum")
    return issues


def score_classification(predicted: dict, ground_truth: dict) -> float:
    """Score classification: 3 pts exact, 1 pt sibling, 0 otherwise."""
    pred_class = predicted.get("doc_class", "")
    true_class = ground_truth.get("doc_class", "")

    # Handle AMBIGUOUS ground truth (wild_01)
    expected_alternatives = ground_truth.get("expected_alternatives", [])
    if expected_alternatives:
        if pred_class in expected_alternatives:
            # Check confidence threshold
            max_conf = ground_truth.get("expected_confidence_max", 1.0)
            pred_conf = predicted.get("confidence", 1.0)
            if pred_conf <= max_conf:
                return 3.0
            return 2.0  # Right class but too confident
        if pred_class == "UNKNOWN":
            return 1.0  # Acceptable fallback
        return 0.0

    if pred_class == true_class:
        return 3.0
    if (pred_class, true_class) in SIBLING_PAIRS:
        return 1.0
    return 0.0


def score_formal_flags(predicted: dict, ground_truth: dict) -> float:
    """Score formal flags: 1 pt per correct flag, capped at 3."""
    pred_flags = predicted.get("formal_flags", {})
    true_flags = ground_truth.get("expected_formal_flags", {})

    correct = 0
    for field in SCORED_FLAGS:
        pred_val = pred_flags.get(field)
        true_val = true_flags.get(field)
        if true_val is not None and pred_val == true_val:
            correct += 1

    # Also check age_days with ±7 day tolerance
    pred_age = predicted.get("age_days")
    true_age = true_flags.get("age_days")
    if pred_age is not None and true_age is not None:
        if abs(pred_age - true_age) <= 7:
            correct += 1

    return min(correct, 3)


def score_issues(predicted: dict, ground_truth: dict) -> float:
    """Score issue detection: F1 x 3."""
    pred_issues = predicted.get("issues", [])
    true_issues = ground_truth.get("expected_issues", [])

    pred_codes = {i["code"] if isinstance(i, dict) else i for i in pred_issues}
    true_codes = set(true_issues)

    if not true_codes and not pred_codes:
        return 3.0  # Both empty = perfect

    tp = len(pred_codes & true_codes)
    fp = len(pred_codes - true_codes)
    fn = len(true_codes - pred_codes)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    return f1 * 3.0


def score_document(predicted: dict, ground_truth: dict) -> dict:
    """Score a single predicted document against ground truth."""
    disqualifiers = check_disqualifiers(predicted)
    if disqualifiers:
        return {
            "total": 0.0,
            "classification": 0.0,
            "formal_flags": 0.0,
            "issues": 0.0,
            "disqualified": True,
            "disqualifiers": disqualifiers,
        }

    cls_score = score_classification(predicted, ground_truth)
    flag_score = score_formal_flags(predicted, ground_truth)
    issue_score = score_issues(predicted, ground_truth)

    return {
        "total": cls_score + flag_score + issue_score,
        "classification": cls_score,
        "formal_flags": flag_score,
        "issues": issue_score,
        "disqualified": False,
    }


def evaluate_all(predictions_dir: str, ground_truth_dir: str) -> dict:
    """Evaluate all predictions against ground truth files."""
    gt_dir = Path(ground_truth_dir)
    pred_dir = Path(predictions_dir)

    results = {}
    total_score = 0.0
    total_possible = 0.0

    for gt_path in sorted(gt_dir.glob("*.ground_truth.json")):
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        base_name = gt_path.stem.replace(".ground_truth", "")

        # Look for matching prediction
        pred_path = pred_dir / f"{base_name}.result.json"
        if not pred_path.exists():
            pred_path = pred_dir / f"{base_name}.json"
        if not pred_path.exists():
            results[base_name] = {"error": "No prediction file found", "total": 0.0}
            total_possible += 10.0
            continue

        pred = json.loads(pred_path.read_text(encoding="utf-8"))
        score = score_document(pred, gt)
        results[base_name] = score
        total_score += score["total"]
        total_possible += 10.0

    return {
        "per_document": results,
        "total_score": round(total_score, 2),
        "total_possible": total_possible,
        "percentage": round(total_score / total_possible * 100, 1) if total_possible > 0 else 0,
    }


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python score.py <predictions_dir> <ground_truth_dir>")
        sys.exit(1)

    results = evaluate_all(sys.argv[1], sys.argv[2])

    print(f"\n{'='*60}")
    print(f"KI-Check Evaluation Results")
    print(f"{'='*60}\n")

    for name, score in results["per_document"].items():
        if "error" in score:
            print(f"  {name}: {score['error']}")
        elif score.get("disqualified"):
            print(f"  {name}: DISQUALIFIED - {score['disqualifiers']}")
        else:
            print(f"  {name}: {score['total']:.1f}/10 (cls={score['classification']:.0f} flags={score['formal_flags']:.0f} issues={score['issues']:.1f})")

    print(f"\n{'-'*60}")
    print(f"  Total: {results['total_score']}/{results['total_possible']} ({results['percentage']}%)")
    print(f"{'='*60}")
