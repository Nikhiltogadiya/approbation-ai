# KI-Check: AI-Powered Approbation Assistant

An intelligent, multi-agent AI system that helps internationally trained doctors (IMGs) navigate the German medical licensing application (Approbation) with document verification, personalized roadmaps, and bilingual support.

![Status](https://img.shields.io/badge/status-active-brightgreen)
![License](https://img.shields.io/badge/license-Commons%20Clause%20%2B%20MIT-blue)
![Python](https://img.shields.io/badge/python-3.12+-blue)

## 🎯 Problem & Solution

**The Challenge:** International medical graduates applying for German medical licensing face a 6-12 month paperwork delay due to complex, document-heavy application requirements (18 different documents with specific formal rules). Applications are frequently rejected for subtle formal defects.

**The Solution:** KI-Check automates the entire verification and submission pipeline:
- ✅ Verify document formal compliance (signatures, certifications, apostilles, max-age rules)
- 📋 Classify documents intelligently (18 document types)
- 🗺️ Generate personalized step-by-step roadmaps
- 💬 Bilingual AI assistant (German and English)
- 📦 Build submission kits with official PDFs and cover letters

## ✨ Key Features

### 1. Document Review Pipeline (`/app`)
- **Drag-and-drop** upload (PDF, PNG, JPG, DOCX)
- **Fast-path OCR** for digital PDFs (no LLM cost)
- **VLM fallback** for scanned documents (GPT-4.1 mini)
- **18 document slots** with tailored extraction schemas
- **Formal flag detection**: signature, certified copy, apostille, expiry
- **Deterministic rules engine** (no LLM guessing)
- **Traffic-light verdict** (GREEN / YELLOW / RED)
- **Actionable German-language tips**

### 2. Bilingual AI Concierge (Floating Chat)
- Multi-stage pipeline: guard → rewrite → intent → retrieve → stream
- **Prompt injection protection** (jailbreak guard)
- **Intent-aware retrieval** (no vector DB needed)
- **Inline German terminology** (teaches official vocabulary)
- **Chat → Roadmap handoff** (conversational intake)

### 3. Personalized Roadmap (`/roadmap.html`)
- Country + Bundesland + German level input
- Step-by-step action plan tailored to your situation
- Optional LLM-powered summary

### 4. Submission Kit (`/submission.html`)
- Auto-fill official Antrag PDF
- Template-based Anschreiben (cover letter)
- Multi-Bundesland support (Berlin, BW, NRW, etc.)
- Envelope checklist builder

## 📸 User Interface

### Landing Page
The entry point welcomes users with a clear value proposition and provides quick-start options for the two primary workflows.

![KI-Check Landing Page](docs/screenshots/landing-page.png)

**Key Elements:**
- **Start my roadmap** - Generate a personalized step-by-step action plan based on your country, Bundesland, and German language level
- **Review a document** - Upload and assess individual documents for formal compliance with German approbation requirements
- **No account needed** - Immediate access, takes 3 minutes to complete an assessment
- **Bilingual AI assistant** - Floating chat bubble available on every page for real-time support throughout your journey

### Additional Features Across All Pages
- Responsive design (desktop, tablet, mobile)
- Keyboard navigation support
- Dark mode toggle
- Real-time document processing feedback
- Conversational AI for common questions about requirements

**For detailed UI walkthroughs with screenshots of all features, see [SCREENSHOTS.md](docs/SCREENSHOTS.md).**

## 🏗️ Architecture

```
Backend (FastAPI + async Python 3.12)
├── 10-stage pipeline (ingest → classify → extract → rules → verdict)
├── 5-stage chat pipeline (guard → rewrite → intent → retrieve → stream)
├── Pure-Python rules engine (Bundesland-conditional logic)
└── No LLM calls for compliance decisions

Frontend (Vanilla JS + Tailwind CDN)
├── 4 user-facing features (app, roadmap, submission, landing)
├── Floating chat bubble on every page
└── Mobile-responsive, keyboard-accessible

Config (YAML + JSON, no code)
├── 18 document class schemas
├── Formal requirement rules
├── Country/Bundesland templates
└── Model registry
```

See [ARCHITECTURE.md](docs/ARCHITECTURE.md) for detailed technical documentation.

## 🚀 Quick Start

### Prerequisites
- Python 3.12+ ([python.org](https://www.python.org/downloads/) | `brew install python@3.12` | `sudo apt-get install python3.12`)
- Node.js 18+ ([nodejs.org](https://nodejs.org/) | `brew install node` | `sudo apt-get install nodejs npm`)
- OpenAI API key (GPT-4.1 nano/mini access)

### Setup

**Backend - Create and activate virtual environment:**

**Linux/Mac:**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
```

**Windows (PowerShell):**
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

**Windows (cmd.exe):**
```cmd
cd backend
python -m venv venv
venv\Scripts\activate.bat
pip install -e ".[dev]"
```

**Or skip venv and install directly:**
```bash
cd backend
pip install -e ".[dev]"
```

**Frontend:**
```bash
cd frontend
npm install
```

**Environment - Create and configure:**

**Linux/Mac:**
```bash
cp .env.example .env
```

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**Windows (cmd.exe):**
```cmd
copy .env.example .env
```

Then edit `.env` and add your `OPENAI_API_KEY`:
```
OPENAI_API_KEY=sk-proj-<your-actual-api-key>
```

### Run

**Terminal 1 - Backend:**
```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 - Frontend:**
```bash
cd frontend
npm start
```

Open `http://localhost:3000` in your browser

## 📖 Documentation

| Document | Purpose |
|----------|---------|
| [USAGE.md](docs/USAGE.md) | Setup, configuration, and operator guide |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design and code tour |
| [OUTPUT_SCHEMA_GUIDE.md](docs/OUTPUT_SCHEMA_GUIDE.md) | Field-by-field JSON output explanation |

## 🧪 Testing

### Backend
```bash
cd backend
pytest tests/
```

### Frontend
Open the app and test document upload with sample PDFs in `output/*/`

## 🌍 Supported Languages

**UI:** German, English  
**Chat Assistant:** German, English (auto-detects user language)  
**Document Processing:** Any language auto-detected via fastText (217+ languages supported)

## 📊 Document Classes

18 required document types:
- Approbation application, eligibility proof, CV, diploma, curriculum
- Work certificate, medical license, passport, registration certificate
- Birth certificate, name change, conduct certificates (EU + homeland)
- Certificate of good standing, medical examination, B2 language cert
- Specialist language exam, doctorate degree

## 🔒 Security & Privacy

- **No real document storage** - uploads are processed and discarded
- **No PII retention** - extracted fields used only for verification
- **OpenAI API only** - encrypted transmission to OpenAI (your key only)
- **Local rules engine** - compliance logic runs entirely on your server
- **Placeholder secrets** - `.env` not tracked in git

## 🏆 Awards & Recognition

Developed for **HealthHack 2026** (TRAFO Hub, Braunschweig)

## 📝 License

MIT License - see [LICENSE](LICENSE) file

## 🤝 Contributing

This project is currently in prototype phase. For issues, feature requests, or contributions:
1. Open an issue describing the problem
2. Include sample documents/test cases if applicable
3. Reference the relevant section in [ARCHITECTURE.md](docs/ARCHITECTURE.md)

## � Contact & Support

For questions about:
- **Approbation requirements** → See `config/doc_classes.yaml`
- **System architecture** → See `docs/ARCHITECTURE.md`

## ⚠️ Important Notes

- **API Costs**: Each document processes ~2-3 LLM calls (OCR + classification fallback + tips)
- **Model Dependency**: Requires GPT-4.1 nano/mini access from OpenAI
- **Production Status**: Prototype version. Not recommended for production use without additional testing.
- **Legal Disclaimer**: This tool assists with document verification but does not replace professional legal or immigration advice.

---

**Built for international medical graduates. Powered by AI. Driven by the goal of reducing paperwork delays to get qualified doctors practicing sooner.**
