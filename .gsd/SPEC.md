# AgriSense AI — Project Specification

> **Status**: `FINALIZED`

## Vision
AgriSense AI is a multi-agent precision agriculture decision-support platform that fuses crop vision pathology, FAO/ICAR soil and water modeling, epidemiological risk scoring, live weather forecasts, and mandi market economics into a single explainable, conflict-arbitrated recommendation record for farmers.

## Goals
1. **Explainable Multi-Agent Synthesis** — Orchestrate Vision, Soil & Crop Health, Risk & Yield Impact, and Market & Economic agents via LangGraph with Section 8 priority-tier conflict arbitration and Section 7 data freshness tracking.
2. **Strict Multi-Tenant Isolation** — Authenticate every farmer via JWT Bearer tokens and isolate all farms, fields, decisions, Q&A sessions, and feedback per `user_id` with explicit `403 Forbidden` enforcement.
3. **Accessible Farmer Experience** — Deliver a warm editorial agronomy interface with photographic crop context, sequential pipeline progress, multilingual advisory translation (EN/HI/TE/MR), voice readout, and printable prescription reports.

## Non-Goals (Out of Scope)
- Direct IoT hardware sensor ingestion (soil inputs are manual or soil-test backed).
- Open-domain general chatbot Q&A unrelated to a specific `DecisionRecord`.
- Automated financial transactions or real-time brokerage execution.

## Constraints
- Backend runs on FastAPI + SQLAlchemy (`psycopg`) backed by Neon PostgreSQL (with SQLite local fallback).
- Frontend runs on React 19 + Vite 8 + TypeScript + Tailwind CSS v4.
- All endpoints except `/auth/*`, `/health`, and `/` require valid JWT authentication.

## Success Criteria
- [x] Farm, Field, Decision, Q&A, and Feedback persistence backed by Neon PostgreSQL
- [x] Multi-tenant data isolation verified end-to-end (`401` unauthenticated, `403` cross-user)
- [x] Golden risk evaluation (16/16) and ablation study completed
- [x] Live multi-agent `/decisions/run`, `/qa/ask`, and `/translate` functioning on active Groq models
- [x] Full UI consistency across `DecisionTrace.tsx` and clean test/lint hygiene
- [ ] Production deployment on Render + Vercel
