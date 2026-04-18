"""Intent classifier: determines what the user is asking about.

One LLM call (GPT-4.1 nano) returns a structured ChatIntent. The retrieval
step uses the intent + doc_class + country_code to pull the right config
entries. If in_scope is False, the backend skips answer generation entirely
and streams a canned refusal.
"""

from typing import Literal

from pydantic import BaseModel, Field

from ..llm.client import structured_completion
from ..llm.model_registry import get_model
from ..schemas.base import DocClass


# Fallback keyword map: if the nano classifier misses doc_class, these substrings
# (case-insensitive) hint at the intended class. Only used when LLM returns None.
_DOC_CLASS_KEYWORDS: dict[DocClass, tuple[str, ...]] = {
    DocClass.ANTRAG_APPROBATION: ("antrag", "application form", "approbation application"),
    DocClass.NACHWEIS_ZUSTAENDIGKEIT: ("nachweis der zuständigkeit", "zustaendigkeit", "proof of jurisdiction", "einladung", "einstellungszusage"),
    DocClass.CV_SIGNED: ("lebenslauf", "resume", "curriculum vitae", " cv "),
    DocClass.DIPLOMA: ("diplom", "diploma", "medical degree", "doctor of medicine", "ausbildungsnachweis"),
    DocClass.CURRICULUM: ("studienplan", "curriculum", "study plan", "syllabus"),
    DocClass.ARBEITSZEUGNIS: ("arbeitszeugnis", "employment certificate", "work reference"),
    DocClass.LICENSE: ("berufslizenz", "license", "medical license", "registration"),
    DocClass.PASSPORT: ("reisepass", "passport"),
    DocClass.MELDEBESCHEINIGUNG: ("meldebescheinigung", "aufenthaltsbescheinigung", "residence registration"),
    DocClass.BIRTH_CERT: ("geburtsurkunde", "birth certificate"),
    DocClass.NAME_CHANGE: ("heiratsurkunde", "marriage certificate", "namensänderung", "name change"),
    DocClass.EU_FUEHRUNGSZEUGNIS: ("europäisches führungszeugnis", "eu führungszeugnis", "belegart"),
    DocClass.HEIMAT_FUEHRUNGSZEUGNIS: ("police clearance", "criminal record", "heimat führungszeugnis"),
    DocClass.GOOD_STANDING: ("good standing", "unbedenklichkeitsbescheinigung"),
    DocClass.AERZTLICHE_BESCHEINIGUNG: ("ärztliche bescheinigung", "health certificate", "praxisstempel"),
    DocClass.B2_CERT: ("b2", "telc", "testdaf", "ösd", "goethe-institut", "sprachzertifikat"),
    DocClass.FSP_CERT: ("fachsprachprüfung", "fsp", "ärztekammer"),
    DocClass.PROMOTIONSURKUNDE: ("promotionsurkunde", "dr. med", "dr med", "doctorate", "dissertation"),
}


def _infer_doc_class_from_text(text: str) -> DocClass | None:
    """Best-effort keyword match to recover a single doc_class."""
    lower = text.lower()
    padded = f" {lower} "
    for doc_class, keywords in _DOC_CLASS_KEYWORDS.items():
        for kw in keywords:
            if kw in padded:
                return doc_class
    return None


def _infer_doc_classes_from_text(text: str) -> list[DocClass]:
    """Return ALL doc_classes matched by keywords. Used when the classifier
    reports an intent that expects multiple classes but returned an empty list."""
    lower = text.lower()
    padded = f" {lower} "
    found: list[DocClass] = []
    for doc_class, keywords in _DOC_CLASS_KEYWORDS.items():
        for kw in keywords:
            if kw in padded:
                found.append(doc_class)
                break  # one match per class is enough
    return found


