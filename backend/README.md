# AgriSense AI — Backend

Smart agriculture decision agent backend. See `agrisense-ai-architecture.md` (v3) for full design.

## Setup

```bash
cp .env.example .env
# Fill in .env with your real API keys (never commit .env)
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Structure

See Section 1 of `agrisense-backend-build-guide.md` for the full annotated folder tree.
