# KI-Check system architecture

This document describes the architecture **as implemented** in the current tree.
It is a faithful tour of the code that is actually committed,
not a retrospective plan or a wish list. If something is listed here you can
open the file and find it. If something you expect is missing, it is because
the code does not do that yet.

The document is written for a new engineer joining the repo. Read it top to
bottom and you should be able to answer "what file do I edit to change X"
for any X that currently exists.

## 1. What the product does

KI-Check helps international medical graduates (IMGs) who are applying for the
German **Approbation** - the licence to practise medicine in Germany. The
application is paper, it requires around 18 different documents, each with
specific formal rules (original signature, certified copy, apostille, maximum
age in days), and authorities reject applications for subtle formal defects.

The product has four user-facing features, each backed by its own HTML page
under `frontend/public/` and its own router on the FastAPI backend:

| Feature | Frontend page | Backend router | What it does |
|---|---|---|---|
| Document review | `/app` -> `index.html` | `api/upload.py`, `api/process.py`, `api/status.py`, `api/bundle.py` | Upload a document, run the 10-stage pipeline, show a verdict |
| Plan the journey | `/roadmap.html` | `roadmap/router.py` | Generate a personalised step-by-step roadmap from (country, Bundesland, German level) |
| Submission kit | `/submission.html` | `submission/router.py` | Fill the official Antrag PDF, render an Anschreiben from templates, build an envelope checklist |
| Chat assistant | Floating bubble on every page | `chat/router.py` | Answer questions about document rules with a multi-stage pipeline streamed over SSE |

The **landing page** (`/` -> `landing.html`) is a marketing entry point that
links into these four features. It runs entirely client-side.

## 2. Repository layout

```
approbation-ai/
├── backend/                              Python 3.12, FastAPI, async throughout
│   ├── pyproject.toml                    Dependencies: fastapi, openai, instructor,
│   │                                     pypdfium2, python-docx, Pillow, opencv,
│   │                                     fast-langdetect, rapidfuzz, pypdf, etc.
│   ├── app/
│   │   ├── main.py                       FastAPI entry: mounts 7 routers
│   │   ├── config.py                     Settings + YAML loaders (lru_cache'd)
│   │   ├── api/                          Core pipeline endpoints (upload/process/status/bundle)
│   │   ├── pipeline/                     10 ordered stages + orchestrator
│   │   ├── chat/                         5-stage chat pipeline (guard -> rewrite -> intent -> retrieve -> stream)
│   │   ├── roadmap/                      Deterministic roadmap generator + optional LLM summary
│   │   ├── submission/                   Template-based Anschreiben, PDF form filler, checklist builder
│   │   ├── schemas/                      Pydantic models (base, extraction, pipeline_state, api_models)
│   │   ├── llm/                          OpenAI client wrappers + model registry
│   │   └── utils/                        dates, language, names, preprocessing, apostille
│   └── tests/
├── frontend/                             Primary UI: Node static server + vanilla JS + Tailwind CDN
│   ├── server.js                         517-line HTTP server with hand-rolled routing + proxying
│   ├── lib/                              Node-side helpers (chat-client, ocr-client, document-categories)
│   └── public/                           Static assets: 4 HTML pages, 7 CSS files, 8 JS files
│                                          (floating-panels + landing-nav added
│                                           alongside app/chat/radar/motion/roadmap/submission)
├── config/                               Runtime configuration (all YAML / JSON, no code)
│   ├── models.yaml                       Model registry per task
│   ├── doc_classes.yaml                  Formal requirements for each of 18 classes
│   ├── rules.yaml                        Rule catalog used by pipeline/rules.py
│   ├── hague_members.json                ISO codes of Hague Apostille states
│   ├── document_schemas.json             Extraction schemas served to the frontend
│   ├── roadmap/
│   │   ├── steps.yaml                    Canonical catalogue of all roadmap steps
│   │   ├── countries/<CC>.yaml           Country overrides (iran, egypt, syria, india, serbia)
│   │   ├── bundeslaender/<BL>.yaml       Bundesland templates (berlin, nrw, bayern)
│   │   └── templates/                    generic_eu, generic_non_eu_hague, generic_non_eu_non_hague
│   └── submission/
│       ├── addresses.yaml                Authority postal addresses
│       ├── forms/                        Official Antrag PDFs (Berlin, BW)
│       └── anschreiben/                  Cover-letter templates: _base + per-Bundesland overrides
├── eval/                                 Offline scoring + validation harness
│   ├── score.py                          F1 + classification + flags scoring
│   ├── validate_output.py                JSON schema + disqualifier checks
│   ├── ground_truth/                     Reference JSON per test doc
│   └── chat_tests/                       run_chat_tests.py + test_cases.json + results
├── output/                               Pipeline output JSON, one folder per doc class (19 total)
├── docs/                                 Documentation
│   ├── ARCHITECTURE.md                   System architecture (this file)
│   ├── USAGE.md                          Setup, run, and operator guide
│   └── OUTPUT_SCHEMA_GUIDE.md            Key-by-key explanation of the result JSON
├── README.md                             Project overview
├── CONTRIBUTING.md                       Contribution guidelines
├── LICENSE                               MIT License
└── .env / .env.example                   OPENAI_API_KEY, REFERENCE_DATE, HOST/PORT, STORAGE_DIR
```

The `backend/venv/` directory on disk holds the Python virtual environment and
is not in git. `frontend/node_modules/` is not in git either. Developer-local
agent-rule directories (`.agents/`, `.cursor/`, `.windsurf/`, `.continue/`)
are now in `.gitignore` so they never reach origin.

## 2.1 High-level system architecture

The system has three main layers: the browser client, a Node.js frontend server
that serves HTML/CSS/JS and proxies API calls, and a FastAPI backend that
orchestrates the document pipeline and runs LLM calls. Configuration is 
entirely external (YAML/JSON files), and output is stored locally on disk.

```mermaid
graph TB
    subgraph Client["🌐 Client Layer"]
        Browser["Web Browser<br/>(Chrome, Firefox, Safari)"]
    end

    subgraph Frontend["Frontend (Node :3000)"]
        Server["Node.js Server<br/>frontend/server.js<br/>(static files + proxy)"]
        Assets["HTML/CSS/JS<br/>public/ directory"]
    end

    subgraph Backend["Backend (FastAPI :8000)"]
        API["7 Routers<br/>• upload<br/>• process<br/>• status<br/>• bundle<br/>• chat<br/>• roadmap<br/>• submission"]
        Pipeline["Document Pipeline<br/>10-stage orchestrator<br/>extract → rules → verdict"]
        Chat["Chat Pipeline<br/>5-stage assistant<br/>guard → intent → answer"]
    end

    subgraph Data["Data & Config"]
        Storage["Local Storage<br/>backend/storage/{job_id}/<br/>• original files<br/>• metadata<br/>• results"]
        Config["Config (YAML/JSON)<br/>config/<br/>• models.yaml<br/>• rules.yaml<br/>• doc_classes.yaml<br/>• roadmap/<br/>• submission/"]
    end

    subgraph External["External"]
        OpenAI["OpenAI API<br/>gpt-4.1-nano<br/>gpt-4.1-mini<br/>(LLM calls)"]
    end

    Browser -->|HTTP| Server
    Server -->|Serve| Assets
    Server -->|Proxy| API
    API -->|orchestrate| Pipeline
    API -->|stream| Chat
    Pipeline -->|read| Config
    Pipeline -->|write| Storage
    Pipeline -->|call| OpenAI
    Chat -->|read| Config
    Chat -->|call| OpenAI

    classDef clientLayer fill:#e8f4f8,stroke:#0066cc,color:#003d80
    classDef frontendLayer fill:#fff4e6,stroke:#ff9800,color:#8b5900
    classDef backendLayer fill:#fff3f0,stroke:#f44336,color:#8b3a2b
    classDef dataLayer fill:#f0f4f8,stroke:#607d8b,color:#263238
    classDef externalLayer fill:#f3e5f5,stroke:#9c27b0,color:#4a148c

    class Browser clientLayer
    class Server,Assets frontendLayer
    class API,Pipeline,Chat backendLayer
    class Storage,Config dataLayer
    class OpenAI externalLayer
```

**Key insight**: The system is split into two separate processes (Node at 3000,
FastAPI at 8000) that communicate via HTTP. Configuration is loaded at startup,
and the backend is stateless — all state lives on disk. LLM calls go only to
OpenAI, never anywhere else.

## 3. Service topology

Three processes. One owns the static HTML, one owns the business logic,
one is optional. The diagram below traces every HTTP path the browser
can originate and shows exactly which backend route answers it.

