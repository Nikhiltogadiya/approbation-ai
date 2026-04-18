# Contributing to KI-Check

Thank you for your interest in contributing to KI-Check! This document outlines guidelines for contributions.

## 🎯 Contribution Areas

### High-Impact Areas
- **Document verification rules** - Enhance accuracy of formal compliance checks
- **Language support** - Add translations or improve multilingual capabilities
- **Chat assistant prompts** - Improve answer quality and relevance
- **Bundesland coverage** - Add templates for additional German states
- **Test cases** - Add edge cases and problematic documents
- **Bug fixes** - Fix issues in the pipeline or UI

### Lower Priority
- Cosmetic UI changes
- Non-critical refactoring
- Documentation rewording

## 📋 How to Contribute

### 1. Check Architecture First
Read [ARCHITECTURE.md](ARCHITECTURE.md) to understand the codebase structure and which file to modify.

### 2. Small Changes
For bug fixes or single-feature additions:
```bash
git checkout -b fix/issue-description
# Make changes
git add .
git commit -m "fix: describe what you fixed"
git push origin fix/issue-description
```

### 3. Report Issues
Include:
- **What you were trying to do** - Exact steps
- **What happened** - Error message or unexpected behavior
- **Sample document** - If applicable, attach the problematic PDF/image
- **Environment** - Python version, OS, OpenAI API access level

## 🔧 Development Setup

### Backend Development
```bash
cd backend
pip install -e ".[dev]"
```

Run tests after changes:
```bash
pytest tests/
```

Code style (enforced by ruff):
```bash
ruff check --fix backend/
```

### Frontend Development
```bash
cd frontend
npm install
npm start
```

## 📝 Code Guidelines

### Backend (Python)
- **Python 3.12+** - Use type hints everywhere
- **Async-first** - All I/O is async (fastapi, httpx)
- **Pydantic models** - Define schemas strictly
- **Config via YAML/JSON** - No hardcoded values
- **Pure Python rules** - No LLM calls for business logic
- **Explicit over implicit** - Clear variable names, avoid magic

### Frontend (Vanilla JS)
- **Tailwind CSS** - Use CDN, no build step
- **ES6+ syntax** - Modern JavaScript
- **Event listeners** - Attach/remove carefully
- **Accessible** - WCAG AA: keyboard navigation, ARIA labels
- **Mobile-first** - Responsive design

### Configuration (YAML/JSON)
- **Immutable at runtime** - Loaded once via lru_cache
- **Schema validated** - Use Pydantic to parse
- **Self-documenting** - Clear keys, comments for complex sections
- **Deterministic** - No random ordering or floating-point surprises

## 🧪 Testing

### What to Test
- **Rules engine changes** - Add test in `eval/ground_truth/`
- **Chat intent detection** - Test in `eval/chat_tests/test_cases.json`
- **New document class** - Create sample JSON in `output/XX_DocType/`
- **Extraction fields** - Verify all required fields are present

### Test Data
- Use **synthetic names** (Amir, Fatima, etc.) - never real PII
- Use **realistic documents** - scanned PDFs, multi-page, mixed languages
- Store in appropriate folder under `output/`

## 🚀 PR Checklist

Before submitting a pull request:

- [ ] I've read [ARCHITECTURE.md](ARCHITECTURE.md)
- [ ] Code follows style guidelines (ruff check, no hardcoded values)
- [ ] Tests pass: `pytest tests/` (backend) or manual UI test (frontend)
- [ ] No new API keys or secrets in commits
- [ ] `.env.example` updated if adding new environment variables
- [ ] Documentation updated (docstrings, README sections, ARCHITECTURE.md)
- [ ] Commit messages are clear and describe the "why"
- [ ] No large files added (configs only, not model weights)

## 📖 Key Files to Understand

| File | Responsibility |
|------|---|
| [backend/app/main.py](backend/app/main.py) | FastAPI entry point, router mounts |
| [backend/app/pipeline/](backend/app/pipeline/) | 10-stage document processing |
| [backend/app/chat/](backend/app/chat/) | 5-stage chat pipeline |
| [config/doc_classes.yaml](config/doc_classes.yaml) | Document type definitions |
| [config/rules.yaml](config/rules.yaml) | Compliance rules (formal requirements) |
| [frontend/public/app.js](frontend/public/app.js) | Main UI logic |
| [frontend/lib/](frontend/lib/) | Reusable JS modules |

## 🤝 Review Process

1. **Automated checks** - Linter and tests must pass
2. **Code review** - Someone from the team reviews changes
3. **Testing** - PR author tests against real sample documents
4. **Merge** - Squash commits, use clear merge message

## ⚠️ Known Limitations

- **Gemini API removed** - Uses OpenAI exclusively
- **No vector database** - Chat retrieval is deterministic (YAML rules)
- **Bundesland logic is conditional** - Some rules vary by state
- **Multilingual OCR** - GPT-4.1 mini used as fallback for scanned documents
- **Production status** - Prototype; not recommended for live applications

## 📞 Questions?

- Check [ARCHITECTURE.md](ARCHITECTURE.md) - answers are there 90% of the time
- Look at existing pipeline stages - follow the pattern
- Check git history - `git log --all` shows past decisions
- Reference test cases in `eval/` - examples are better than docs

---

**Thank you for helping make KI-Check better for internationally trained doctors!**
