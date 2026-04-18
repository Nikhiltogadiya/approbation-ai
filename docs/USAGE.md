# KI-Check Usage Guide

## Prerequisites

- Python 3.12+
- Node.js 18+ (for frontend)
- OpenAI API key with access to GPT-4.1 nano and GPT-4.1 mini

## Setup

### Prerequisites Setup (Windows, Mac, Ubuntu)

**Python 3.12+**:
- **Windows**: Download from [python.org](https://www.python.org/downloads/) and check "Add Python to PATH" during installation
- **Mac**: `brew install python@3.12` (requires [Homebrew](https://brew.sh))
- **Ubuntu**: `sudo apt-get install python3.12 python3.12-venv python3-pip`

**Node.js 18+**:
- **Windows**: Download from [nodejs.org](https://nodejs.org/) or `winget install OpenJS.NodeJS`
- **Mac**: `brew install node`
- **Ubuntu**: `sudo apt-get install nodejs npm`

**OpenAI API Key**: Sign up at [platform.openai.com](https://platform.openai.com/) and generate an API key

### Backend

**Create and activate a virtual environment** (recommended):

**Linux/Mac**:
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
```

**Windows (PowerShell)**:
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

**Windows (cmd.exe)**:
```cmd
cd backend
python -m venv venv
venv\Scripts\activate.bat
pip install -e ".[dev]"
```

Or skip venv and install directly:

```bash
cd backend
pip install -e ".[dev]"
```

Create your environment file:

**Linux/Mac**:
```bash
cp ../.env.example ../.env
```

**Windows (PowerShell)**:
```powershell
Copy-Item ..\.env.example ..\.env
```

**Windows (cmd.exe)**:
```cmd
copy ..\env.example ..\env
```

Edit `.env` and replace `[OPENAI_API_KEY]` with your real key:

```
OPENAI_API_KEY=sk-proj-<your-actual-api-key>
```

### Frontend

```bash
cd frontend
npm install
```

## How It Works: Slot-Based Pipeline

The system has **18 upload slots**, one per document type. When a user uploads a PDF to a specific slot (e.g., the PASSPORT slot), that slot **defines the document class** -the LLM does not classify it. This means:

- Each slot runs its own tailored pipeline (extraction fields, rules, flags, defect checks)
- No classification API call is wasted -the slot IS the class (confidence = 1.0)
- If a wrong document is uploaded to a slot, the system detects `WRONG_DOC_CLASS`

The 18 slots and their schemas are defined in `config/document_schemas.json`.

## Option A: Process a Single Document (CLI)

**Note**: Replace `python` with `python3` on Mac/Linux if `python` is not available.

### With a known slot (recommended -saves 1 API call)

```bash
cd backend
python -c "
import asyncio, json
from app.pipeline.orchestrator import process_document
from app.schemas.base import DocClass

result = asyncio.run(process_document(
    file_path='path/to/your/document.pdf',
    slot_class=DocClass.GOOD_STANDING,   # UI slot determines class
    bundesland_hint='NRW',               # optional
    reference_date='2026-04-16',         # fixed for hackathon
))
print(json.dumps(result.model_dump(), indent=2, ensure_ascii=False))
"
```

### Without a slot (LLM classifies automatically)

```bash
cd backend
python -c "
import asyncio, json
from app.pipeline.orchestrator import process_document

result = asyncio.run(process_document(
    file_path='path/to/your/document.pdf',
    bundesland_hint='NRW',
    reference_date='2026-04-16',
))
print(json.dumps(result.model_dump(), indent=2, ensure_ascii=False))
"
```

### Parameters

| Parameter         | Required | Description                                                                                                                  |
| ----------------- | -------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `file_path`       | Yes      | Path to PDF, DOCX, PNG, or JPG file                                                                                          |
| `slot_class`      | No       | The UI slot (e.g., `DocClass.PASSPORT`). When provided, skips LLM classification. When omitted, LLM classifies the document. |
| `bundesland_hint` | No       | Two-letter state code. Without it, state-dependent rules return `conditional`                                                |
| `reference_date`  | No       | Defaults to `2026-04-16`. All age calculations use this date                                                                 |

### Supported Bundesland Codes

`BW` (Baden-Württemberg), `BY` (Bayern), `BE` (Berlin), `BB` (Brandenburg), `HB` (Bremen), `HH` (Hamburg), `HE` (Hessen), `MV` (Mecklenburg-Vorpommern), `NI` (Niedersachsen), `NW` (Nordrhein-Westfalen), `RP` (Rheinland-Pfalz), `SL` (Saarland), `SN` (Sachsen), `ST` (Sachsen-Anhalt), `SH` (Schleswig-Holstein), `TH` (Thüringen)

## Option B: Web UI (Frontend + Backend)

### Start both servers

```bash
# Terminal 1: Start the FastAPI backend
cd backend
uvicorn app.main:app --reload --port 8000

# Terminal 2: Start the Node.js frontend
cd frontend
npm start
```

Open `http://localhost:3000` in your browser. The frontend serves the upload UI and proxies API calls to the backend at `:8000`.

### Using the web UI

1. Select a document category from the dropdown (e.g., "Passport")
2. Choose a PDF, PNG, or JPG file (max 15MB)
3. Click "Upload & Assess"
4. Wait for the assessment (3-45 seconds depending on document type)
5. Review the score, issues, formal flags, and tips in the results panel
6. Use the "Attempts" dropdown to compare multiple uploads of the same document

The backend's Swagger UI is also available at `http://localhost:8000/docs` for direct API access.

## Option C: REST API (curl)

**Platform note**: 
- **Linux/Mac**: curl is pre-installed
- **Windows 10+**: curl is available in PowerShell by default (Windows 7/8: use [Git Bash](https://git-scm.com/download/win) or [WSL](https://learn.microsoft.com/en-us/windows/wsl/))
- **Swagger UI**: Easier than curl - open `http://localhost:8000/docs` in your browser instead

### Start the backend

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000/docs` for the interactive Swagger UI.

### Multi-Document Upload Flow (Slot-Based)

This is the typical flow: upload documents one by one into their designated slots, then submit all at once.

#### Step 1: Upload documents to slots (one by one)

```bash
# Upload passport to PASSPORT slot
curl -X POST http://localhost:8000/api/upload \
  -F "file=@passport.pdf" \
  -F "slot_class=PASSPORT" \
  -F "bundesland_hint=NRW"
# Response: {"job_id": "a1b2c3d4", "doc_id": "e5f6g7h8", ...}

# Upload CV to CV_SIGNED slot (same job_id folder)
curl -X POST http://localhost:8000/api/upload \
  -F "file=@lebenslauf.pdf" \
  -F "slot_class=CV_SIGNED" \
  -F "bundesland_hint=NRW"

# Upload diploma to DIPLOMA slot
curl -X POST http://localhost:8000/api/upload \
  -F "file=@diploma.pdf" \
  -F "slot_class=DIPLOMA" \
  -F "bundesland_hint=NRW"

# ... repeat for all document slots needed
```

Each upload saves the file into the same `job_id` folder. The `slot_class` tells the system which pipeline to use.

#### Step 2: Submit -process all documents

```bash
curl -X POST http://localhost:8000/api/process/a1b2c3d4 \
  -H "Content-Type: application/json" \
  -d '{"reference_date": "2026-04-16"}'
```

This processes every uploaded document through its slot-specific pipeline:

- `passport.pdf` → PASSPORT pipeline (checks expiry, certified copy)
- `lebenslauf.pdf` → CV_SIGNED pipeline (checks signature, chronological gaps)
- `diploma.pdf` → DIPLOMA pipeline (checks certified copy, apostille, translation)

Each document's result is saved as `{doc_id}.result.json` in the job folder.

#### Step 3: Get per-document results

```bash
curl http://localhost:8000/api/status/a1b2c3d4
```

Returns all document results with classification, flags, issues, tips, and verdict per document.

#### Step 4: Cross-document validation

```bash
curl http://localhost:8000/api/bundle/a1b2c3d4
```

Runs after all individual documents are processed. Checks:

- **Name consistency** -are names the same across passport, CV, diploma, Antrag?
- **Name change awareness** -if NAME_CHANGE doc is present, name differences are downgraded to warnings
- **Completeness score** -how many of the 18 required slots are filled (e.g., 5/18 = 27.8%)
- **Missing documents list** -which slots still need documents
- **Overall verdict** -green/yellow/red across the entire application

### Single Document Upload (No Slot)

If you don't know the document type, omit `slot_class` and the LLM will classify it:

```bash
curl -X POST http://localhost:8000/api/upload \
  -F "file=@unknown_document.pdf"

curl -X POST http://localhost:8000/api/process/{job_id}
curl http://localhost:8000/api/status/{job_id}
```

## Understanding the Output

### Document Result Structure

```json
{
  "doc_class": "GOOD_STANDING",
  "confidence": 1.0,
  "verdict": "red",
  "age_days": 213,
  "formal_flags": {
    "has_signature": true,
    "has_date": true,
    "has_apostille": "n/a",
    "is_certified_copy": "n/a",
    "is_original": "unknown",
    "has_official_stamp": true,
    "is_valid_not_expired": "n/a"
  },
  "issues": [
    {
      "code": "EXPIRED_MAX_AGE",
      "severity": "error",
      "message": "Das Dokument ist 213 Tage alt und überschreitet die Frist von 90 Tagen."
    }
  ],
  "tips": [
    "Lassen Sie das Dokument neu ausstellen, damit es nicht älter als 90 Tage ist."
  ],
  "metadata": {
    "full_name": "Amir Hosseini",
    "issue_date": "2025-09-15",
    "issuing_authority": "Iranian Medical Council"
  }
}
```

### Bundle Result Structure (Cross-Doc)

```json
{
  "job_id": "a1b2c3d4",
  "bundle": {
    "documents": [ ... ],
    "cross_doc_issues": [
      {
        "code": "NAME_MISMATCH",
        "severity": "warning",
        "field": "ANTRAG_APPROBATION vs PASSPORT",
        "message": "Namensabweichung: 'Fatima Ahmed' ↔ 'Fatima El-Sayed' (Ähnlichkeit: 74%)"
      }
    ],
    "completeness_score": 27.8,
    "missing_classes": ["CURRICULUM", "LICENSE", "BIRTH_CERT", ...],
    "overall_verdict": "yellow",
    "tips": ["Folgende Dokumente fehlen noch: CURRICULUM, LICENSE, ..."]
  }
}
```

### Verdict Colors

| Color      | Meaning                                                        |
| ---------- | -------------------------------------------------------------- |
| **green**  | No errors or warnings. Document can be submitted.              |
| **yellow** | Warnings or state-dependent rules present. Review recommended. |
| **red**    | At least one error-severity issue. Document needs correction.  |

### Formal Flag Values

| Value       | Meaning                              |
| ----------- | ------------------------------------ |
| `true`      | Detected as present                  |
| `false`     | Detected as absent                   |
| `"n/a"`     | Not applicable to this document type |
| `"unknown"` | Could not determine                  |

### Issue Severities

| Severity  | Meaning                                 |
| --------- | --------------------------------------- |
| `error`   | Must be fixed before submission         |
| `warning` | Should be reviewed, may need correction |
| `info`    | Informational, no action required       |

## The 18 Document Slots

| #   | Slot Code                  | Document                     | Key Checks                                            |
| --- | -------------------------- | ---------------------------- | ----------------------------------------------------- |
| 1   | `ANTRAG_APPROBATION`       | Application form             | Signature, date, complete fields                      |
| 2   | `NACHWEIS_ZUSTAENDIGKEIT`  | Proof of jurisdiction        | Date                                                  |
| 3   | `CV_SIGNED`                | Signed tabular CV            | Signature, chronological gaps                         |
| 4   | `DIPLOMA`                  | Medical degree               | Certified copy, apostille, translation                |
| 5   | `CURRICULUM`               | Study plan / syllabus        | Certified copy, apostille, translation                |
| 6   | `ARBEITSZEUGNIS`           | Employment certificate       | Certified copy, stamp, translation, complete fields   |
| 7   | `LICENSE`                  | Professional license         | Certified copy, apostille, validity, translation      |
| 8   | `PASSPORT`                 | Passport                     | Certified copy, not expired                           |
| 9   | `MELDEBESCHEINIGUNG`       | Residence registration       | Certified copy, stamp                                 |
| 10  | `BIRTH_CERT`               | Birth certificate            | Certified copy, apostille, translation                |
| 11  | `NAME_CHANGE`              | Marriage / name change       | Certified copy, apostille, translation                |
| 12  | `EU_FUEHRUNGSZEUGNIS`      | German police clearance      | Original, signature, ≤90 days, Belegart O             |
| 13  | `HEIMAT_FUEHRUNGSZEUGNIS`  | Police clearance (home)      | Original, signature, ≤90 days, apostille, translation |
| 14  | `GOOD_STANDING`            | Certificate of Good Standing | Original, signature, ≤90 days                         |
| 15  | `AERZTLICHE_BESCHEINIGUNG` | Health certificate           | Original, signature, ≤90 days, stamp                  |
| 16  | `B2_CERT`                  | German B2 language cert      | Certified copy, ≤3 years, level ≥ B2                  |
| 17  | `FSP_CERT`                 | Medical German exam          | Date, result                                          |
| 18  | `PROMOTIONSURKUNDE`        | Doctoral degree              | Certified copy, apostille, translation                |

Full schema details for each slot are in `config/document_schemas.json`.

## Supported File Types

| Type          | How it is processed                                     |
| ------------- | ------------------------------------------------------- |
| PDF (digital) | Text extracted directly, no API call for OCR            |
| PDF (scanned) | Page rendered at 300 DPI, OCR via GPT-4.1 mini vision   |
| DOCX          | Text and tables extracted directly, no API call for OCR |
| PNG / JPG     | Treated as single-page scanned document                 |

## Running the Evaluation Harness

Score pipeline output against ground truth:

```bash
python eval/score.py <predictions_dir> eval/ground_truth/
```

Validate output format before submission:

```bash
python eval/validate_output.py path/to/output.json
```

## Storage Layout

Results are stored in the local filesystem:

```
backend/storage/
└── {job_id}/                    # UUID per upload session
    ├── passport.pdf             # uploaded file
    ├── {doc_id}.meta.json       # upload metadata (slot_class, status)
    └── {doc_id}.result.json     # pipeline output (after processing)
```

For CLI usage, results are returned in memory and not persisted to disk.

## Troubleshooting

| Problem                                  | Solution                                                          |
| ---------------------------------------- | ----------------------------------------------------------------- |
| `ModuleNotFoundError`                    | Run `pip install -e ".[dev]"` from `backend/`                     |
| `openai.AuthenticationError`             | Check your API key in `.env`                                      |
| `Unsupported file type: application/zip` | File is a DOCX -handled automatically. Check file isn't corrupted |
| Pipeline timeout (>30s)                  | Scanned PDFs with many pages take longer. Try digital PDFs first  |
| `UNREADABLE_SCAN` issue                  | Scan quality too low. Upload a higher resolution scan             |
| `WRONG_DOC_CLASS` detected               | Document doesn't match the slot it was uploaded to                |