# Short stoplist-style language hints. Counts distinctive words in the user's
# message -whichever side wins, we trust over the classifier's language field
# (the nano model often mislabels language when the system prompt is German-heavy).
_EN_HINTS = {
    "what", "which", "how", "does", "do", "is", "are", "the", "need", "needs",
    "require", "requires", "can", "could", "should", "for", "my", "i", "me",
    "with", "about", "please", "hello", "hi", "when", "where", "why",
}
_DE_HINTS = {
    "was", "welche", "welcher", "welches", "wie", "ist", "sind", "der", "die",
    "das", "den", "dem", "ein", "eine", "einen", "muss", "müssen", "kann",
    "können", "brauche", "brauchen", "benötige", "mein", "meine", "meiner",
    "ich", "mir", "mit", "hallo", "wann", "wo", "warum", "nicht",
}


# Short greeting patterns the nano model sometimes maps onto a random intent.
# If the message is only a greeting / acknowledgement, override to out_of_scope.
_GREETING_WORDS = {
    "hi", "hello", "hey", "yo", "hiya",
    "hallo", "hi!", "hello!", "hey!",
    "guten morgen", "guten tag", "guten abend", "moin",
    "thanks", "thank you", "danke", "danke schön",
    "ok", "okay", "bye", "tschüss", "ciao",
}


def _is_greeting_only(text: str) -> bool:
    cleaned = text.strip().lower().strip(".,!?;:")
    if len(cleaned) <= 20 and cleaned in _GREETING_WORDS:
        return True
    # Handle "hello, how are you" etc. up to 4 tokens.
    tokens = cleaned.replace(",", " ").replace("!", " ").split()
    if 0 < len(tokens) <= 4:
        if tokens[0] in _GREETING_WORDS:
            return True
    return False


def _detect_language(text: str) -> str:
    """Return 'de' or 'en' based on which hint-word set dominates. Defaults to 'en'."""
    tokens = {t.strip(".,!?:;") for t in text.lower().split()}
    en_hits = len(tokens & _EN_HINTS)
    de_hits = len(tokens & _DE_HINTS)
    if de_hits > en_hits:
        return "de"
    if en_hits > de_hits:
        return "en"
    # Tie or no hits → check for German-specific characters as a last resort.
    if any(c in text for c in "äöüßÄÖÜ"):
        return "de"
    return "en"


