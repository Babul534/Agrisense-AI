---
milestone: v1.0 Production Readiness
version: 1.0.0
updated: 2026-12-12T16:50:00+05:30
---

# Roadmap

> **Current Phase:** 7 - Production Deployment & Live Smoke Verification
> **Status:** planning

## Must-Haves (from SPEC)

- [x] Multi-agent LangGraph pipeline + Section 8 arbitration + Section 7 freshness
- [x] JWT authentication and strict per-user `403` tenancy isolation
- [x] Warm parchment & deep forest green UI design across Dashboard, FarmDetail, FieldDetail, AuthPage, DecisionTrace
- [x] Active Groq model support across all 5 LLM agents + `/translate`
- [x] `DecisionTrace.tsx` header/layout parity + clean test suite + batched Neon startup
- [ ] Production deployment (Render + Vercel/Netlify)

---

## Phases

### Phase 1: Core Multi-Agent Backend & Agronomic Tools
**Status:** ✅ Complete
**Objective:** Implement all 7 reasoning agents, 8 deterministic tools, LangGraph orchestrator, and FastAPI routers.

**Plans:**
- [x] Plan 1.1: Build FAO, ICAR, Phenology, Weather, Risk, Yield-Loss, Agmarknet, and Scheme tools
- [x] Plan 1.2: Implement Vision, Soil, Risk, Market, Arbitrator, and Q&A reasoning agents

---

### Phase 2: Database Persistence & Multi-Tenant Isolation
**Status:** ✅ Complete
**Objective:** Persist farms, fields, decisions, feedback, and users in Neon PostgreSQL with pooled connections and strict `user_id` isolation.

**Plans:**
- [x] Plan 2.1: Add `UserORM`, JWT auth endpoints, and `user_id` columns on `farms`, `decisions`, `feedback`
- [x] Plan 2.2: Enforce `get_current_user` + `403` ownership checks across all routers, enable SQLAlchemy connection pooling, and verify via `verify_data_isolation.py`

---

### Phase 3: Frontend Core Flows & Visual Design Pass
**Status:** ✅ Complete
**Objective:** Build protected React routes, JWT API client, agricultural visual redesign, crop photography, sequential 5-agent reveal, multilingual selector, voice readout, and PDF export.

**Plans:**
- [x] Plan 3.1: Implement `AuthContext`, `ProtectedRoute`, `client.ts` Bearer token injection, and `AuthPage.tsx`
- [x] Plan 3.2: Deliver visual design pass on `Dashboard.tsx`, `FarmDetail.tsx`, `FieldDetail.tsx`, and `UserBadge.tsx`

---

### Phase 4: Evaluation & Dev Extension Integration
**Status:** ✅ Complete
**Objective:** Run golden risk scenarios + ablation study and integrate GSD, CodeRabbit, and Roo Code workspace configurations.

**Plans:**
- [x] Plan 4.1: Complete 16-scenario BLITECAST/Smith Period golden suite and 5-way agent ablation study
- [x] Plan 4.2: Install GSD Mission Control artifacts and configure CodeRabbit + Roo Code rules

---

### Phase 5: Groq Model Migration & Pipeline Recovery
**Status:** ✅ Complete
**Objective:** Replace deprecated `compound-beta` / `groq/compound` model IDs with active Groq models (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` with `reasoning_effort="low"`) and verify live end-to-end execution.

**Plans:**
- [x] Plan 5.1: Update Groq model constants & `reasoning_effort="low"` in `soil_crop_health_agent.py`, `risk_yield_impact_agent.py`, `market_economic_agent.py`, `synthesizer_arbitrator.py`, `qa_agent.py`, and `translate.py`
- [x] Plan 5.2: Re-verify live `POST /decisions/run`, `POST /qa/ask`, `POST /translate` (`hi`/`te`), and `POST /feedback`

---

### Phase 6: UI Consistency, Test Hygiene & Startup Optimization
**Status:** ✅ Complete
**Objective:** Finish `DecisionTrace.tsx` layout parity, clean up unused scaffolds and lint warnings, fix broken test imports/encoding, and batch Neon startup migration.
**Depends on:** Phase 5

**Plans:**
- [x] Plan 6.1: Add `<UserBadge compact />` and unified `.field-page` navbar/backdrop to `DecisionTrace.tsx`; add auth guard to `POST /translate`
- [x] Plan 6.2: Fix `test_api_endpoints.py` (`init_db` import + JWT headers), fix Windows `cp1252` output in `test_weather_phenology.py`, remove unused scaffold files (`Advisory.tsx`, `Chat.tsx`, `Profile.tsx`), and cut `oxlint` warnings from 11 to 1 (`0` errors)
- [x] Plan 6.3: Batch `decisions_cache.json` / `feedback_cache.json` existing-ID checks into single queries in `repository.py`

---

### Phase 7: Production Deployment & Live Smoke Verification
**Status:** ⬜ Not Started
**Objective:** Deploy backend to Render (`render.yaml`) and frontend to Vercel/Netlify with production secrets and CORS settings.
**Depends on:** Phase 6

**Plans:**
- [ ] Plan 7.1: Configure production `JWT_SECRET_KEY`, `ALLOWED_ORIGINS`, `VITE_API_URL`, and run live E2E smoke verification

---

## Progress Summary

| Phase | Status | Plans | Complete |
|-------|--------|-------|----------|
| 1 | ✅ Complete | 2/2 | 100% |
| 2 | ✅ Complete | 2/2 | 100% |
| 3 | ✅ Complete | 2/2 | 100% |
| 4 | ✅ Complete | 2/2 | 100% |
| 5 | ✅ Complete | 2/2 | 100% |
| 6 | ✅ Complete | 3/3 | 100% |
| 7 | ⬜ Not Started | 0/1 | 0% |
