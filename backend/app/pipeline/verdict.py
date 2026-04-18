"""Stage 10 -Verdict: Aggregate results, generate German tips, compute traffic light.

Generates actionable German-language tips using GPT-4.1 mini.
Tips must be concrete (e.g., "Bitte Antrag im Original unterschreiben")
not generic (e.g., "Bitte überprüfen Sie die Anforderungen").

Time budget: 1-2s
"""

from ..llm.client import raw_completion
from ..llm.model_registry import get_model
from ..schemas.base import IssueSeverity, TrafficLight
from ..schemas.pipeline_state import PipelineState

TIPS_PROMPT = """Du bist ein Experte für deutsche Approbationsverfahren.
Basierend auf den folgenden erkannten Problemen eines Dokuments, gib konkrete,
umsetzbare Handlungsempfehlungen auf Deutsch.

Dokumenttyp: {doc_class}
Erkannte Probleme:
{issues}

Regeln:
- Maximal 3 Tipps
- Jeder Tipp muss eine konkrete Handlung beschreiben (was genau tun, wohin schicken)
- KEINE generischen Tipps wie "Bitte überprüfen Sie die Anforderungen"
- Tipps auf Deutsch in einfacher Sprache
- Ein Tipp pro Zeile, ohne Nummerierung oder Aufzählungszeichen

Tipps:"""


async def run_verdict(state: PipelineState) -> PipelineState:
    """Generate verdict, tips, and finalize document result."""

    # Compute traffic light verdict
    has_errors = any(i.severity == IssueSeverity.ERROR for i in state.issues)
    has_warnings = any(i.severity == IssueSeverity.WARNING for i in state.issues)
    has_conditionals = any(r.status.value == "conditional" for r in state.rule_compliance)

    if has_errors:
        verdict = TrafficLight.RED
    elif has_warnings or has_conditionals:
        verdict = TrafficLight.YELLOW
    else:
        verdict = TrafficLight.GREEN

    # Generate German tips via LLM (only if there are issues)
    tips = []
    if state.issues:
        try:
            doc_class = state.classification.doc_class.value if state.classification else "UNKNOWN"
            issues_text = "\n".join(
                f"- [{i.severity.value}] {i.code.value}: {i.message}"
                for i in state.issues
            )
            prompt = TIPS_PROMPT.replace("{doc_class}", doc_class).replace("{issues}", issues_text)

            model_config = get_model("tips")
            response = await raw_completion(
                model=model_config.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=model_config.temperature,
                max_tokens=model_config.max_tokens,
            )
            tips = [line.strip() for line in response.strip().split("\n") if line.strip()]
            tips = tips[:3]  # Max 3 tips
        except Exception:
            # Fallback: generate simple tips from issue messages
            tips = [i.message for i in state.issues[:3]]
    else:
        tips = ["Alle Anforderungen erfüllt. Das Dokument kann eingereicht werden."]

    state.tips = tips

    return state
