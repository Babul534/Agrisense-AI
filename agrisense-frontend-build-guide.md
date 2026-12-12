# AgriSense AI — Frontend Build Guide
### Folder structure + step-by-step Antigravity prompts

Use alongside `agrisense-ai-architecture.md` and `agrisense-backend-build-guide.md` — put all three in your project root. This guide assumes your backend is running locally at `http://localhost:8000` and `/docs` loads correctly (already confirmed).

**Same rule as the backend guide:** never accept "done" without seeing real output — for frontend, that means actually looking at the rendered UI yourself and confirming it shows real data from your backend, not placeholder/mock content.

---

## 1. Folder Structure

```
agrisense-ai/
├── backend/                          # already built
├── frontend/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── api/                       # one file per backend router
│   │   │   ├── client.ts               # base fetch wrapper, reads VITE_API_URL
│   │   │   ├── farms.ts
│   │   │   ├── fields.ts
│   │   │   ├── decisions.ts
│   │   │   ├── qa.ts
│   │   │   └── feedback.ts
│   │   ├── components/
│   │   │   ├── FarmCard.tsx
│   │   │   ├── FieldCard.tsx
│   │   │   ├── AgentOutputPanel.tsx      # shows one agent's reasoning + freshness tag
│   │   │   ├── ArbitrationLogView.tsx    # Section 8 — conflict resolution display
│   │   │   ├── RecommendationList.tsx
│   │   │   ├── FreshnessBadge.tsx        # Section 7 — data staleness indicator
│   │   │   ├── FeedbackWidget.tsx
│   │   │   └── QAChatBox.tsx
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx             # farm/field overview
│   │   │   ├── FarmDetail.tsx
│   │   │   ├── FieldDetail.tsx           # trigger decision run
│   │   │   ├── DecisionTrace.tsx         # the explainability view
│   │   │   └── NotFound.tsx
│   │   ├── hooks/
│   │   │   └── useApi.ts
│   │   ├── types/
│   │   │   └── index.ts                  # generated from backend's OpenAPI schema
│   │   └── index.css
│   ├── .env.example                        # VITE_API_URL
│   ├── package.json
│   ├── vite.config.ts
│   └── tailwind.config.js
```

---

## Step 0 — Project scaffold + API connection setup

**Prompt:**
```
I've attached agrisense-ai-architecture.md and agrisense-backend-build-guide.md. My
backend is running locally at http://localhost:8000 with working endpoints (confirmed
via /docs). Scaffold a frontend/ folder: React + Vite + TypeScript + Tailwind CSS.

Create the folder structure below, with empty files containing just a comment
describing each file's purpose — no implementation yet.

[paste the folder tree from Section 1 above]

Set up:
1. frontend/.env.example with VITE_API_URL=http://localhost:8000 and a comment
   explaining this gets swapped to the deployed Render URL later.
2. src/api/client.ts — a base fetch wrapper that reads VITE_API_URL from
   import.meta.env, sets JSON headers, and handles errors consistently. Every other
   api/ file will use this, so get it right here — no other file should hardcode a
   URL.

Run the dev server and confirm it starts with no errors, show me the actual terminal
output.
```

**Verify:** run `npm run dev` (or however Antigravity starts it) and open the URL it gives you (usually `http://localhost:5173`) — you should see a default Vite/React starter page with no console errors.

---

## Step 1 — Generate types from your real backend schema

This is the single most useful trick for a non-coder: your FastAPI backend already generates a complete OpenAPI schema at `/openapi.json` — Antigravity can read your *actual* backend's data shapes directly instead of guessing, which eliminates a whole category of frontend-backend mismatch bugs.

**Prompt:**
```
My backend's OpenAPI schema is live at http://localhost:8000/openapi.json — fetch it
and generate TypeScript types in src/types/index.ts that exactly match: FarmProfile,
FieldProfile, DecisionRecord (including agent_outputs, arbitration_log,
recommendations, farmer_feedback), QASession, and the request/response shapes for
each endpoint.

Print the generated types so I can see they include real field names like
data_freshness, resolution_tier, and conflict_detected — not generic placeholders.
```

**Verify:** skim the printed types — do they mention specific things from your architecture doc (`arbitration_log`, `is_stale`, `resolution_tier`)? If the types look generic/empty, the OpenAPI fetch likely failed silently — ask Antigravity to confirm it actually reached `http://localhost:8000/openapi.json`.

---

## Step 2 — Farms & Fields: Dashboard + CRUD

**Prompt:**
```
Using the types from Step 1, implement:
1. src/api/farms.ts and src/api/fields.ts — functions calling the /farms and
   /farms/{farm_id}/fields endpoints (GET, POST, PUT, DELETE) per the Swagger docs.
2. src/pages/Dashboard.tsx — lists all farms (real data via the API, no mock data),
   with a "Create Farm" form/modal.
3. src/pages/FarmDetail.tsx — shows one farm's fields, with an "Add Field" form.

Create a real test farm and field through the actual UI (not a script), and take a
screenshot-equivalent description of what renders after creation so I can confirm the
new farm/field actually appears without a manual page refresh.
```

