"""Application configuration loaded from environment and YAML files."""

import os
from pathlib import Path
from functools import lru_cache

import yaml
from pydantic_settings import BaseSettings


# Project root: ki-check/
PROJECT_ROOT = Path(__file__).parent.parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
BACKEND_ROOT = Path(__file__).parent.parent


class Settings(BaseSettings):
    """Settings loaded from environment variables / .env file."""

    openai_api_key: str = ""
    gemini_api_key: str = ""
    reference_date: str = "2026-04-16"
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True
    storage_dir: str = str(BACKEND_ROOT / "storage")

    model_config = {"env_file": str(PROJECT_ROOT / ".env"), "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()


def load_yaml(filename: str) -> dict:
    """Load a YAML config file from the config/ directory."""
    path = CONFIG_DIR / filename
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache
def get_model_config() -> dict:
    return load_yaml("models.yaml")


@lru_cache
def get_rules_config() -> dict:
    return load_yaml("rules.yaml")


@lru_cache
def get_doc_classes_config() -> dict:
    return load_yaml("doc_classes.yaml")


def get_hague_members() -> list[str]:
    """Load Hague Convention member state codes."""
    import json

    path = CONFIG_DIR / "hague_members.json"
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["members"]
