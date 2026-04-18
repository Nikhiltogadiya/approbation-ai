"""Roadmap generator -deterministic composition of steps for (country, Bundesland).

No LLM calls in this module. The only non-determinism is if the caller chooses
to enrich descriptions via the summarize module afterwards.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from .data import bundesland_profile, country_profile, merge_step
from .schemas import RoadmapRequest, RoadmapResponse, RoadmapStep


# Safety buffer in days added to the optimal-order-date calculation for
# time-limited documents. Ensures the document arrives before its validity
# starts cutting into the submission window.
_SAFETY_BUFFER_DAYS = 10


# German level ordering -used to decide whether the B2 cert step can be
# marked "done" automatically if the user already claims B2+.
_LEVEL_ORDER = ["none", "A1", "A2", "B1", "B2", "C1", "C2"]


def _meets_b2(current: str) -> bool:
    try:
        return _LEVEL_ORDER.index(current) >= _LEVEL_ORDER.index("B2")
    except ValueError:
        return False


def generate_roadmap(req: RoadmapRequest) -> RoadmapResponse:
    """Build a roadmap response for the given request.

    Pure-Python composition. If the user's Bundesland has no dedicated file,
    falls back to a cross-Bundesland default using Berlin's step list.
    """
    country = country_profile(req.country_of_training, req.is_eu_citizen)
    bl = bundesland_profile(req.bundesland) if req.bundesland else None

    fallback_used = False
    fallback_reason: str | None = None
    if bl is None:
        # Use Berlin's step list as a structural default so we can still
        # produce a useful roadmap. Flag the fallback in the response.
        fallback_used = True
        fallback_reason = (
            "We have detailed step lists for Berlin (BE), NRW (NW), and Bayern (BY). "
            "For other Bundesländer we fall back to a generic template -the Approbationsbehörde "
            "responsible for your case may require additional or different documents."
        )
        bl = bundesland_profile("BE")

    eu_status = "eu" if (req.is_eu_citizen or country.get("eu_status") == "eu") else "non_eu"
    legalization_path = country.get("legalization_path", "apostille")

    # Build the step list.
    raw_steps = bl.get("steps") or []
    already_have = {d.upper() for d in (req.already_have or [])}
    b2_done = _meets_b2(req.current_german_level)

    skip_step_ids: set[str] = set()
    if country.get("_source") == "generic_eu":
        skip_step_ids.update(country.get("skip_steps", []))

    steps_output: list[RoadmapStep] = []
    today = date.today()
    target: date | None = _parse_iso_date(req.target_submission_date)

    for entry in raw_steps:
        step_id = entry.get("id") if isinstance(entry, dict) else entry
        only_if = entry.get("only_if") if isinstance(entry, dict) else None
        skip_if_have = bool(entry.get("skip_if_have")) if isinstance(entry, dict) else False

        if step_id in skip_step_ids:
            continue

        # Applicability gates based on EU status.
        if only_if == "non_eu" and eu_status != "non_eu":
            continue
        if only_if == "eu" and eu_status != "eu":
            continue
        if only_if == "non_eu_and_hague" and not (
            eu_status == "non_eu" and country.get("is_hague_member")
        ):
            continue

        try:
            merged = merge_step(step_id, country)
        except KeyError:
            # Unknown id in the Bundesland file -skip rather than crash.
            continue

        # Pick title + description for the user's language, fall back to the
        # other language if missing.
        title = merged["title"].get(req.language) or merged["title"].get("en") or step_id
        description = (
            merged["description_hint"].get(req.language)
            or merged["description_hint"].get("en")
            or ""
        )

        doc_class = merged.get("doc_class")
        status = "todo"
        if doc_class and doc_class in already_have:
            status = "done"
        elif step_id == "b2_cert" and b2_done:
            status = "done"
        elif skip_if_have and doc_class and doc_class in already_have:
            status = "done"

        step = RoadmapStep(
            id=step_id,
            doc_class=doc_class,
            title=title,
            description=description,
            estimated_days_min=int(merged["estimated_days"][0]),
            estimated_days_max=int(merged["estimated_days"][1]),
            estimated_cost_eur_min=int(merged["estimated_cost_eur"][0]),
            estimated_cost_eur_max=int(merged["estimated_cost_eur"][1]),
            is_time_limited=bool(merged["is_time_limited"]),
            max_age_days=merged.get("max_age_days"),
            authority=merged.get("authority"),
            authority_url=merged.get("authority_url"),
            requires=list(merged.get("requires", [])),
            status=status,
        )

        # Smart sequencing: compute optimal order date for time-limited steps.
        if step.is_time_limited and step.max_age_days and target and status == "todo":
            step.optimal_order_date, step.urgency_note = _compute_order_date(
                target=target,
                today=today,
                max_age_days=step.max_age_days,
                processing_max_days=step.estimated_days_max,
                language=req.language,
            )

        steps_output.append(step)

    # Totals.
    total_cost_min = sum(s.estimated_cost_eur_min for s in steps_output if s.status == "todo")
    total_cost_max = sum(s.estimated_cost_eur_max for s in steps_output if s.status == "todo")
    total_days_min = sum(s.estimated_days_min for s in steps_output if s.status == "todo")
    total_days_max = sum(s.estimated_days_max for s in steps_output if s.status == "todo")

    proc_months = bl.get("estimated_processing_months") or [3, 6]
    notes_list = list((bl.get("notes") or {}).get(req.language) or [])

    country_note = (country.get("note") or {}).get(req.language)
    if country_note:
        notes_list.append(country_note)
    if fallback_used and fallback_reason:
        notes_list.append(fallback_reason)

    return RoadmapResponse(
        bundesland=req.bundesland,
        bundesland_name=bl.get("name", req.bundesland or ""),
        authority=bl.get("authority", ""),
        authority_url=bl.get("authority_url"),
        country_code=req.country_of_training.upper(),
        country_name=(country.get("country_name") or {}).get(req.language) or req.country_of_training,
        eu_status=eu_status,
        legalization_path=legalization_path,
        steps=steps_output,
        total_cost_eur_min=total_cost_min,
        total_cost_eur_max=total_cost_max,
        total_days_min=total_days_min,
        total_days_max=total_days_max,
        estimated_processing_months_min=int(proc_months[0]),
        estimated_processing_months_max=int(proc_months[1]),
        target_submission_date=req.target_submission_date,
        generated_at=datetime.utcnow().isoformat(timespec="seconds") + "Z",
        language=req.language,
        notes=notes_list,
        fallback_used=fallback_used,
        fallback_reason=fallback_reason,
    )


def _parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _compute_order_date(
    target: date,
    today: date,
    max_age_days: int,
    processing_max_days: int,
    language: str,
) -> tuple[str, str | None]:
    """Return (optimal_order_date_iso, urgency_note_or_None).

    Formula: order_date = target_submission - max_age_days + processing_max + safety_buffer
    If the result is before today, surface an "order ASAP" warning.
    """
    ideal_issue_date = target - timedelta(days=max_age_days - _SAFETY_BUFFER_DAYS)
    order_date = ideal_issue_date - timedelta(days=processing_max_days)
    if order_date < today:
        if language == "de":
            note = (
                "So früh wie möglich beauftragen -der ideale Zeitplan ist bereits "
                "überschritten. Legen Sie ggf. den Einreichungstermin später."
            )
        else:
            note = (
                "Order as soon as possible -the ideal timing window has already "
                "passed. Consider moving your submission date later."
            )
        return today.isoformat(), note
    return order_date.isoformat(), None