```mermaid
flowchart LR
    Browser(("Browser<br/>user-agent"))

    subgraph Node["Node static server :3000  <br/>  frontend/server.js"]
        direction TB
        Routes["route aliases<br/>/ → landing.html<br/>/app → index.html<br/>/* → public/*"]
        ProxyDoc["lib/ocr-client.js<br/>assessDocument()<br/>3 sequential HTTP calls"]
        ProxyChat["lib/chat-client.js<br/>streamChat()<br/>SSE byte passthrough"]
        ProxyJSON["JSON passthrough<br/>/api/roadmap<br/>/api/submission/*"]
    end

    subgraph API["FastAPI backend :8000  <br/>  backend/app/main.py"]
        direction TB
        Upl["POST /api/upload"]
        Proc["POST /api/process/{job_id}"]
        Stat["GET /api/status/{job_id}"]
        Bund["GET /api/bundle/{job_id}"]
        Cha["POST /api/chat  (SSE)"]
        Road["POST /api/roadmap"]
        Sub["POST /api/submission/anschreiben<br/>POST /api/submission/checklist<br/>POST /api/submission/antrag<br/>POST /api/submission/antrag/preview<br/>GET  /api/submission/antrag/available"]
    end

    FS[("backend/storage/{job_id}/<br/>• original file bytes<br/>• {doc_id}.meta.json<br/>• {doc_id}.result.json")]
    Cfg[("config/<br/>• models.yaml<br/>• doc_classes.yaml<br/>• rules.yaml<br/>• hague_members.json<br/>• roadmap/{steps,countries,<br/>     bundeslaender,templates}<br/>• submission/{addresses,<br/>     anschreiben,forms}")]
    AI[("OpenAI API<br/>gpt-4.1-nano: classify,<br/>  guard, rewriter, intent<br/>gpt-4.1-mini: OCR, extract,<br/>  formal-flags vision,<br/>  tips, chat answer, intake,<br/>  roadmap summary")]

    Browser -->|"GET / /app /roadmap.html<br/>/submission.html + assets"| Routes
    Browser -->|"POST /api/process-document<br/>(multipart file)"| ProxyDoc
    Browser -->|"POST /api/chat<br/>(stream body)"| ProxyChat
    Browser -->|"POST /api/roadmap<br/>+ /api/submission/*"| ProxyJSON

    ProxyDoc -->|1| Upl
    ProxyDoc -->|2| Proc
    ProxyDoc -->|3| Stat
    ProxyChat ==>|"ReadableStream<br/>bytes through"| Cha
    ProxyJSON --> Road
    ProxyJSON --> Sub

    Upl --> FS
    Proc --> FS
    Stat --> FS
    Bund --> FS
    Proc -->|per-stage| AI
    Cha -->|guard/rewriter/intent/<br/>intake/answer| AI
    Cha -->|"retrieve (no LLM)"| Cfg
    Road -->|3-layer merge| Cfg
    Road -.->|optional intro| AI
    Sub -->|zero LLM| Cfg

    classDef fe fill:#edf5f8,stroke:#084C61,color:#0b2a35
    classDef be fill:#fef7ed,stroke:#E8952E,color:#0b2a35
    classDef ext fill:#ffffff,stroke:#70787d,color:#333

    class Routes,ProxyDoc,ProxyChat,ProxyJSON fe
    class Upl,Proc,Stat,Bund,Cha,Road,Sub be
    class FS,Cfg,AI ext
```

What the diagram encodes that prose can't:

- **`assessDocument` is a three-call sequence.** The browser POSTs once to
  `/api/process-document` on Node; the Node layer then calls `/api/upload`,
  `/api/process/{job_id}`, and `/api/status/{job_id}` in order before
  returning a single merged response. The browser never issues those three
  calls directly.
- **`/api/chat` is a byte-for-byte SSE passthrough.** The Node layer does
  not parse SSE events — it reads the `ReadableStream` from the FastAPI
  response and pipes the chunks straight to the browser. This is the
  `==>` bold arrow in the diagram.
- **Not every endpoint hits the LLM.** `/api/submission/*` and
  `/api/bundle/*` read config and filesystem only. `/api/roadmap` hits the
  LLM only for the optional intro paragraph (dashed arrow).
- **The chat retrieve stage reads config, not the LLM.** Retrieval is
  deterministic dictionary lookups against `doc_classes.yaml`,
  `rules.yaml`, and `hague_members.json` — no vector database.

Three processes:

1. **FastAPI backend** (`uvicorn app.main:app`, port 8000 by default). Owns all
   business logic, LLM calls, and the filesystem job store.
2. **Node static server** (`node server.js`, port 3000). Serves the primary
   public HTML/CSS/JS and proxies selected API calls through to FastAPI. This
   is the UI you see at `http://localhost:3000/`.

The FastAPI service allows CORS from any origin
(`app.add_middleware(CORSMiddleware, allow_origins=["*"])` in `main.py`),
which means a future parallel UI could be added without server changes —
but none ships today. An earlier Next.js 16 / React 19 parallel UI lived
at `frontend-next/` covering the document-review flow only; it was
removed when the primary vanilla frontend reached feature parity.

## 4. Backend: `backend/app/`

### 4.1 FastAPI entry (`main.py`, 41 lines)

`main.py` constructs the FastAPI app, enables permissive CORS, declares a
single `GET /health` endpoint, and mounts seven routers:

```python
app.include_router(upload.router,      prefix="/api", tags=["upload"])
app.include_router(process.router,     prefix="/api", tags=["process"])
app.include_router(status.router,      prefix="/api", tags=["status"])
app.include_router(bundle.router,      prefix="/api", tags=["bundle"])
app.include_router(chat_router.router, prefix="/api", tags=["chat"])
app.include_router(roadmap_router.router, prefix="/api", tags=["roadmap"])
app.include_router(submission_router.router, prefix="/api", tags=["submission"])
```

Every external path is therefore under `/api/...`. `GET /health` is the only
non-prefixed route.

### 4.2 Settings and config loading (`config.py`, 65 lines)

Uses `pydantic-settings` to read `.env` at project root:

- `OPENAI_API_KEY` - required for any LLM call; empty string default
- `GEMINI_API_KEY` - declared but unused (Gemini was removed; see `pyproject.toml` comment)
- `REFERENCE_DATE` - default `"2026-04-16"`, the fixed "now" for date arithmetic
- `HOST`, `PORT`, `DEBUG`, `STORAGE_DIR`

Config YAML files are loaded through `@lru_cache`'d helpers: `get_model_config()`,
`get_rules_config()`, `get_doc_classes_config()`, and `get_hague_members()`.
This means a server restart is required to pick up config changes.

### 4.3 Document-review API (`api/`, 4 files, ~216 lines)

The four routers are thin glue around `pipeline.orchestrator.process_document`.
They share a filesystem-based job store under `backend/storage/<job_id>/`:

```
backend/storage/
└── <job_id>/                        job_id = 8-char uuid4 fragment
    ├── <original_filename>.pdf      the uploaded file, bytes preserved
    ├── <doc_id>.meta.json           { doc_id, file_name, file_path,
    │                                   slot_class, bundesland_hint, status,
    │                                   error? }
    └── <doc_id>.result.json         the final DocumentResult JSON
```

The four endpoints:

| Method | Path | Handler | Purpose |
|---|---|---|---|
| POST | `/api/upload` | `api/upload.py` | Accept multipart file + `slot_class` + `bundesland_hint`; create job dir; write meta file; return `(job_id, doc_id)` |
| POST | `/api/process/{job_id}` | `api/process.py` | For every `*.meta.json` in the job dir: call `process_document(...)`, write `<doc_id>.result.json`, update meta status |
| GET  | `/api/status/{job_id}` | `api/status.py` | Read all meta + result files in the job dir; return `{ job_id, status, documents[], error? }` |
| GET  | `/api/bundle/{job_id}` | `api/bundle.py` | Load every `*.result.json` in the job; call `pipeline.cross_doc.run_cross_doc(documents)`; return `BundleResult` |

Processing is **synchronous** inside `POST /process` - the client blocks for
the duration of all LLM calls. There is no background worker, no Redis queue,
no webhook. The Node server in front of the backend performs the three-call
sequence (upload -> process -> status) end-to-end before responding to the
browser, so the browser sees one slow request.

### 4.4 The 10-stage document pipeline (`pipeline/`, 10 files, ~1,081 lines)

`orchestrator.py::process_document(...)` drives every document through an
ordered sequence of async functions. State is a single `PipelineState`
Pydantic model that each stage mutates and returns. The pipeline has two
real decision points — the OCR-skip gate (digital PDFs bypass the VLM)
and the slot-routing gate (UI slot defeats the classifier). The diagram
encodes both, plus the colour-coded cost model: **teal = local Python**,
**amber = OpenAI call**, **deep teal = deterministic pure-Python rules**.

