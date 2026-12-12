# AgriSense AI — Architecture Summary (GSD Reference)

For the full specification, see [agrisense-ai-architecture.md](../agrisense-ai-architecture.md).

## System Overview
- **Frontend (`frontend/`)**: React 19 + TypeScript + Vite 8 + Tailwind CSS v4.
  - Protected routes (`App.tsx` -> `ProtectedRoute.tsx`), JWT state in `AuthContext.tsx`, Bearer token injection in `src/api/client.ts` & `src/api/decisions.ts`.
  - Pages: `AuthPage.tsx`, `Dashboard.tsx`, `FarmDetail.tsx`, `FieldDetail.tsx`, `DecisionTrace.tsx`.
- **Backend (`backend/app/`)**: FastAPI + LangGraph + SQLAlchemy (`psycopg`) + Neon PostgreSQL.
  - Auth & Tenancy: `core/security.py`, `core/auth.py` (`get_current_user`), `models/user.py`.
  - Routers (`app/routers/`): `auth.py`, `farms.py`, `fields.py`, `decisions.py`, `qa.py`, `feedback.py`, `translate.py`.
  - Agents (`app/agents/`): `orchestrator.py`, `vision_agent.py` (Gemini), `soil_crop_health_agent.py`, `risk_yield_impact_agent.py`, `market_economic_agent.py`, `synthesizer_arbitrator.py`, `qa_agent.py`.
  - Deterministic Tools (`app/tools/`): `weather_tool.py`, `phenology_tool.py`, `fao_water_tool.py`, `icar_nutrient_tool.py`, `risk_model_tool.py`, `yield_loss_tool.py`, `agmarknet_tool.py`, `scheme_lookup_tool.py`.
