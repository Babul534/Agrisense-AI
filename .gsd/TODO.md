# TODO.md — Pending Items

## Items

- [ ] Deploy backend to Render (`render.yaml`) and frontend to Vercel/Netlify with production env vars `low` — 2026-12-12

- [x] Consolidate git repo at workspace root and push full monorepo (`backend/` + `frontend/`) to GitHub `medium` — 2026-12-12 ✓ 2026-12-12

- [x] Fix SQLAlchemy connection pooling (`QueuePool`) in `backend/app/db/database.py` `high` — 2026-12-11 ✓ 2026-12-11
- [x] Verify end-to-end multi-tenant isolation (`verify_data_isolation.py` 12/12 + `/decisions`, `/feedback`, `/qa` 403 checks) `high` — 2026-12-11 ✓ 2026-12-11
- [x] Integrate GSD, CodeRabbit, and Roo Code workspace configs `medium` — 2026-12-12 ✓ 2026-12-12
- [x] Migrate Groq callers (`soil_crop_health_agent.py`, `risk_yield_impact_agent.py`, `market_economic_agent.py`, `synthesizer_arbitrator.py`, `qa_agent.py`, `translate.py`) to active Groq models `high` — 2026-12-12 ✓ 2026-12-12
- [x] Re-test live `POST /decisions/run`, `POST /qa/ask`, `POST /translate` (Hindi & Telugu), and `POST /feedback` `high` — 2026-12-12 ✓ 2026-12-12
- [x] Add `<UserBadge compact />` and `.field-page` navbar layout to `frontend/src/pages/DecisionTrace.tsx` `medium` — 2026-12-12 ✓ 2026-12-12
- [x] Add `Depends(get_current_user)` to `POST /translate` in `backend/app/routers/translate.py` `medium` — 2026-12-12 ✓ 2026-12-12
- [x] Batch `decisions_cache.json` / `feedback_cache.json` Neon sync in `repository.py` `medium` — 2026-12-12 ✓ 2026-12-12
- [x] Fix `test_api_endpoints.py` and `test_weather_phenology.py` Windows encoding `medium` — 2026-12-12 ✓ 2026-12-12
- [x] Remove unused 3-line scaffold pages (`Advisory.tsx`, `Chat.tsx`, `Profile.tsx`) and resolve `oxlint` warnings `low` — 2026-12-12 ✓ 2026-12-12
