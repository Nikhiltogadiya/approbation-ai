"""Stage 4 -Classify: Determine document type using GPT-4.1 nano.

Sends the first 2,000 tokens of extracted text to GPT-4.1 nano with
structured output to guarantee the response matches the 19-value DocClass enum.
Uses OpenAI's constrained decoding for 100% schema compliance.

Time budget: 1-2s
"""

from pathlib import Path

from ..llm.client import structured_completion
from ..llm.model_registry import get_model
from ..schemas.base import ClassificationResult, DocClass
from ..schemas.pipeline_state import PipelineState

# Load prompt template
_PROMPT_PATH = Path(__file__).parent.parent / "llm" / "prompts" / "classify.txt"
_PROMPT_TEMPLATE = _PROMPT_PATH.read_text(encoding="utf-8")

# Max tokens to send for classification (first 2000 tokens ~ 8000 chars)
MAX_TEXT_CHARS = 8000


async def run_classify(state: PipelineState) -> PipelineState:
    """Classify the document into one of 19 types."""

    # Get the best available text
    text = state.ocr_text or state.embedded_text or state.docx_text or ""

    if not text.strip():
        # No text at all -return UNKNOWN
        state.classification = ClassificationResult(
            doc_class=DocClass.UNKNOWN,
            confidence=0.0,
            reasoning="No text could be extracted from the document.",
        )
        return state

    # Truncate to first MAX_TEXT_CHARS for classification
    text_for_classify = text[:MAX_TEXT_CHARS]

    # Build the prompt
    prompt = _PROMPT_TEMPLATE.replace("{text}", text_for_classify)

    model_config = get_model("classify")

    # Call GPT-4.1 nano with structured output
    result = await structured_completion(
        model=model_config.model,
        response_model=ClassificationResult,
        messages=[{"role": "user", "content": prompt}],
        temperature=model_config.temperature,
        max_tokens=model_config.max_tokens,
        max_retries=2,
    )

    state.classification = result
    return state