```mermaid
flowchart TD
    Start(["orchestrator.process_document()<br/>(file_path, slot_class, bundesland_hint,<br/>reference_date = 2026-04-16)"])

    S1["<b>1. Ingest</b> · ingest.py<br/>python-magic MIME sniff<br/>pypdfium2 render pages at 300 DPI<br/>python-docx extract DOCX text<br/>preserve embedded PDF text"]
    S2["<b>2. Normalize</b> · normalize.py<br/>OpenCV deskew + adaptive threshold<br/>(skipped for digital PDFs)"]

    OCRGate{"embedded<br/>text<br/>present?"}
    S3A["<b>3a. OCR skipped</b><br/>state.ocr_text = embedded_text<br/>or docx_text"]
    S3B["<b>3b. OCR</b> · ocr.py<br/>GPT-4.1 mini (vision)<br/>one call per page<br/>'preserve language + layout'"]
    LangDet["<b>Language detect</b><br/>fast-langdetect (lid218e)<br/>→ state.detected_language (ISO-639-1)"]

    ClassGate{"slot_class<br/>provided?"}
    S4A["<b>4a. Slot shortcut</b><br/>classification = slot_class<br/>confidence = 1.0<br/>NO LLM CALL"]
    S4B["<b>4b. Classify</b> · classify.py<br/>GPT-4.1 nano + Instructor<br/>response_model = DocClass enum<br/>JSON-Schema mode →<br/>cannot emit invalid class"]

    S5["<b>5. Extract</b> · extract.py<br/>GPT-4.1 mini + Instructor<br/>temperature = 0<br/>max_retries = 2<br/>EXTRACTION_SCHEMA_MAP[doc_class]<br/>→ one of 18 Pydantic schemas"]

    S6["<b>6. Formal Flags</b> · formal_flags.py  (hybrid)<br/>has_signature / has_official_stamp → GPT-4.1 mini vision<br/>has_date → regex on text<br/>has_apostille → regex for Hague invariant<br/>is_certified_copy → regex for 'beglaubigte Kopie'<br/>is_original / is_valid_not_expired → derive from fields<br/>ambiguous → 'unknown'  (never guess, F1 penalty)"]

    S7["<b>7. Rules</b> · rules.py   ★ ZERO LLM<br/>rules.yaml × doc_class<br/>bundesland_conditional: True →<br/>  CONDITIONAL if no hint, else PASS/FAIL<br/>budget < 10 ms"]

    S8["<b>8. Issues</b> · issues.py   ★ ZERO LLM<br/>RuleStatus.FAIL → IssueCode<br/>+ CHRONOLOGICAL_GAP (CV date scan)<br/>+ WRONG_LEVEL (B2 cert parse)<br/>+ MISSING_TRANSLATION (lang ∉ {de, en})<br/>+ EXPIRED_MAX_AGE (utils.dates)"]

    S10["<b>10. Verdict + Tips</b> · verdict.py<br/>GPT-4.1 mini temperature 0.3<br/>up to 3 concrete German tips<br/>prompt rejects generic advice"]

    Agg["<b>Traffic-light aggregation</b><br/>RED if any ERROR issue<br/>YELLOW if WARNING or CONDITIONAL<br/>GREEN otherwise"]

    Out[("DocumentResult JSON<br/>→ backend/storage/{job_id}/<br/>         {doc_id}.result.json")]

    S9note["<b>Stage 9 · Cross-doc</b><br/>cross_doc.run_cross_doc()<br/>NOT called here — runs in<br/>GET /api/bundle/{job_id}<br/>over completed DocumentResults"]

    Start --> S1 --> S2 --> OCRGate
    OCRGate -->|yes| S3A
    OCRGate -->|no| S3B
    S3A --> LangDet
    S3B --> LangDet
    LangDet --> ClassGate
    ClassGate -->|yes| S4A
    ClassGate -->|no| S4B
    S4A --> S5
    S4B --> S5
    S5 --> S6 --> S7 --> S8 --> S10 --> Agg --> Out

    Out -.->|aggregated later| S9note

    classDef local fill:#edf5f8,stroke:#084C61,color:#0b2a35
    classDef llm fill:#fef7ed,stroke:#E8952E,color:#0b2a35
    classDef python fill:#cfe3e8,stroke:#003444,color:#0b2a35,font-weight:bold
    classDef gate fill:#ffffff,stroke:#084C61,color:#084C61,stroke-dasharray:5 5
    classDef io fill:#ffffff,stroke:#70787d,color:#333
    classDef aside fill:#ffffff,stroke:#70787d,color:#333,stroke-dasharray:3 3

    class S1,S2,S3A,LangDet local
    class S3B,S4B,S5,S6,S10 llm
    class S4A,S7,S8,Agg python
    class OCRGate,ClassGate gate
    class Start,Out io
    class S9note aside
```

What the diagram encodes:

- **Two gates, not three.** OCR-skip and slot-routing are the only places
  where the stage sequence branches. Everything else is a straight line.
- **Slot routing saves one LLM call per document** — the 4a path shows
  this literally as "NO LLM CALL".
- **Stage 6 is intentionally hybrid.** Signature/stamp are things VLMs
  can see but regex can't; date/apostille/certified-copy are exact
  invariants regex beats VLM on. The per-flag split is in the
  diagram box itself.
- **Stages 7 and 8 are boxed in a different colour** (pure-Python
  deterministic) to make the "no LLM decides compliance" invariant
  visible, not just claimed.
- **Stage 9 is deliberately off the main path.** Cross-doc runs later in
  `GET /api/bundle/{job_id}` over already-completed results — this
  splits per-doc work from bundle work so the browser can stream
  single-document results without waiting on all 18 slots.

Stage-by-stage:

#### 4.4.1 `ingest.py` (146 lines)
MIME sniff via `python-magic-bin`. Accepted: PDF, PNG, JPG, DOCX. Renders
PDF pages to 300 DPI PIL Images using `pypdfium2`. Extracts embedded text
from digital PDFs (to skip OCR later) and full text from DOCX via
`python-docx`. Budget: ~0.5s.

#### 4.4.2 `normalize.py` (32 lines)
Thin wrapper around `utils/preprocessing.py` that deskews + denoises
page images via OpenCV when they came from a scan. Digital PDFs bypass
this stage.

#### 4.4.3 `ocr.py` (84 lines)
If embedded text or DOCX text already exists, skip. Otherwise send each
page image to **GPT-4.1 mini as a vision model** with an explicit OCR
prompt (preserve language, preserve paragraph structure, do not
translate). Language detection via `fast-langdetect` (fastText lid218e)
populates `state.detected_language` with an ISO 639-1 code. Budget: 2-4s.

#### 4.4.4 `classify.py` (59 lines) and slot routing
If the uploader supplied a `slot_class` (the UI slot the file was dropped
into), `orchestrator.py` short-circuits this stage and sets the
classification directly with confidence 1.0. No LLM call is made. Only
when `slot_class` is missing or `UNKNOWN` does `run_classify` call
**GPT-4.1 nano** via Instructor with the `DocClass` enum as the
`response_model` (constrained decoding guarantees a valid enum value).
The prompt is `backend/app/llm/prompts/classify.txt`. Budget: 1-2s.

#### 4.4.5 `extract.py` (79 lines)
Dispatches on `doc_class` to one of 18 class-specific Pydantic schemas
in `schemas/extraction.py` (`AntragFields`, `CVFields`, `DiplomaFields`,
...). Unknown/unsupported classes fall back to `GenericFields`. The
prompt template is `backend/app/llm/prompts/extract.txt`. Uses
**GPT-4.1 mini** with Instructor + `max_retries=2`, temperature 0.
Budget: 3-5s.

#### 4.4.6 `formal_flags.py` (216 lines)
Mixed LLM + deterministic. Vision calls to GPT-4.1 mini detect
`has_signature` and `has_official_stamp`. Regex over extracted text
detects `has_date`, `has_apostille` (looks for the exact Hague
Convention boilerplate), and `is_certified_copy` ("beglaubigte Kopie" /
"certified copy"). `is_original` and `is_valid_not_expired` are derived
from the extracted fields and dates. Three-way logic: `True` / `False` /
`"unknown"` / `"n/a"`. Per-class applicability comes from
`doc_classes.yaml`. Budget: 2-3s.

#### 4.4.7 `rules.py` (136 lines)
**Zero LLM.** Loads rules from `config/rules.yaml`, iterates the rules
applicable to this doc class, evaluates each against
`state.extraction.*` and `state.formal_flags`, and emits a
`RuleCompliance{rule, status: PASS|FAIL|CONDITIONAL, evidence,
bundesland_note?}` for each. A rule marked `bundesland_conditional: true`
resolves to `CONDITIONAL` when no `bundesland_hint` is present, and to a
definitive `PASS`/`FAIL` when a hint is given. Budget: <0.01s.

#### 4.4.8 `issues.py` (189 lines)
**Zero LLM.** Maps `RuleStatus.FAIL` results to specific `IssueCode`s
(for example a failing `REQUIRES_ORIGINAL_SIGNATURE` becomes
`MISSING_SIGNATURE` with `IssueSeverity.ERROR`). Adds semantic issues
deterministically: `CHRONOLOGICAL_GAP` by scanning CV date ranges,
`WRONG_LEVEL` on B2 cert parsing, `MISSING_TRANSLATION` when the
detected language is not `de` or `en`, `EXPIRED_MAX_AGE` from
`utils.dates.is_expired_max_age()`. Budget: <0.01s.

#### 4.4.9 `cross_doc.py` (121 lines) - runs out of band
Called from `GET /api/bundle/{job_id}`, not from the orchestrator.
Uses `rapidfuzz.fuzz.token_set_ratio()` (threshold 85 high, 70 medium)
plus `utils.names.check_name_match` (which internally uses the Double
Metaphone algorithm via the `metaphone` package) to compare extracted
applicant names across all documents in the job. Name-change documents
(`DocClass.NAME_CHANGE`) suppress what would otherwise be a mismatch.
Also computes bundle completeness: which of the 18 required classes
are missing. Budget: <0.5s.

#### 4.4.10 `verdict.py` (76 lines)
Generates up to 3 concrete **German** tips with `raw_completion()`
against GPT-4.1 mini (`temperature=0.3`). Prompt explicitly rejects
generic advice. The orchestrator then computes the traffic-light
verdict from issue severity and rule status:

