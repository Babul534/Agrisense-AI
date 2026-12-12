---
updated: 2026-12-12T16:48:00+05:30
---

# Project State

## Current Position

**Milestone:** v1.0 Production Readiness
**Phase:** 7 - Production Deployment & Live Smoke Verification
**Status:** planning
**Plan:** Plan 7.1

## Last Action

Completed Phase 5 (migrated all 6 Groq callers to active models with `reasoning_effort="low"`, verified live `/decisions/run`, `/qa/ask`, `/translate` Hindi & Telugu, `/feedback`) and Phase 6 (updated `DecisionTrace.tsx` with `<UserBadge />` & `.field-page`, secured `/translate`, batched Neon startup migration, fixed `test_api_endpoints.py` & `test_weather_phenology.py`, removed unused scaffold pages, reduced `oxlint` warnings from 11 to 1).

## Next Steps

1. Optionally initialize git at `D:\Desktop\Code\agrisense-ai` (or keep `backend/.git`) and review diffs in CodeRabbit.
2. Deploy backend (`render.yaml`) and frontend (Vercel/Netlify) with production `JWT_SECRET_KEY`, `ALLOWED_ORIGINS`, and `VITE_API_URL`.
3. Run final production smoke verification against deployed URLs.

## Active Decisions

| Decision | Choice | Made | Affects |
|----------|--------|------|---------|
| Authentication mechanism | JWT Bearer + bcrypt (`POST /auth/*`) | 2026-09-14 | Phase 2, Phase 3 |
| Database pooling | SQLAlchemy `QueuePool` (`pool_size=5`, `pool_pre_ping=True`) | 2026-12-11 | Phase 2, Phase 6 |
| Active Groq models | `openai/gpt-oss-120b` / `openai/gpt-oss-20b` (`reasoning_effort="low"`) + `qwen/qwen3.8-27b` | 2026-12-12 | Phase 5 |
| Extension workflow pack | GSD + CodeRabbit `.coderabbit.yaml` + Roo Code `.roorules` | 2026-12-12 | Phase 4–7 |

## Blockers

None.

## Concerns

None. Workspace root is now tracked in git with `.gitignore` protecting `.env`, caches, logs, and build artifacts.

## Session Context

Workspace root is `D:\Desktop\Code\agrisense-ai`. Backend runs via `C:\Users\BABUL\AppData\Local\Programs\Python\Python314\python.EXE -m uvicorn app.main:app --port 8000` inside `backend/`. Frontend runs via `npm run dev` inside `frontend/`.