INTENT_PROMPT = """You are the intent classifier for a chat assistant that answers
questions about German Approbation (medical licensing) document requirements.

Your only job: read the user's latest message (with optional conversation history for
context) and return a ChatIntent. Do NOT answer the question.

Intents:
- list_all_documents: user wants the full list of documents for Approbation.
  Examples: "What documents do I need?", "Welche Unterlagen brauche ich?"

- document_requirements: user asks about requirements for a specific document type.
  Examples: "What does a diploma need?", "Requirements for the CV?"
  → Set doc_classes to a list with the matching enum value.

- specific_rule: user asks about one specific rule/flag for one or more documents.
  Examples: "Does the CV need a signature?", "Apostille on passport?"
  → Set doc_classes. Put the rule keyword(s) in topic_keywords.

- multi_document_comparison: user asks about or compares multiple documents in ONE
  question.
  Examples: "Do both the diploma and passport need certified copies?"
            "Which documents need a signature?"
            "Compare the requirements for the Antrag and the CV."
  → Set doc_classes to ALL referenced classes (2 or more).

- apostille_country: user asks whether a specific country issues apostilles.
  Examples: "Does Iran need an apostille?", "Is Egypt a Hague member?"
  → Set country_code (ISO-3166 alpha-2, e.g. "IR", "EG").

- concept_explanation: user asks what an abstract term or concept MEANS,
  without reference to a specific document.
  Examples: "What is a certified copy?", "Was bedeutet Apostille?",
  "What does Belegart O mean?"
  → Put the concept in topic_keywords.
  → DO NOT use this intent for questions like "how old can X be?", "can X be
    submitted later?", "does X need Y?" -those are specific_rule.

- process_overview: user asks about the overall Approbation process at a
  HIGH LEVEL -steps, stages, sequence.
  Examples: "How does the process work?", "What is Approbation?"
  → DO NOT use this intent for questions about processing TIMES, DURATIONS,
    or FEES. Those are out_of_scope.

- roadmap_intake: user asks for a PERSONALIZED plan tailored to their
  specific country / Bundesland / situation. Signals: first person pronouns
  ("my", "for me", "I am from", "mein", "für mich"), explicit asks for a
  plan or roadmap.
  Examples: "Help me plan my application",
            "Ich brauche einen persönlichen Plan für mich",
            "Give me a step-by-step roadmap for MY situation",
            "What's my next step given I'm from Iran?",
            "Was ist mein nächster Schritt als Ägypter in Berlin?"
  → DO NOT use this intent for:
    * generic questions like "What is Approbation?" (process_overview)
    * list-style questions like "Which documents can be submitted later?"
      (list_all_documents)
    * single-document questions like "how old can X be?" (specific_rule)
    * "what does the process look like" without personal context (process_overview)

- out_of_scope: anything not covered above. Always use this for:
    * Visa and immigration questions
    * Processing times, durations, how long it takes, how fast something is
    * Fees, costs, prices
    * Translation service recommendations
    * Legal advice, appeals, rejections
    * Specific Bundesland timelines or case handling
    * Medical licensing in countries other than Germany
    * Personal case handling ("my case", "my application status")
  → Set in_scope to false. Always.

Decision tree for documents:
  - If the question asks about a RULE or REQUIREMENT (max age, needs signature,
    certified copy, apostille, can be submitted later, must be original, etc.)
    for ONE specific document → specific_rule.
  - Same but for TWO OR MORE documents → multi_document_comparison.
  - If the question asks for the FULL SET of requirements for a specific
    document without singling out a rule → document_requirements.
  - If the question asks what a TERM means, independent of any document →
    concept_explanation.

Mapping common document names to doc_class enum values:
- Antrag / application form → ANTRAG_APPROBATION
- Lebenslauf / CV / resume → CV_SIGNED
- Diploma / Medical Degree / Ausbildungsnachweis → DIPLOMA
- Curriculum / Studienplan → CURRICULUM
- Arbeitszeugnis / employment certificate → ARBEITSZEUGNIS
- License / Berufslizenz → LICENSE
- Passport / Reisepass → PASSPORT
- Meldebescheinigung / residence registration → MELDEBESCHEINIGUNG
- Geburtsurkunde / birth certificate → BIRTH_CERT
- Heiratsurkunde / marriage / name change → NAME_CHANGE
- Europäisches Führungszeugnis → EU_FUEHRUNGSZEUGNIS
- Heimat Führungszeugnis / police clearance (home country) → HEIMAT_FUEHRUNGSZEUGNIS
- Good Standing / Unbedenklichkeitsbescheinigung → GOOD_STANDING
- Ärztliche Bescheinigung / health certificate → AERZTLICHE_BESCHEINIGUNG
- B2 / Sprachzertifikat B2 → B2_CERT
- FSP / Fachsprachprüfung → FSP_CERT
- Promotionsurkunde / Dr. med. → PROMOTIONSURKUNDE

Detect the language of the user's latest message as "de" or "en".

Return ONLY the structured intent. No free text."""


class ChatIntent(BaseModel):
    intent: Literal[
        "list_all_documents",
        "document_requirements",
        "specific_rule",
        "multi_document_comparison",
        "apostille_country",
        "concept_explanation",
        "process_overview",
        "roadmap_intake",
        "out_of_scope",
    ]
    doc_classes: list[DocClass] = Field(
        default_factory=list,
        description="All document classes referenced in the question. May be empty for intents that don't target a specific document.",
    )
    country_code: str | None = Field(
        None, description="ISO-3166 alpha-2 country code, only for apostille_country intent"
    )
    topic_keywords: list[str] = Field(default_factory=list)
    in_scope: bool = True
    language: Literal["de", "en"] = "en"

    @property
    def doc_class(self) -> DocClass | None:
        """Backwards compatibility: the first doc_class when exactly one is present."""
        return self.doc_classes[0] if len(self.doc_classes) == 1 else None