- `RED` if any issue has severity `ERROR`
- `YELLOW` if any issue is `WARNING` or any rule is `CONDITIONAL`
- `GREEN` otherwise

Finally writes `processing_time_seconds` into the result.

### 4.5 The chat assistant (`chat/`, 8 files, ~1,696 lines)

`chat/router.py::chat_endpoint` is the only public entry point.
It responds with `text/event-stream` (SSE) and runs a five-stage pipeline.
`frontend/lib/chat-client.js` on the Node side and
`chat.js` on the browser side both parse the SSE events unchanged.

```
POST /api/chat          SSE response
  { message, history }   event: status {classifying|retrieving|answering}
                         event: token   (many)
                         event: metadata (intent, out_of_scope, language)
                         event: done
                         event: roadmap_card (only when intake completes)
```

The chat router is **not** a linear five-stage pipe — it has four
early-exit branches and one fast path that bypasses the classifier.
The diagram below is the literal flow of `_generate_chat_stream()` in
`chat/router.py`:

```mermaid
flowchart TD
    Start(["POST /api/chat<br/>{ message, history }<br/>Accept: text/event-stream"])

    Guard["<b>Stage 1 · Guard</b><br/>run_guard() in guard.py<br/>regex blocklist first →<br/>GPT-4.1 nano fallback if unsure"]
    GuardGate{"is_safe?"}
    BlockExit(("SSE 'token' canned refusal<br/>+ 'done' intent=blocked_by_guard"))

    IntakeGate{"_was_mid_intake(history)<br/>AND NOT<br/>_looks_like_pivot(message)"}
    FastPath["<b>Mid-intake fast path</b><br/>skip rewriter + classifier"]

    Rewrite["<b>Stage 2 · Rewriter</b><br/>rewrite_query() in rewrite.py<br/>GPT-4.1 nano (only if history +<br/>anaphora detected)"]
    Intent["<b>Stage 3 · Intent classifier</b><br/>classify_intent() in intent.py<br/>GPT-4.1 nano + Instructor<br/>→ ChatIntent{intent, doc_classes,<br/>country_code, language,<br/>in_scope, needs_roadmap_intake}<br/>+ keyword fallbacks"]
    ScopeGate{"in_scope?"}
    OOSExit(("SSE 'token' out-of-scope refusal<br/>+ 'done' intent=out_of_scope"))

    IntentGate{"intent ==<br/>'roadmap_intake'?"}

    subgraph Intake["_handle_roadmap_intake()"]
        direction TB
        RunIntake["<b>run_intake()</b> in intake.py<br/>GPT-4.1 mini slot-filler<br/>→ IntakeDecision{slots,<br/>next_message, ready_to_generate,<br/>language}"]
        ReadyGate{"ready_to_generate?"}
        GenRoadmap["<b>generate_roadmap()</b><br/>+ summarize_roadmap() (optional)<br/>emit SSE 'roadmap_ready' payload<br/>then stream confirmation text"]
        AskMore["Stream next_message token-by-token<br/>emit 'done' with slots"]
    end

    Retrieve["<b>Stage 4 · Retrieval</b><br/>retrieve_for_intent() in retrieve.py<br/>★ ZERO LLM — dict lookups against<br/>doc_classes.yaml + rules.yaml +<br/>hague_members.json<br/>→ (context_snippet, disclaimer_required)"]

    BuildMsg["build_answer_messages()<br/>system + context + history + question<br/>+ disclaimer line if conditional"]

    Stream["<b>Stage 5 · Stream answer</b><br/>stream_answer() in stream.py<br/>GPT-4.1 mini stream=True<br/>each token → SSE 'token' event"]

    DoneNormal(("SSE 'done' with<br/>intent, doc_class, language"))

    Start --> Guard --> GuardGate
    GuardGate -->|"is_safe = false"| BlockExit
    GuardGate -->|"is_safe = true"| IntakeGate
    IntakeGate -->|yes| FastPath --> Intake
    IntakeGate -->|no| Rewrite --> Intent --> ScopeGate
    ScopeGate -->|"in_scope = false"| OOSExit
    ScopeGate -->|"in_scope = true"| IntentGate
    IntentGate -->|yes| Intake
    IntentGate -->|no| Retrieve --> BuildMsg --> Stream --> DoneNormal

    Intake --> RunIntake --> ReadyGate
    ReadyGate -->|no| AskMore
    ReadyGate -->|yes| GenRoadmap

    classDef llm fill:#fef7ed,stroke:#E8952E,color:#0b2a35
    classDef python fill:#cfe3e8,stroke:#003444,color:#0b2a35,font-weight:bold
    classDef gate fill:#ffffff,stroke:#084C61,color:#084C61,stroke-dasharray:5 5
    classDef exit fill:#fde9e9,stroke:#ba1a1a,color:#5a0000
    classDef ok fill:#e6f7ec,stroke:#1a6b3c,color:#0b2a35
    classDef io fill:#ffffff,stroke:#70787d

    class Guard,Rewrite,Intent,RunIntake,Stream,GenRoadmap llm
    class Retrieve,BuildMsg,FastPath python
    class GuardGate,IntakeGate,ScopeGate,IntentGate,ReadyGate gate
    class BlockExit,OOSExit exit
    class DoneNormal,AskMore ok
    class Start io
```

The five main stages, for completeness:

1. **Guard** (`guard.py`) - regex blocklist first, then a nano LLM call
   only if the regex said "unsure". Detects prompt injection
   ("ignore previous instructions"), jailbreaks, PII fishing, and
   out-of-domain requests. On a guard hit, the response streams a
   canned refusal in the detected language and the pipeline stops.
2. **Rewriter** (`rewrite.py`) - if history is non-empty AND the message
   contains anaphora markers ("it", "them", "this one"), rewrite the
   query into a standalone question using the last 2 turns as context.
   Nano LLM, structured output via Instructor. On an unrelated question
   the rewriter leaves the message unchanged.
3. **Intent classifier** (`intent.py`) - single nano LLM call returning
   a `ChatIntent{intent, doc_classes, country_code, language, in_scope,
   needs_roadmap_intake}`. Keyword fallbacks in `_DOC_CLASS_KEYWORDS`
   catch classes the LLM misses. A consistency rule forces
   `in_scope=True` whenever the classifier picked a concrete intent.
4. **Retrieval** (`retrieve.py`) - **deterministic dictionary lookups**
   over `doc_classes.yaml`, `rules.yaml`, `hague_members.json`. No
   vector store, no embeddings. Returns a YAML-shaped context snippet
   that goes into the answer prompt, plus a boolean telling the answer
   stage whether to attach the Bundesland disclaimer.
5. **Streaming answer** (`stream.py` + `prompts.py`) - GPT-4.1 mini
   with `stream=True`, tokens forwarded to the browser as SSE `token`
   events. Context is limited to what retrieval pulled - the model
   cannot invent rules. The disclaimer, when applicable, is appended
   deterministically after the token stream ends, not by the model.

**Mid-intake fast path** (`router.py::_was_mid_intake`): when the
last assistant message was asking a roadmap-intake slot question
("Which Bundesland are you targeting?"), the next user message is
routed directly to `intake.py::run_intake(...)` and skips the
rewriter + classifier. This avoids the "B2" answer being mangled into
an intent query. `_looks_like_pivot()` detects when the user has
genuinely changed topic and exits the fast path.

**Roadmap handoff** (`intake.py`): when all slots are filled,
`router.py::_handle_roadmap_intake` calls `roadmap.generate_roadmap(...)`
and `roadmap.summarize_roadmap(...)` inline, and emits a `roadmap_card`
SSE event with the first three steps. The browser turns that into an
inline card inside the chat transcript.

### 4.6 The roadmap generator (`roadmap/`, 6 files, ~587 lines)

Entry: `POST /api/roadmap` -> `roadmap/router.py::create_roadmap` ->
`roadmap/generator.py::generate_roadmap(request: RoadmapRequest)`.

The generator is **pure Python, no LLM**. It composes a `RoadmapResponse`
from a three-layer data model:

1. `config/roadmap/steps.yaml` - the canonical catalogue of every step
   (`antrag`, `cv_signed`, `diploma_certify`, `heimat_fuehrungszeugnis`,
   ...). Each step has `doc_class`, `title`, `description_hint`,
   `estimated_days`, `estimated_cost_eur`, `is_time_limited`,
   `max_age_days`, `requires`, `authority`.
2. `config/roadmap/countries/<iso>.yaml` - country-specific overrides
   (authority names, cost ranges, time ranges, conditional steps).
   Files exist for IR, EG, SY, IN, RS; other countries fall back to the
   generic EU / non-EU-Hague / non-EU-non-Hague template in `templates/`.
3. `config/roadmap/bundeslaender/<code>.yaml` - Bundesland profiles
   (authority address, processing time, ordered list of step IDs with
   per-step `only_if` and `skip_if_have` predicates). Files exist for
   `berlin.yaml`, `nrw.yaml`, `bayern.yaml`; other Bundesländer use the
   generic template.

`generator.py` selects the Bundesland profile (or generic), walks its
step list, merges each step with the country override via
`data.merge_step(...)`, filters by `only_if` (non-EU gating) and
`skip_if_have`, applies EU-citizen pruning, and - if a planned
submission date is provided - computes an **optimal order date** per
time-limited step: `submission_date - max_age_days + _SAFETY_BUFFER_DAYS`.

