"""Loads roadmap YAML templates from config/roadmap/ and provides lookup helpers.

All loads are cached at import time. Calling code works with plain dicts.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from ..config import CONFIG_DIR, get_hague_members


ROADMAP_DIR: Path = CONFIG_DIR / "roadmap"
COUNTRIES_DIR: Path = ROADMAP_DIR / "countries"
BUNDESLAENDER_DIR: Path = ROADMAP_DIR / "bundeslaender"
TEMPLATES_DIR: Path = ROADMAP_DIR / "templates"

# List of EU/EEA country codes. Kept short and explicit -we don't need a full
# list since the generic EU template covers anything in this set without a
# dedicated file.
_EU_COUNTRY_CODES: set[str] = {
    "AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR",
    "HR", "HU", "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO",
    "SE", "SI", "SK",
    # EEA
    "IS", "LI", "NO",
    # Associated
    "CH",
}


def _load_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@lru_cache
def load_steps_catalog() -> dict[str, dict]:
    """Return {step_id: step_definition} from steps.yaml."""
    data = _load_yaml(ROADMAP_DIR / "steps.yaml")
    return data.get("steps", {})


@lru_cache
def load_bundesland(code: str) -> dict | None:
    """Return the Bundesland template for the given 2-letter code, or None."""
    mapping = {
        "BE": "berlin.yaml",
        "NW": "nrw.yaml",
        "BY": "bayern.yaml",
    }
    filename = mapping.get(code.upper())
    if not filename:
        return None
    path = BUNDESLAENDER_DIR / filename
    if not path.exists():
        return None
    return _load_yaml(path)


@lru_cache
def load_country(country_code: str) -> dict | None:
    """Return the country override file, or None if we don't have one."""
    mapping = {
        "IR": "iran.yaml",
        "EG": "egypt.yaml",
        "SY": "syria.yaml",
        "IN": "india.yaml",
        "RS": "serbia.yaml",
    }
    filename = mapping.get(country_code.upper())
    if not filename:
        return None
    return _load_yaml(COUNTRIES_DIR / filename)


@lru_cache
def load_template(name: str) -> dict:
    """Load one of the generic fallback templates by short name."""
    filename = f"{name}.yaml"
    return _load_yaml(TEMPLATES_DIR / filename)


def country_profile(country_code: str, is_eu_citizen: bool) -> dict:
    """Return a merged country profile: dedicated file if present, else a
    generic template based on EU status and Hague membership.

    The returned dict always has these keys:
        country_code, country_name (dict en/de), eu_status, is_hague_member,
        legalization_path, step_overrides (dict), note (optional)
    """
    code = country_code.upper()
    country_file = load_country(code)
    if country_file:
        return {**country_file, "_source": "dedicated"}

    # Fall back to a generic template.
    is_eu = is_eu_citizen or code in _EU_COUNTRY_CODES
    if is_eu:
        template = load_template("generic_eu")
        tag = "generic_eu"
    else:
        is_hague = code in set(get_hague_members())
        template = load_template(
            "generic_non_eu_hague" if is_hague else "generic_non_eu_non_hague"
        )
        tag = "generic_non_eu_hague" if is_hague else "generic_non_eu_non_hague"

    # Populate the country identity from the user's input since the template is
    # agnostic about which specific country this is.
    result = {**template, "_source": tag}
    result["country_code"] = code
    result.setdefault("country_name", {"en": code, "de": code})
    return result


def bundesland_profile(bundesland_code: str | None) -> dict | None:
    """Return the Bundesland template or None when no code was provided."""
    if not bundesland_code:
        return None
    return load_bundesland(bundesland_code)


def merge_step(step_id: str, country_overrides: dict | None) -> dict:
    """Merge the catalog entry with any country-level overrides. Returns a
    flat dict per step with keys ready for the RoadmapStep schema."""
    base = load_steps_catalog().get(step_id)
    if not base:
        raise KeyError(f"Unknown step id: {step_id}")

    merged = {
        "id": step_id,
        "doc_class": base.get("doc_class"),
        "title": dict(base.get("title", {})),
        "description_hint": dict(base.get("description_hint", {})),
        "estimated_days": list(base.get("estimated_days", [1, 7])),
        "estimated_cost_eur": list(base.get("estimated_cost_eur", [0, 0])),
        "is_time_limited": bool(base.get("is_time_limited", False)),
        "max_age_days": base.get("max_age_days"),
        "requires": list(base.get("requires", [])),
        "authority": base.get("authority"),
        "authority_url": base.get("authority_url"),
    }

    # Apply country-specific overrides on top (country files only override
    # particular keys, not the whole step).
    if country_overrides:
        override = (country_overrides.get("step_overrides") or {}).get(step_id)
        if override:
            if "title" in override:
                merged["title"] = {**merged["title"], **override["title"]}
            if "description_hint" in override:
                merged["description_hint"] = {
                    **merged["description_hint"],
                    **override["description_hint"],
                }
            for key in ("authority", "authority_url"):
                if key in override:
                    merged[key] = override[key]
            for key in ("estimated_days", "estimated_cost_eur"):
                if key in override:
                    merged[key] = list(override[key])

    return merged