async def classify_intent(message: str, history: list[dict]) -> ChatIntent:
    """Classify the user's message into a structured ChatIntent.

    `history` is a list of {"role": "user"|"assistant", "content": str} dicts.
    Only the last 4 messages are used for context to keep the classifier focused.
    """
    model_config = get_model("chat_intent")

    # Build classifier messages: system prompt + trimmed history + latest message
    messages = [{"role": "system", "content": INTENT_PROMPT}]
    for turn in history[-4:]:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": message})

    try:
        intent = await structured_completion(
            model=model_config.model,
            response_model=ChatIntent,
            messages=messages,
            temperature=model_config.temperature,
            max_tokens=model_config.max_tokens,
        )
    except Exception:
        # If classification fails for any reason, treat as out_of_scope so the
        # user still gets a graceful response instead of a 500 error.
        return ChatIntent(
            intent="out_of_scope",
            in_scope=False,
            language="en",
        )

    # Keyword-based safety net: recover doc_classes when the classifier picks
    # an intent that expects one or more but returned an empty list.
    needs_docs = intent.intent in {
        "document_requirements",
        "specific_rule",
        "multi_document_comparison",
    }
    if needs_docs and not intent.doc_classes:
        if intent.intent == "multi_document_comparison":
            inferred_all = _infer_doc_classes_from_text(message)
            if inferred_all:
                intent = intent.model_copy(update={"doc_classes": inferred_all})
        else:
            single = _infer_doc_class_from_text(message)
            if single is not None:
                intent = intent.model_copy(update={"doc_classes": [single]})

    # Upgrade single-document intents to multi_document_comparison when two or
    # more documents are actually referenced. Handles the common nano-model
    # failure where it picks specific_rule + [DocA, DocB] instead of the correct
    # multi_document_comparison intent label.
    if intent.intent in {"document_requirements", "specific_rule"}:
        inferred_from_text = _infer_doc_classes_from_text(message)
        # Merge while preserving order: classifier's list first, then any
        # keyword-detected docs the classifier missed.
        seen = set(intent.doc_classes)
        merged = list(intent.doc_classes)
        for dc in inferred_from_text:
            if dc not in seen:
                merged.append(dc)
                seen.add(dc)
        if len(merged) >= 2:
            intent = intent.model_copy(update={
                "intent": "multi_document_comparison",
                "doc_classes": merged,
            })

    # Language override: the nano classifier's `language` is unreliable when the
    # system prompt is German-heavy. Trust a deterministic word-based check on
    # the user's actual message instead. Critical for out-of-scope canned
    # responses, which use this field directly to pick German vs. English text.
    detected = _detect_language(message)
    if detected != intent.language:
        intent = intent.model_copy(update={"language": detected})

    # Consistency enforcement: out_of_scope intent must have in_scope=False.
    # The nano model sometimes leaves the default True even when choosing this
    # intent, which causes the router to proceed into retrieval with no context.
    if intent.intent == "out_of_scope" and intent.in_scope is True:
        intent = intent.model_copy(update={"in_scope": False})
    # And the reverse: if the classifier picked a real in-scope intent, trust
    # that choice and force in_scope=True. The nano model occasionally sets
    # in_scope=False as a conservative default even when it chose a valid
    # intent (like apostille_country), which would route the response through
    # the canned out-of-scope refusal instead of real retrieval.
    elif intent.intent != "out_of_scope" and intent.in_scope is False:
        intent = intent.model_copy(update={"in_scope": True})

    # Greeting / chit-chat override. The nano model tends to map short messages
    # like "hi" onto whatever intent sits first in the list. Force them to
    # out_of_scope so the canned refusal lists the assistant's capabilities.
    if _is_greeting_only(message):
        intent = intent.model_copy(update={
            "intent": "out_of_scope",
            "in_scope": False,
            "doc_classes": [],
        })

    return intent