`roadmap/summarize.py` then makes **one** GPT-4.1 mini call to produce a
short warm intro paragraph in the user's language. If that call fails it
returns `""` and the roadmap still ships (best-effort).

The endpoint is stateless: nothing about the user is stored server-side.
The browser is expected to persist the response to `localStorage` if the
user wants it back.

The three-layer merge and the smart-sequencing gate are the parts most
reviewers miss, so they're worth a diagram:

```mermaid
flowchart LR
    Req(["RoadmapRequest<br/>country_of_training<br/>bundesland<br/>current_german_level<br/>is_eu_citizen<br/>target_submission_date?<br/>already_have[]<br/>language"])

    subgraph Layer1["Layer 1 · canonical catalogue"]
        direction TB
        Steps[("config/roadmap/steps.yaml<br/>~20 step records<br/>• doc_class<br/>• title {en, de}<br/>• description_hint {en, de}<br/>• estimated_days [min, max]<br/>• estimated_cost_eur [min, max]<br/>• is_time_limited<br/>• max_age_days<br/>• requires[ ]<br/>• authority")]
    end

    subgraph Layer2["Layer 2 · country override"]
        direction TB
        Countries[("config/roadmap/countries/<br/>• iran.yaml<br/>• egypt.yaml<br/>• syria.yaml<br/>• india.yaml<br/>• serbia.yaml<br/>+ templates/<br/>   generic_eu.yaml<br/>   generic_non_eu_hague.yaml<br/>   generic_non_eu_non_hague.yaml<br/><br/>overrides: authority name,<br/>cost range, time range,<br/>skip_steps")]
    end

    subgraph Layer3["Layer 3 · Bundesland profile"]
        direction TB
        BL[("config/roadmap/bundeslaender/<br/>• berlin.yaml (LAGeSo)<br/>• nrw.yaml<br/>• bayern.yaml<br/>+ fallback to berlin.yaml<br/>  for 13 other Länder<br/><br/>ordered step list with<br/>per-step only_if / skip_if_have<br/>+ estimated_processing_months<br/>+ notes{en, de}")]
    end

    subgraph Gen["generator.py · pure Python, zero LLM"]
        direction TB
        Pick["Pick Bundesland profile<br/>(or Berlin fallback with<br/>fallback_used = True)"]
        Walk["Walk BL.steps in order"]
        Filter["Applicability gates:<br/>• skip_step_ids (generic_eu)<br/>• only_if = 'non_eu' / 'eu' /<br/>  'non_eu_and_hague'<br/>• skip_if_have + already_have<br/>• b2_cert auto-done if level ≥ B2"]
        Merge["merge_step(step_id, country)<br/>deep-merge override fields"]
        SmartSeq{"is_time_limited<br/>AND max_age_days<br/>AND target_date?"}
        Seq["Smart sequencing<br/>optimal_order_date =<br/>target − max_age_days<br/>+ _SAFETY_BUFFER_DAYS (10)<br/>+ urgency_note text"]
        Assemble["Assemble RoadmapStep<br/>+ accumulate cost / days totals"]
    end

    Intro["summarize_roadmap()<br/>GPT-4.1 mini, temperature 0.3<br/>ONE call, best-effort<br/>failure → empty string"]

    Resp(["RoadmapResponse<br/>steps[ ]<br/>total_cost_eur [min, max]<br/>total_days [min, max]<br/>estimated_processing_months<br/>notes[ ]<br/>fallback_used"])

    Req --> Pick
    Countries --> Pick
    BL --> Pick
    Pick --> Walk
    Steps --> Merge
    Countries --> Merge
    Walk --> Filter
    Filter -->|kept| Merge
    Merge --> SmartSeq
    SmartSeq -->|yes| Seq
    SmartSeq -->|no| Assemble
    Seq --> Assemble
    Assemble --> Resp
    Resp -.->|optional| Intro
    Intro -.->|prepend to notes| Resp

    classDef config fill:#f0f4fd,stroke:#084C61,color:#0b2a35
    classDef python fill:#cfe3e8,stroke:#003444,color:#0b2a35,font-weight:bold
    classDef llm fill:#fef7ed,stroke:#E8952E,color:#0b2a35,stroke-dasharray:5 5
    classDef gate fill:#ffffff,stroke:#084C61,color:#084C61,stroke-dasharray:5 5
    classDef io fill:#ffffff,stroke:#70787d

    class Steps,Countries,BL config
    class Pick,Walk,Filter,Merge,Seq,Assemble python
    class Intro llm
    class SmartSeq gate
    class Req,Resp io
```

What the diagram encodes:

- **The three layers compose in one direction.** Bundesland decides
  *which* steps and *in what order*; country overrides the *values*
  (cost, time, authority name); the canonical catalogue supplies the
  *shape* (title, description, flags). This is strictly
  `bundesland × (country × catalogue)` — country cannot add steps,
  only reshape them.
- **Applicability is a gate, not a join.** `only_if` filters run
  **before** `merge_step()`, so a step that doesn't apply for the
  caller's EU status never gets merged and never shows up in the
  totals.
- **Smart sequencing is conditional.** It only fires when all three
  inputs (`is_time_limited`, `max_age_days`, `target_submission_date`)
  are present. Otherwise the step ships without an `optimal_order_date`.
- **The LLM path is dashed.** Everything structural is pure Python;
  the only model call is the optional one-paragraph intro, and a
  failure there doesn't fail the response.

### 4.7 The submission kit (`submission/`, 7 files, ~957 lines)

Entry: four endpoints under `/api/submission/`:

| Method | Path | Handler | Returns |
|---|---|---|---|
| POST | `/api/submission/anschreiben` | `anschreiben.py::render_anschreiben` | `AnschreibenResponse{html, text, warnings, checklist, disclaimer}` |
| POST | `/api/submission/checklist` | `checklist.py::build_checklist` | `ChecklistResponse{html, items, warnings}` |
| GET  | `/api/submission/antrag/available?bundesland=BE` | `router.py::antrag_available` | `AntragAvailabilityResponse{available, form_path, fallback_url}` |
| POST | `/api/submission/antrag` | `form_filler.py::fill_antrag` | Raw `application/pdf` bytes (filled PDF) |

**Zero LLM** anywhere in this package (the module docstring is explicit:
*"NO LLM CALLS. Every sentence is drawn from the YAML templates..."*).
This is a deliberate choice - an AI-generated legal letter risks
hallucinating a clause or statute reference, and the downside outweighs
the upside.

- The Anschreiben is rendered from `config/submission/anschreiben/_base.yaml`
  merged with `config/submission/anschreiben/<bundesland>.yaml` (files for
  `bayern`, `berlin`, `bw`, `nrw`). Placeholders like `{{applicant_full_name}}`
  are substituted via a regex; lines where every placeholder resolves to empty
  are suppressed.
- The Antrag PDF filler uses `pypdf` to write values into the AcroForm
  fields of official government PDFs in `config/submission/forms/`
  (`antrag_berlin.pdf` has 21 fields, `antrag_bw.pdf` has 55). Each
  Bundesland has a hand-curated field-map dictionary in `form_filler.py`
  because the field names are German and inconsistent across authorities.
- The checklist is built deterministically from the 18-class label table
  in `checklist.py::_DOC_LABELS` (DE + EN) and authority addresses.

All five endpoints, the three template/config sources, and the
zero-LLM boundary are visible in one diagram:

