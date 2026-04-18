"""Streaming answer generator.

Uses the raw AsyncOpenAI client (not Instructor) because Instructor does not
support streaming. Yields token strings as they arrive from the model.
"""

from typing import AsyncIterator

from ..llm.client import get_openai_client
from ..llm.model_registry import get_model


async def stream_answer(messages: list[dict]) -> AsyncIterator[str]:
    """Stream the assistant's answer token-by-token from the chat_answer model."""
    model_config = get_model("chat_answer")
    client = get_openai_client()

    stream = await client.chat.completions.create(
        model=model_config.model,
        messages=messages,
        temperature=model_config.temperature,
        max_tokens=model_config.max_tokens,
        stream=True,
    )

    async for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta
        if delta and delta.content:
            yield delta.content
