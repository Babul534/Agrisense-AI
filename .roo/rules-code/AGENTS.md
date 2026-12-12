# Roo Code Mode Rules — Code Implementation

- Sync task state with `.gsd/STATE.md` and `.gsd/ROADMAP.md` (currently Phase 5: Groq Model Migration & Pipeline Recovery, then Phase 6: UI Consistency & Test Hygiene).
- Keep diffs clean and modular; never hardcode API URLs outside `frontend/src/api/client.ts` or `decisions.ts`.
- Never expose `.env` secrets or remove `get_current_user` / 403 ownership checks.
- After backend edits, run `verify_data_isolation.py` and relevant module tests. After frontend edits, run `npm run lint && npm run build`.