```mermaid
flowchart TD
    App(["ApplicantData<br/>from /submission.html form<br/>first_names, last_name,<br/>date_of_birth, place_of_birth,<br/>nationality, address,<br/>country_of_training,<br/>bundesland, is_eu_citizen,<br/>aktenzeichen, enclosures[ ],<br/>language"])

    subgraph API["/api/submission/*"]
        direction TB
        E1["POST /anschreiben"]
        E2["POST /checklist"]
        E3["GET /antrag/available?bundesland=BE"]
        E4["POST /antrag"]
        E5["POST /antrag/preview"]
    end

    subgraph Ans["anschreiben.py · ZERO LLM"]
        direction TB
        LoadBase[("_base.yaml<br/>shared skeleton:<br/>subject_de/en<br/>greeting_de/en<br/>body_de/en paragraphs<br/>closing_de/en<br/>review_checklist<br/>disclaimer_de/en<br/>country_names_de<br/>gender_titles")]
        LoadBL[("berlin.yaml / bw.yaml /<br/>nrw.yaml / bayern.yaml<br/>per-Bundesland overrides")]
        DeepMerge["deep_merge(base, bl)"]
        PlaceRe["regex {{placeholder}}<br/>substitution"]
        Suppress["_all_placeholders_empty()<br/>drop lines where every<br/>placeholder is empty<br/>(prevents 'Ihr Zeichen:' blanks)"]
    end

    subgraph Chk["checklist.py · ZERO LLM"]
        direction TB
        Labels[("_DOC_LABELS table<br/>18 classes × {de, en}")]
        AddrY[("addresses.yaml<br/>authority postal addresses<br/>for BE, NW, BY, BW +<br/>fallback template")]
        BuildChk["Build numbered envelope list<br/>+ per-class certified/apostille/<br/>translation hints"]
    end

    subgraph Form["form_filler.py · ZERO LLM"]
        direction TB
        Forms[("config/submission/forms/<br/>antrag_berlin.pdf · 21 fields<br/>antrag_bw.pdf     · 55 fields")]
        FMBE[("FIELD_MAP_BE<br/>German field name →<br/>ApplicantData key<br/>hand-curated")]
        FMBW[("FIELD_MAP_BW<br/>German field name →<br/>ApplicantData key<br/>hand-curated")]
        PyPDF["pypdf.PdfReader<br/>update_page_form_field_values<br/>write to BytesIO"]
        Probe["reader.get_fields()<br/>return field_count"]
    end

    O1(["AnschreibenResponse<br/>{ html, text,<br/>warnings, review_checklist,<br/>disclaimer }"])
    O2(["ChecklistResponse<br/>{ html, items[ ],<br/>warnings }"])
    O3(["AntragAvailabilityResponse<br/>{ form_available,<br/>field_count, fallback_url? }"])
    O4(["Response<br/>application/pdf bytes<br/>Content-Disposition attachment"])
    O5(["{ bundesland, form_available,<br/>values[ { field, value,<br/>source }, ... ] }"])

    App --> E1 --> Ans
    App --> E2 --> Chk
    E3 --> Form
    App --> E4 --> Form
    App --> E5 --> Form

    LoadBase --> DeepMerge
    LoadBL --> DeepMerge
    DeepMerge --> PlaceRe --> Suppress --> O1

    Labels --> BuildChk
    AddrY --> BuildChk
    BuildChk --> O2

    Forms --> Probe --> O3
    FMBE --> PyPDF
    FMBW --> PyPDF
    Forms --> PyPDF --> O4
    FMBE -.->|dry run| O5
    FMBW -.->|dry run| O5

    classDef endpoint fill:#fef7ed,stroke:#E8952E,color:#0b2a35
    classDef zero fill:#cfe3e8,stroke:#003444,color:#0b2a35,font-weight:bold
    classDef config fill:#f0f4fd,stroke:#084C61
    classDef io fill:#ffffff,stroke:#70787d

    class E1,E2,E3,E4,E5 endpoint
    class DeepMerge,PlaceRe,Suppress,BuildChk,PyPDF,Probe zero
    class LoadBase,LoadBL,Labels,AddrY,Forms,FMBE,FMBW config
    class App,O1,O2,O3,O4,O5 io
```

What the diagram encodes:

- **Every box in the three subgraphs is zero-LLM.** The whole package
  has no `openai`/`instructor` import — the module docstring asserts
  this and the diagram proves it structurally.
- **The five endpoints are not symmetric.** Four read-write
  (`anschreiben`, `checklist`, `antrag`, `antrag/preview`) consume the
  full `ApplicantData`. One read-only (`antrag/available`) only
  needs a Bundesland code — it probes the form file and reports field
  count without filling anything.
- **`antrag/preview` is a dry-run of `antrag`.** Same field-map lookup,
  same data flow, but returns the `(field, value, source)` triples
  instead of a PDF. Used by the frontend to render a read-only preview
  before the user commits to the download.
- **`_base.yaml + <bundesland>.yaml` is a deep merge**, not a simple
  overwrite — the per-Bundesland file can shadow individual keys inside
  a nested structure (like `gender_titles.de.female`) without
  replacing the whole block.

### 4.8 Shared schemas (`schemas/`, 4 files, ~543 lines)

- `base.py` - the public types that cross the API boundary:
  - `DocClass` (19-value enum - 18 classes + `UNKNOWN`)
  - `IssueCode` (enum of 19 issue codes)
  - `IssueSeverity` (`ERROR | WARNING | INFO`)
  - `RuleType`, `RuleStatus` (`PASS | FAIL | CONDITIONAL`)
  - `TrafficLight` (`GREEN | YELLOW | RED`)
  - `FormalFlags`, `RuleCompliance`, `Issue`, `DocumentMetadata`
  - `ClassificationResult`, `DocumentResult`, `BundleResult`
- `extraction.py` - 18 class-specific field schemas plus `GenericFields`.
  Keyed by `EXTRACTION_SCHEMA_MAP: dict[DocClass, type[BaseModel]]` for
  `extract.py` to look up at dispatch time.
- `pipeline_state.py` - `PipelineState`, the mutable container every
  pipeline stage receives. Holds raw bytes, page images, extracted text,
  detected language, classification, extraction, formal flags, rule
  compliance, issues, tips, and the final `DocumentResult`. Has a
  `to_document_result()` method that projects the public subset.
- `api_models.py` - HTTP-layer wrappers: `UploadRequest/Response`,
  `ProcessRequest/Response`, `StatusResponse`, `BundleResponse`,
  `HealthResponse`.

### 4.9 LLM wrapper (`llm/`, 2 files, ~143 lines)

- `client.py` - singleton `AsyncOpenAI` + `instructor.from_openai(...)`
  wrapping, exposed as `structured_completion(model, response_model,
  messages, temperature, max_tokens, max_retries)` and `raw_completion(...)`.
  The Instructor mode is `JSON_SCHEMA` - structured outputs are enforced
  via JSON Schema, not function-calling. Images are base64-encoded PNG
  via a small `build_vision_message(...)` helper.
- `model_registry.py` - loads `config/models.yaml` and returns a
  `ModelConfig{provider, model, temperature, max_tokens,
  timeout_seconds}` per task. Every LLM call in the code goes
  `get_model("<task>")` -> `structured_completion(cfg.model, ...)`.

**All LLM calls are OpenAI.** There is no Gemini path (the
`gemini_api_key` setting is declared but unread anywhere). There is no
local inference (Ollama, llama.cpp, etc.). If OpenAI is unreachable the
pipeline fails; there is no fallback by design (see §9).

### 4.10 Utilities (`utils/`, 5 files, ~375 lines)

- `dates.py` - parses dates in German, English, and ISO formats; computes
  `age_days` against `REFERENCE_DATE`; `is_expired_max_age(...)` for
  90-day/3-year rules.
- `language.py` - thin wrapper over `fast-langdetect`'s fastText lid218e
  model returning an ISO 639-1 code. `needs_translation(code)` returns
  `True` for anything that is not `de` or `en`.
- `names.py` - `check_name_match(a, b)` combines rapidfuzz
  `token_set_ratio` with `metaphone.doublemetaphone` for phonetic matches.
- `preprocessing.py` - OpenCV deskew + adaptive threshold + denoise.
- `apostille.py` - membership test against `hague_members.json`.

## 5. Primary frontend: `frontend/`

The primary UI is a **vanilla HTML / CSS / JavaScript** site served by a
hand-rolled Node HTTP server. It uses **Tailwind CSS via CDN** with a
shared config in `public/tailwind-config.js` plus Google Fonts (Manrope
+ Inter + Noto Naskh Arabic) and Material Symbols.

### 5.1 The Node server (`frontend/server.js`, 517 lines)

Uses the stdlib `http` module (no Express, no Koa). Handles its own
MIME types in `sendFile()`. A `busboy` dependency parses multipart
uploads. Key responsibilities:

- Static file serving from `public/`, with three route aliases at the
  top of the request handler:
  ```js
  const routeAliases = {
    "/":     "landing.html",
    "/app":  "index.html",
    "/app/": "index.html",
  };
  ```
  All other paths fall through to the filesystem, guarded by a
  `staticFilePath.startsWith(PUBLIC_DIR)` check that prevents path
  traversal.
- Backend proxies:
  - `GET  /api/document-categories` -> from `frontend/lib/document-categories.js` (local table)
  - `GET  /api/files`, `GET /api/file?path=...` - a legacy JSON-browser feature used by the dev to inspect `output/`
  - `POST /api/process-document` - receives a multipart upload, calls `assessDocument(...)` from `frontend/lib/ocr-client.js`, which in turn makes **three HTTP calls** to the FastAPI backend: `/api/upload`, `/api/process/{job_id}`, `/api/status/{job_id}`. The browser sees a single POST.
  - `POST /api/submission/anschreiben` | `checklist` | `antrag/preview` - JSON passthrough
  - `POST /api/submission/antrag` - binary PDF passthrough
  - `GET  /api/submission/antrag/available`
  - `POST /api/roadmap` - JSON passthrough to FastAPI
  - `POST /api/chat` - SSE passthrough (see `lib/chat-client.js` - reads the
    backend's `ReadableStream` and pipes chunks straight to the browser
    without interpreting them)

`process.env.BACKEND_API_BASE` controls where the proxy points
(default `http://127.0.0.1:8000`). `process.env.ALLOW_BACKEND_FALLBACK=true`
enables the fallback assessment when the backend is down - useful for UI
demos without a running backend.

### 5.2 Pages (`frontend/public/`, 4 HTML files)

| Route | File | Lines | What it shows |
|---|---|---|---|
| `/` | `landing.html` | 923 | 10-section marketing landing (emotional hero with inline passport+diploma+teal-stamp SVG, pain strip, three mindset shifts, 10-node journey timeline, 6 capability cards, Arabic/German/English sample exchange with RTL rendering, 18-class pill cloud, DSGVO privacy panel, CTA banner + footer) |
| `/app` | `index.html` | 541 | Document-review workspace: left sidebar with Upload-New tab, document-category select, drag-and-drop zone, primary CTA, status strip, assessment-attempts selector, review actions. Right main: hero card with accent line + filename + score ring, summary chip row, 5-panel bento grid (Issues, Rule Compliance, Metadata, Formal Flags, Tips), Expert Recommendation banner, footer |
| `/roadmap.html` | `roadmap.html` | 312 | Two-row form (country+Bundesland, German level+EU+date+language), documents-you-already-have pill checklist, generate button. Result card with Edit inputs / Export as PDF actions, notes block, summary row, step list, footer |
| `/submission.html` | `submission.html` | 487 | Three fieldsets (identity, contact, application details, enclosures), Generate Kit CTA. Result section: Antrag Part A block, Anschreiben Part B block (split editor+preview, checklist, disclaimer), Envelope checklist block |

