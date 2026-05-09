# intellisales_ai_service

IntelliSales AI Service is an independent Python middle layer for CRM smart entry.
It accepts voice, image, and text input from the mini program, produces user-confirmed
drafts, and later writes CRM data through controlled service functions.

The first phase intentionally does not write existing CRM business tables. It only
provides API scaffolding, AI provider abstraction, session creation, and draft flow
contracts.

## Architecture

- `app/api`: FastAPI route layer.
- `app/schemas`: Pydantic request and response models.
- `app/services`: Business orchestration.
- `app/repositories`: Database access boundary.
- `app/ai`: LLM, speech, and OCR provider abstraction.
- `app/core`: Configuration, response shape, exceptions, and security.
- `app/db`: SQLAlchemy session and transaction helpers.

## Run

```powershell
chcp 65001
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Test

```powershell
chcp 65001
pytest -q
```
