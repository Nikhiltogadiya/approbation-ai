"""LLM client wrappers using Instructor for structured output.

All LLM calls go through Instructor with a Pydantic response_model.
This guarantees schema compliance and provides automatic retry on
validation failures. Uses AsyncOpenAI for non-blocking pipeline execution.
"""

import base64
import io
from typing import TypeVar

import instructor
from openai import AsyncOpenAI
from PIL import Image
from pydantic import BaseModel

from ..config import get_settings

T = TypeVar("T", bound=BaseModel)

# Singleton client instance
_openai_client: AsyncOpenAI | None = None
_instructor_client = None


def get_openai_client() -> AsyncOpenAI:
    """Get or create the async OpenAI client."""
    global _openai_client
    if _openai_client is None:
        settings = get_settings()
        _openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _openai_client


def get_instructor_client():
    """Get or create the Instructor-wrapped OpenAI client."""
    global _instructor_client
    if _instructor_client is None:
        _instructor_client = instructor.from_openai(
            get_openai_client(),
            mode=instructor.Mode.JSON_SCHEMA,
        )
    return _instructor_client


async def structured_completion(
    model: str,
    response_model: type[T],
    messages: list[dict],
    temperature: float = 0,
    max_tokens: int = 2000,
    max_retries: int = 2,
) -> T:
    """Call an LLM with structured output via Instructor.

    Returns a validated Pydantic model instance. Automatically retries
    if the response fails schema validation.
    """
    client = get_instructor_client()
    return await client.chat.completions.create(
        model=model,
        response_model=response_model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        max_retries=max_retries,
    )


async def raw_completion(
    model: str,
    messages: list[dict],
    temperature: float = 0,
    max_tokens: int = 4000,
) -> str:
    """Call an LLM without structured output -returns raw text content."""
    client = get_openai_client()
    response = await client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content or ""


def pil_image_to_base64(image: Image.Image, format: str = "PNG") -> str:
    """Convert a PIL Image to a base64-encoded data URI for OpenAI vision."""
    buffer = io.BytesIO()
    image.save(buffer, format=format)
    b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
    mime = "image/png" if format == "PNG" else "image/jpeg"
    return f"data:{mime};base64,{b64}"


def build_vision_message(text_prompt: str, images: list[Image.Image]) -> list[dict]:
    """Build a message with text + image content for vision models."""
    content = [{"type": "text", "text": text_prompt}]
    for img in images:
        data_uri = pil_image_to_base64(img)
        content.append({
            "type": "image_url",
            "image_url": {"url": data_uri, "detail": "high"},
        })
    return [{"role": "user", "content": content}]