Each page loads the same shared head assets:

```
<link> Google Fonts (Manrope, Inter, Material Symbols, optionally Noto Naskh Arabic)
<script> https://cdn.tailwindcss.com?plugins=forms,container-queries
<script> tailwind-config.js           - MD3 -> --g2g-* token bridge
<link>   styles.css                   - legacy tokens + core widgets (1,512 lines)
<link>   app-head.css                 - cross-page plumbing (skip-link, focus-visible,
                                          scrollbar, prefers-reduced-motion, typography)
<link>   chat.css                     - chat bubble + panel (shared on every page)
<link>   radar.css                    - radar bubble + panel (shared on every page)
<link>   [page].css                   - page-specific styles
```

### 5.3 Page JS modules (`frontend/public/`, 6 files)

| File | Lines | Loaded on | Purpose |
|---|---|---|---|
| `app.js` | 1,384 | `index.html` | The document-review SPA controller. Renders categories, handles upload, polls status, normalises the backend `DocumentResult`, fills the summary grid and the 5 panels, computes the status chips, shows the Expert Recommendation banner. Also persists per-doc state to `localStorage`. |
| `roadmap.js` | 501 | `roadmap.html` | Form controller. Serialises the form into a `RoadmapRequest`, POSTs to `/api/roadmap`, renders the result card, handles Export-as-PDF via `window.print()`, owns the already-have pill list. |
| `submission.js` | 572 | `submission.html` | Form controller. Serialises to `AnschreibenRequest/ChecklistRequest`, renders the two-column editor+preview, gates Download buttons on the review checklist, handles the Antrag PDF binary download. |
| `chat.js` | 521 | every page | Builds the floating `chat-bubble` + panel on DOMContentLoaded. POSTs to `/api/chat` with streaming body, parses SSE events (`status`, `token`, `metadata`, `roadmap_card`, `done`), renders assistant bubbles progressively. Keeps the last 10 user + 10 assistant messages in memory. |
| `radar.js` | 458 | every page | Expiry radar FAB (bottom-left). Reads time-limited documents from `localStorage`, computes days-until-expiry against `reference_date`, displays urgency-tiered rows. No network calls. |
| `motion.js` | 214 | every page (ES module) | Loads Motion One from JSDelivr as a dynamic import. Applies spring hovers, staggered scroll-reveals, scroll-linked nav shrink, FAB tap physics. Respects `prefers-reduced-motion`. |

### 5.4 Shared Tailwind + CSS

`public/tailwind-config.js` extends the Tailwind CDN theme with
Material Design 3 tokens (`primary`, `surface-container-lowest`,
`outline-variant`, `on-surface-variant`, ...) and maps them to the
existing `--g2g-blue / --g2g-yellow` palette declared in `styles.css`.
This means a Stitch-style `class="bg-primary text-on-surface"` and a
legacy `style="background: var(--g2g-blue)"` resolve to the same colour.

`public/styles.css` holds the original design-token `:root` + `[data-theme="dark"]`
block, the score-ring widget, the panel and summary-card styles, the
expert banner, status chips, and 20+ document-class-specific grid
templates (`.panels-grid.template-01_Antrag_Approbation`, ...) that
`app.js` activates at render time.

## 6. Configuration (`config/`)

All behaviour that can change without a code edit lives here.

| File | Consumer | Purpose |
|---|---|---|
| `models.yaml` | `llm/model_registry.py` | One block per task: `classify`, `extract`, `ocr`, `formal_flags_vision`, `tips`, `chat_intent`, `chat_guard`, `chat_rewriter`, `chat_intake`, `chat_answer`, `roadmap_summary`. Each block specifies `provider`, `model`, `temperature`, `max_tokens`, `timeout_seconds`. Every LLM call in the codebase is routed through here. |
| `doc_classes.yaml` | `pipeline/formal_flags.py`, `chat/retrieve.py` | 18 blocks, one per `DocClass`. Each declares `requires_original_signature`, `requires_certified_copy`, `requires_apostille`, `max_age_days`, `required_fields`, `ocr_signals`, `applicable_flags`. |
| `rules.yaml` | `pipeline/rules.py` | Per-class `applicable_rules`, each with `rule`, `severity`, and optional `bundesland_conditional`. |
| `hague_members.json` | `utils/apostille.py` | Apostille member-state codes (ISO 3166 alpha-2). |
| `document_schemas.json` | served to frontend | Client-facing description of each class's extraction schema. |
| `roadmap/steps.yaml` | `roadmap/data.py` | Canonical step catalogue. |
| `roadmap/countries/<CC>.yaml` | `roadmap/data.py::country_profile` | Country-level overrides (cost, time, authority names). |
| `roadmap/bundeslaender/<BL>.yaml` | `roadmap/data.py::bundesland_profile` | Per-Bundesland ordered step list with `only_if` / `skip_if_have`. |
| `roadmap/templates/*.yaml` | `roadmap/data.py` | Fallback when no country file exists - generic EU / non-EU Hague / non-EU non-Hague. |
| `submission/addresses.yaml` | `submission/templates.py` | Authority postal addresses for BE, NW, BY, BW + fallback. |
| `submission/forms/antrag_*.pdf` | `submission/form_filler.py` | Official fillable Antrag PDFs. |
| `submission/anschreiben/_base.yaml` + `<bundesland>.yaml` | `submission/anschreiben.py` | Cover-letter templates (subject / greeting / body / closing / review checklist / disclaimer), DE + EN. |

All YAML/JSON loaders in `backend/app/config.py` are `@lru_cache`'d, so
a process restart is the upgrade mechanism for config changes.

## 7. Evaluation (`eval/`)

Two scripts + ground-truth fixtures:

- `eval/score.py` - per-document scoring against the hackathon rubric
  (3 pts exact classification / 1 pt sibling, 1 pt/flag capped at 3,
  F1 x 3 on issues, 1 pt tip quality). Sibling pairs are hard-coded:
  `EU_FUEHRUNGSZEUGNIS <-> HEIMAT_FUEHRUNGSZEUGNIS`, `B2_CERT <-> FSP_CERT`,
  `DIPLOMA <-> PROMOTIONSURKUNDE`.
- `eval/validate_output.py` - JSON schema + disqualifier checks
  (invalid `doc_class`, missing required fields, invalid severity or
  rule status).
- `eval/ground_truth/*.ground_truth.json` - reference outputs for 7
  curated test documents (4 defective + 3 wild edge cases).
- `eval/chat_tests/` - separate harness for the chat pipeline:
  `run_chat_tests.py` plus `test_cases.json` and the most recent
  `results.json` / `results.md`.

Scoring is run from the project root:

```bash
python eval/score.py <pred_dir> eval/ground_truth
```

## 8. Invariants and non-goals

These are hard constraints baked into the design. Violating them should
be a code-review-blocking concern:

- **30-second SLA per document.** Enforced by the orchestrator's upper
  budget; exceeding it is a hackathon disqualifier.
- **Reference date is always 2026-04-16.** Injected at the orchestrator,
  never read from `datetime.now()`. All age and expiry calculations use it.
- **OpenAI only.** No Gemini, no Anthropic, no local models. The
  `gemini_api_key` field in `Settings` is vestigial.
- **`AMBIGUOUS` is not a valid `DocClass`.** Classifier prompts are
  instructed to pick one of the 19 enum values (or `UNKNOWN`), never
  invent a new one. Instructor's JSON Schema mode enforces this.
- **Rules engine is pure Python.** No LLM makes a compliance decision,
  calculates a date, or evaluates a conditional. This is why the rule
  stage passes every test with zero non-determinism.
- **Submission Anschreiben is template-only.** No LLM. Every legal
  sentence is human-written; placeholders only.

## 9. Data flow for a document review (end-to-end)

