"""Loads Anschreiben templates and authority addresses from config/submission/."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from ..config import CONFIG_DIR


SUBMISSION_DIR: Path = CONFIG_DIR / "submission"
ANSCHREIBEN_DIR: Path = SUBMISSION_DIR / "anschreiben"
FORMS_DIR: Path = SUBMISSION_DIR / "forms"
ADDRESSES_FILE: Path = SUBMISSION_DIR / "addresses.yaml"


def _load_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@lru_cache
def load_base_template() -> dict:
    return _load_yaml(ANSCHREIBEN_DIR / "_base.yaml")


@lru_cache
def load_addresses() -> dict:
    return _load_yaml(ADDRESSES_FILE)


@lru_cache
def load_template(bundesland: str) -> dict:
    """Return the effective template (base merged with Bundesland overrides).

    Missing Bundesland codes fall back to the base template alone.
    """
    base = dict(load_base_template())

    mapping = {
        "BE": "berlin.yaml",
        "NW": "nrw.yaml",
        "BY": "bayern.yaml",
        "BW": "bw.yaml",
    }
    filename = mapping.get(bundesland.upper())
    if filename:
        path = ANSCHREIBEN_DIR / filename
        if path.exists():
            overrides = _load_yaml(path)
            # Merge: overrides win on top-level keys. Deep merge isn't needed because
            # each key in the YAML is self-contained (list, string, or small dict).
            base.update(overrides)

    return base


def authority_profile(bundesland: str) -> dict:
    """Return the authority profile for a Bundesland, or the generic fallback."""
    addresses = load_addresses()
    code = (bundesland or "").upper()
    if code in addresses:
        return addresses[code]
    return addresses.get("_fallback", {})


def form_path_for(bundesland: str) -> Path | None:
    """Return the fillable PDF path for a Bundesland, or None if not available."""
    mapping = {
        "BE": "antrag_berlin.pdf",
        "BW": "antrag_bw.pdf",
    }
    filename = mapping.get((bundesland or "").upper())
    if not filename:
        return None
    path = FORMS_DIR / filename
    return path if path.exists() else None


def fallback_form_url(bundesland: str) -> str | None:
    """URL of the official blank form for Bundesländer without a fillable PDF."""
    return {
        "BY": "https://www.regierung.oberbayern.bayern.de/aufgaben/gesundheit_verbraucherschutz/heilberufe/",
        "NW": "https://www.bezreg-muenster.de/de/gesundheit_und_soziales/approbation/approbation.html",
    }.get((bundesland or "").upper())