**Verify:** open the app yourself, click through creating a farm and a field. Does the new one show up in the list right away? Refresh the page — is it still there? If it disappears on refresh, the data isn't actually persisting to your backend, just sitting in local UI state — flag that as a real bug.

---

## Step 3 — Field Detail: trigger a decision run

**Prompt:**
```
Implement src/pages/FieldDetail.tsx per Section 4 of the architecture doc — shows a
field's profile, and a "Run Decision" button that calls POST /decisions/run (or
/decisions/run-with-photo if a leaf image is attached via a file upload input).

Show a clear loading state while the multi-agent pipeline runs (this can take several
seconds — Section 6 mentions a latency target), then render the raw returned
DecisionRecord so I can visually confirm real agent_outputs came back, before we build
the polished trace view in Step 4.

Trigger a real decision run against my actual field data (include a real leaf photo
from tests/sample_images/ if useful) and show me what the raw response looks like on
screen.
```

**Verify:** does the loading state actually show while waiting, or does the UI look frozen/broken during the multi-second pipeline run? Does real data appear afterward — actual risk scores, actual reasoning text — not an empty or error state?

---

## Step 4 — Decision Trace: the explainability view

This is your project's core differentiator (Section 8) — worth the most UI care.

**Prompt:**
```
Implement src/pages/DecisionTrace.tsx and its supporting components:
- AgentOutputPanel.tsx: one card per contributing agent (Vision, Soil & Crop Health,
  Risk & Yield Impact, Market & Economic Advisory), showing that agent's reasoning
  text and confidence score.
- FreshnessBadge.tsx: a small visible tag per data point showing fetched_at and
  is_stale (Section 7) — e.g. a colored dot or "as of [time]" label, red/yellow if
  stale.
- ArbitrationLogView.tsx: if arbitration_log has entries, clearly show
  conflicting_agents, conflict_type, resolution_tier, and resolution_explanation —
  this is the most important part of the whole UI, make it visually distinct, not
  buried in a JSON dump.
- RecommendationList.tsx: the final ranked recommendations with their
  contributing_agents and reasoning_trace.

Wire this page to show the real DecisionRecord from Step 3's test run. Confirm on
screen that the arbitration log actually renders when a conflict scenario is present
— test with a field/weather combination likely to trigger the irrigation-vs-rain
conflict from Section 8.
```

**Verify:** this is worth a real look, not a glance — does the arbitration section actually explain *why* a conflict was resolved a certain way, in a way a stranger (like a recruiter) could understand without reading your code? If it's just dumping raw JSON, ask Antigravity to make it visually readable — this page is what sells the whole project.

---

## Step 5 — Conversational Q&A panel

**Prompt:**
```
Implement QAChatBox.tsx per Section 4.7 — a simple chat interface attached to a
DecisionTrace view. Calls POST /qa/ask with the current decision_id and the user's
question, displays the conversation history (GET /qa/sessions/{session_id}).

Test with a real question against the decision from Step 4 — "why did you prioritize
X over Y?" — and show me the actual returned answer on screen, confirming it
references real specifics from that decision, not a generic response.
```

**Verify:** ask it something specific to your actual test data and check the answer cites real numbers/reasoning back, the same check we did on the backend in Step 12 of the backend guide.

---

## Step 6 — Feedback widget

**Prompt:**
```
Implement FeedbackWidget.tsx — thumbs up/down + optional note, attached to a
DecisionTrace view, calling POST /feedback. After submitting, show a confirmation and
call GET /feedback/summary to display the aggregate satisfaction stats somewhere
visible (e.g. Dashboard).

Submit a real piece of feedback through the UI and confirm the summary count actually
updates.
```

**Verify:** submit feedback, refresh, check the summary count went up by one — not stuck at zero, not a fake static number.

---

## Step 7 — Polish, error states, and loading states

**Prompt:**
```
Review every page built so far (Dashboard, FarmDetail, FieldDetail, DecisionTrace)
and add: loading spinners for every API call, clear error messages if a backend call
fails (not a blank screen or console-only error), and empty states (e.g. "No farms
yet — create one" instead of a blank list). Also make the layout responsive for a
laptop screen width at minimum — this doesn't need to be mobile-perfect, just not
broken.

Deliberately stop the backend server and try using the app — show me what the error
state actually looks like, then restart the backend and confirm the app recovers
without needing a full page reload.
```

**Verify:** this is a genuinely good test to do yourself too — turn off your backend terminal for 30 seconds while using the frontend, see what happens. A polished app degrades gracefully; a fragile one shows a blank white screen or crashes.

---

## After this: connect to your deployed backend

Once your frontend works fully against `localhost:8000`, per your earlier plan you'll do backend (Render) + frontend hosting (Vercel/Netlify) together. At that point:
1. Deploy the backend (Step 15 of the backend guide) and get its live URL.
2. Update `VITE_API_URL` in your frontend's `.env` (and in your hosting provider's environment settings) to that live URL instead of `localhost:8000`.
3. Add your deployed frontend's URL to the backend's `ALLOWED_ORIGINS` env var on Render (this was already built as a placeholder — see the CORS setup from Step 15).
4. Re-run the same manual checks from Steps 2-6 above, this time against the live URLs, before considering it done.