The document-review flow is a one-POST-in, one-response-out transaction
from the browser's perspective — but the Node server in between fans it
out into three HTTP calls to FastAPI, and FastAPI fans each of those into
up to four LLM calls. The sequence diagram below shows the actual order
and ownership of every call.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser<br/>(index.html + app.js)
    participant N as Node :3000<br/>(frontend/server.js<br/>lib/ocr-client.js)
    participant F as FastAPI :8000<br/>(backend/app)
    participant S as Filesystem<br/>(backend/storage/)
    participant O as OpenAI API

    U->>B: drop file into a typed slot
    B->>N: POST /api/process-document<br/>multipart: file + categoryCode

    rect rgba(207, 227, 232, 0.45)
        Note over N,S: Call 1 of 3 · upload
        N->>F: POST /api/upload<br/>multipart: file + slot_class
        F->>S: mkdir backend/storage/{job_id}/
        F->>S: write original file bytes
        F->>S: write {doc_id}.meta.json<br/>{ doc_id, file_name, slot_class,<br/>  bundesland_hint, status: 'uploaded' }
        F-->>N: UploadResponse { job_id, doc_id }
    end

    rect rgba(254, 247, 237, 0.55)
        Note over N,O: Call 2 of 3 · process  (up to 4 LLM calls)
        N->>F: POST /api/process/{job_id}
        Note over F: orchestrator.process_document()
        F->>F: ingest → normalize
        alt no embedded text
            F->>O: GPT-4.1 mini (vision) OCR
            O-->>F: raw text per page
        else embedded text
            F->>F: skip OCR
        end
        F->>F: fast-langdetect → state.detected_language
        alt slot_class given
            F->>F: skip classify<br/>(set DocClass, confidence=1.0)
        else slot_class missing
            F->>O: GPT-4.1 nano classify<br/>(DocClass enum, JSON-Schema)
            O-->>F: { doc_class, confidence }
        end
        F->>O: GPT-4.1 mini extract<br/>(class-specific Pydantic schema)
        O-->>F: structured fields
        F->>O: GPT-4.1 mini vision<br/>(has_signature / has_official_stamp)
        O-->>F: { has_signature, has_official_stamp }
        F->>F: rules + issues (pure Python)
        F->>O: GPT-4.1 mini tips (German, temp=0.3)
        O-->>F: up to 3 tips
        F->>F: aggregate traffic light
        F->>S: write {doc_id}.result.json
        F->>S: update meta.status = 'completed'
        F-->>N: ProcessResponse { status: 'completed' }
    end

    rect rgba(207, 227, 232, 0.45)
        Note over N,S: Call 3 of 3 · status read
        N->>F: GET /api/status/{job_id}
        F->>S: read all *.meta.json + *.result.json
        F-->>N: StatusResponse { status, documents[ ], error? }
    end

    N->>N: pick DocumentResult<br/>whose doc_class == categoryCode
    N-->>B: 200 OK + merged payload

    B->>B: renderResult()<br/>• score ring (teal / amber / red)<br/>• summary grid (category, lang, risk)<br/>• 5-panel bento<br/>• status chips<br/>• Expert Recommendation<br/>• persist to localStorage
```

Bundle cross-doc (`GET /api/bundle/{job_id}`) is a second, separate
round-trip. It reads every `*.result.json` already in the job folder and
runs `pipeline/cross_doc.run_cross_doc(documents)` — name consistency via
rapidfuzz + Double Metaphone, date-order checks, and bundle completeness
against the 18 required classes. The primary UI reviews one document at
a time today, so this endpoint is ready but not driven end-to-end yet.

## 10. Data flow for a chat message

The chat path has the same Browser → Node → FastAPI topology, but the
bytes flow the other direction — the backend emits a stream of SSE
events, and the Node layer pipes them through without parsing. Every
chat request traverses one of three macro-branches: **guard-refusal**,
**roadmap-intake**, or **normal retrieve-and-answer**. The sequence
diagram below shows all three.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser<br/>(chat.js)
    participant N as Node :3000<br/>(lib/chat-client.js<br/>SSE passthrough)
    participant F as FastAPI :8000<br/>(chat/router.py)
    participant C as config/ files<br/>(read-only)
    participant O as OpenAI API

    U->>B: type message, hit Enter
    B->>N: POST /api/chat<br/>Accept: text/event-stream<br/>{ message, history }
    N->>F: POST /api/chat (passthrough)

    alt guard hit  (prompt injection / out-of-domain)
        Note over F,O: Stage 1 always runs first
        F->>F: SSE 'status' phase=screening
        F->>O: run_guard() → GPT-4.1 nano<br/>(only if regex inconclusive)
        O-->>F: { is_safe: false, reason }
        F-->>N: SSE 'token' × N  (canned refusal<br/>in detected language)
        F-->>N: SSE 'done' intent='blocked_by_guard'
        N-->>B: (stream closes)

    else mid-intake fast path  OR  intent='roadmap_intake'
        Note over F,O: Fast path skips rewriter + classifier
        F->>F: _was_mid_intake(history) && !pivot?
        F->>F: SSE 'status' phase=intake
        F->>O: run_intake() → GPT-4.1 mini slot-filler
        O-->>F: IntakeDecision{ slots, next_message,<br/>  ready_to_generate, language }
        alt all slots filled
            F->>C: generate_roadmap(slots)<br/>summarize_roadmap() (optional)
            C-->>F: RoadmapResponse
            F-->>N: SSE 'roadmap_ready'<br/>{ roadmap, intake, language }
            F-->>N: SSE 'token' × N  (confirmation)
            F-->>N: SSE 'done' ready_to_generate=true
            B->>B: render inline roadmap card +<br/>'Open full roadmap' CTA +<br/>persist to localStorage
        else slots incomplete
            F-->>N: SSE 'token' × N  (next intake question)
            F-->>N: SSE 'done' ready_to_generate=false<br/>+ current slots dict
        end

    else normal retrieve + answer
        F->>F: SSE 'status' phase=screening
        F->>O: run_guard() → GPT-4.1 nano
        O-->>F: is_safe: true
        opt history + anaphora
            F->>O: rewrite_query() → GPT-4.1 nano
            O-->>F: rewritten message
        end
        F->>F: SSE 'status' phase=classifying
        F->>O: classify_intent() → GPT-4.1 nano<br/>(Instructor, JSON-Schema)
        O-->>F: ChatIntent{ intent, doc_classes,<br/>country_code, language, in_scope }
        opt not in_scope
            F-->>N: SSE 'token' × N  (out-of-scope refusal)
            F-->>N: SSE 'done' intent='out_of_scope'
        end
        F->>F: SSE 'status' phase=retrieving
        F->>C: retrieve_for_intent(intent)<br/>dict lookups, ZERO LLM
        C-->>F: (context_snippet, disclaimer_required)
        F->>F: build_answer_messages()<br/>system + context + history + question
        F->>F: SSE 'status' phase=answering
        F->>O: stream_answer() → GPT-4.1 mini stream=True
        loop per token chunk
            O-->>F: delta token
            F-->>N: SSE 'token' { content }
            N-->>B: (bytes through)
            B->>B: append to assistant bubble
        end
        F-->>N: SSE 'done' intent, doc_class, language
    end
    N-->>B: stream closes
```

SSE event vocabulary emitted by `_sse_event(...)` in `chat/router.py`:

- `status` — stage name the backend is entering (`screening`, `classifying`,
  `retrieving`, `answering`, `intake`, `generating_roadmap`)
- `token` — single chunk of assistant text
- `roadmap_ready` — full `RoadmapResponse` payload when chat intake fills
  all slots; the browser renders an inline roadmap card from this
- `error` — terminal error during streaming (extremely rare; guard /
  rewriter / retriever all fail open)
- `done` — final event with summary metadata; lets the browser flush and
  close the stream

## 11. Deployment shape (today)

Local-only. Two processes:

1. `cd backend && uvicorn app.main:app --reload` - backend at 8000
2. `cd frontend && npm start` - primary UI at 3000

Storage is the backend's local filesystem. The `.env` file at project
root is read by `pydantic-settings`. There are no Docker files, no CI,
no cloud deploy configuration. Authentication is not implemented on
any service.

## 12. Where to change what

A maintenance cheat sheet for the most common edits:

| If you want to... | Edit this | Then |
|---|---|---|
| Swap a model (e.g. classify to gpt-5-nano) | `config/models.yaml` | Restart backend |
| Add a new rule | `config/rules.yaml` + `pipeline/rules.py` if the rule type is new | Add eval fixture |
| Add a new document class | `schemas/base.py::DocClass` + `schemas/extraction.py` + `doc_classes.yaml` + `rules.yaml` + `chat/intent.py::_DOC_CLASS_KEYWORDS` + `chat/retrieve.py::DOC_CLASS_LABELS` + `submission/checklist.py::_DOC_LABELS` | Run eval |
| Add a new roadmap step | `config/roadmap/steps.yaml` + reference the id from each `bundeslaender/*.yaml` that should include it | - |
| Change Bundesland authority address | `config/submission/addresses.yaml` | - |
| Change the Anschreiben text | `config/submission/anschreiben/_base.yaml` or the specific Bundesland file | - |
| Add a new UI page on the primary frontend | New `public/<name>.html`, new page-specific `<name>.css` + `<name>.js`, nav links | Reload |
| Add a new backend route | New file under `api/` or a new package, register in `main.py` | Restart backend |
| Adjust the hero score ring | `public/styles.css` `.score-ring` + `app.js` score-tone logic | Reload |

## 13. Known gaps

These are true as of this document's writing. Each is something you
will notice if you look for it.

- The FastAPI backend writes job output to local disk only. There is no
  database, no indexing, no retention policy.
- There is no authentication on any service. All endpoints accept any
  caller.
- `POST /api/process/{job_id}` is synchronous. The user sees a spinner
  for the full duration (typically 10-25 s, up to the 30 s SLA).
- The primary frontend stores uploaded results in a per-process Node
  `Map` for the save-to-database stub. A server restart erases them.
- The `save-to-database` stub forwards to an external URL if configured
  via env, but that integration has not been tested against a real
  case-management system.
- The `gemini_api_key` setting is a historical leftover that still
  compiles cleanly but is not on the active path.
