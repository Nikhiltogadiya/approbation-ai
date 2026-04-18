"""Model registry: load model configuration from models.yaml.

Provides a simple interface to look up which model to use for each
pipeline task, along with its parameters (temperature, max_tokens, timeout).
"""

from dataclasses import dataclass

from ..config import get_model_config


@dataclass
class ModelConfig:
    provider: str
    model: str
    temperature: float
    max_tokens: int
    timeout_seconds: int


def get_model(task: str) -> ModelConfig:
    """Get the model configuration for a pipeline task.

    Args:
        task: One of 'classify', 'extract', 'ocr', 'formal_flags_vision', 'tips'
    """
    config = get_model_config()
    if task not in config:
        raise ValueError(f"Unknown task: {task}. Available: {list(config.keys())}")

    entry = config[task]
    return ModelConfig(
        provider=entry["provider"],
        model=entry["model"],
        temperature=entry.get("temperature", 0),
        max_tokens=entry.get("max_tokens", 2000),
        timeout_seconds=entry.get("timeout_seconds", 10),
    )
