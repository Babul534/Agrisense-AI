# AgriSense AI — Backend Build Guide
### Folder structure + step-by-step Antigravity prompts

Use this alongside `agrisense-ai-architecture.md` (v3) — every prompt below references specific sections of that doc, so keep both files in your Antigravity project folder before you start.

**Rule for every step:** after Antigravity says a step is done, don't move to the next one until you've made it *show you real output* — a curl response, a test result, an actual number. Never accept "implemented" on its own.

---

## 1. Folder Structure

Create this exact structure first (Step 0 prompt below does this for you) — it separates deterministic **tools** from LLM-driven **reasoning agents**, matching Section 2 of the architecture doc.

```
agrisense-ai/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                     # FastAPI app entrypoint
│   │   ├── config.py                    # env var loading
│   │   ├── models/                       # Pydantic schemas
│   │   │   ├── __init__.py
│   │   │   ├── farm.py
│   │   │   ├── field.py
│   │   │   ├── decision.py
│   │   │   └── qa.py
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── database.py
│   │   │   └── repository.py
│   │   ├── tools/                        # deterministic, no LLM judgment
│   │   │   ├── __init__.py
│   │   │   ├── weather_tool.py
│   │   │   ├── phenology_tool.py
│   │   │   ├── fao_water_tool.py
│   │   │   ├── icar_nutrient_tool.py
│   │   │   ├── risk_model_tool.py
│   │   │   ├── yield_loss_tool.py
│   │   │   ├── agmarknet_tool.py
│   │   │   └── scheme_lookup_tool.py
│   │   ├── agents/                        # LLM-driven reasoning agents
│   │   │   ├── __init__.py
│   │   │   ├── orchestrator.py
│   │   │   ├── vision_agent.py
│   │   │   ├── soil_crop_health_agent.py
│   │   │   ├── risk_yield_impact_agent.py
│   │   │   ├── market_economic_agent.py
│   │   │   ├── synthesizer_arbitrator.py
│   │   │   └── qa_agent.py
│   │   ├── graph.py                         # LangGraph StateGraph wiring
│   │   ├── routers/                          # FastAPI route files
│   │   │   ├── __init__.py
│   │   │   ├── farms.py
│   │   │   ├── fields.py
│   │   │   ├── decisions.py
│   │   │   ├── qa.py
│   │   │   └── feedback.py
│   │   └── utils/
│   │       ├── __init__.py
│   │       ├── freshness.py                  # TTL/staleness helper (Section 7)
│   │       └── logging.py
│   ├── reference_data/
│   │   ├── crop_water_requirements.json      # FAO tables
│   │   ├── nutrient_requirements.json         # ICAR tables
│   │   ├── gdd_base_temps.json
│   │   ├── yield_loss_tables.json
│   │   └── government_schemes.json
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_tools/
│   │   ├── test_agents/
│   │   └── golden_scenarios/
│   │       ├── risk_scenarios.json           # Section 6.2
│   │       └── conflict_scenarios.json       # Section 8 examples
│   ├── evaluation/
│   │   ├── run_golden_tests.py
│   │   ├── run_ablation.py
│   │   └── results/
│   ├── .env.example
│   ├── requirements.txt
│   └── README.md
```

---

## Step 0 — Project scaffold + environment

**Prompt:**
```
I've attached my architecture doc (agrisense-ai-architecture.md v3). Create the exact
backend folder structure below inside a `backend/` directory. Every .py file should be
created with just a module docstring describing its purpose (pulled from the relevant
section of the architecture doc) — no implementation logic yet.

[paste the folder tree from Section 1 above]

Also create requirements.txt with: fastapi, uvicorn, langgraph, langchain-groq,
google-generativeai, pydantic, python-dotenv, sqlalchemy, asyncpg, alembic, pytest,
httpx.

Create .env.example listing every API key this project needs, with a comment on where
to get each one: GROQ_API_KEY, GEMINI_API_KEY, AGMARKNET_API_KEY, DATABASE_URL (your
Supabase Postgres connection string — get this from your Supabase project's
Settings > Database page after creating a free project at supabase.com).

Do not write any business logic. Just scaffold + dependencies file + env template.
```

**Verify:** open the file tree yourself and check it matches Section 1 above. Fill in your real `.env` yourself — never let the agent see or commit real keys.

---

## Step 1 — Database schema + Pydantic models

**Prompt:**
```
Using Section 9 (Core Data Schema) of the architecture doc, implement the Pydantic
models in app/models/: FarmProfile, FieldProfile, DecisionRecord (including
agent_outputs, arbitration_log, recommendations, farmer_feedback), and QASession.

Then implement app/db/database.py and app/db/repository.py with basic CRUD functions
for FarmProfile and FieldProfile, using PostgreSQL via SQLAlchemy (async, asyncpg
driver) connecting to my Supabase DATABASE_URL. Keep FarmProfile and FieldProfile as
proper relational tables with a foreign key, and store DecisionRecord's agent_outputs
and arbitration_log fields as JSONB columns so they stay flexible. Set up Alembic for
migrations.

Write a small script that creates one test farm and one test field, saves it, reads it
back, and prints the result so I can confirm the DB layer actually works end to end.
```

**Verify:** the printed read-back output should show your test data exactly as you'd expect. If it errors, don't move on — ask Antigravity to fix it and re-run until you see clean output.

---

## Step 2 — Weather Fetch Tool + Phenology/GDD Calculator

**Prompt:**
```
Implement app/tools/weather_tool.py using the Open-Meteo API (no key required) —
Section 5 of the architecture doc. It should take lat/lng and return a 7-day forecast
plus daily temperature data, tagged with { fetched_at, ttl_seconds: 3600, is_stale }
per the freshness schema in Section 7.

Then implement app/tools/phenology_tool.py — a GDD (Growing Degree Days) calculator
per Section 4.4, using crop-specific base temperatures (store these in
reference_data/gdd_base_temps.json for at least wheat, rice, cotton, and tomato).

Write a test that fetches weather for [a real Indian district, e.g. Guntur, Andhra
Pradesh] and computes the current growth stage for a wheat crop sown 45 days ago.
Print the actual forecast data and the computed stage.
```

**Verify:** check the printed weather data looks like a real forecast (not a stub/mock), and that the GDD stage output is a real stage name, not a placeholder.

---

## Step 3 — FAO Water + ICAR Nutrient lookup tools

**Prompt:**
```
Implement app/tools/fao_water_tool.py and app/tools/icar_nutrient_tool.py per Section 5.
Populate reference_data/crop_water_requirements.json and
reference_data/nutrient_requirements.json with real FAO crop water requirement values
and ICAR stage-wise NPK requirement values for wheat, rice, cotton, and tomato — cite
where these numbers came from in a comment at the top of each JSON file.

Each tool takes crop_type + computed_stage and returns the water/nutrient requirement
for that stage. Write a test showing the output for wheat at the "flowering" stage for
both tools, printed clearly.
```

**Verify:** check the reference data values look like real agronomic figures, not made-up round numbers — this matters because these tools are the credibility backbone of your Soil & Crop Health Agent.

---

## Step 4 — Agmarknet + Government Scheme tools

**Prompt:**
```
Implement app/tools/agmarknet_tool.py using the data.gov.in Agmarknet API (Section 5) —
fetch current mandi price for a given crop + state/district. Tag output with
{ fetched_at, ttl_seconds: 86400, is_stale } per Section 7 — Agmarknet updates daily,
never claim real-time.

Implement app/tools/scheme_lookup_tool.py against a curated static dataset in
reference_data/government_schemes.json — include PM-KISAN, PMFBY crop insurance, and
at least one Andhra Pradesh state scheme, matched by crop_type/state/risk_context.

Write a test fetching today's mandi price for [a real crop, e.g. cotton] in Andhra
Pradesh, and the relevant schemes for a cotton farmer. Print both outputs.
```

**Verify:** if Agmarknet's response format is messy (Section 12 flags this as a known risk), have Antigravity show you the *raw* response before normalization so you can sanity-check what you're actually parsing.

---

## Step 5 — Agronomic Risk Model + Yield-Loss tools

**Prompt:**
```
Implement app/tools/risk_model_tool.py per Section 5 — use the Smith Period/BLITECAST
formula (documented publicly for potato late blight: consecutive hours of >90%
humidity combined with 10-24°C temperature) as the reference implementation, plus a
generic humidity-temperature band rule for other fungal risks. Cite the source formula
in a code comment — do not invent thresholds.

Implement app/tools/yield_loss_tool.py using reference_data/yield_loss_tables.json —
populate with published yield-loss-by-severity-and-stage estimates, labeled clearly as
estimates in a comment.

Write a test using the exact humidity/temperature scenario from architecture doc
Section 6.2 (72 consecutive hours >90% humidity, 10-24°C) and confirm the tool outputs
"high risk" as documented. Print the result.
```

**Verify:** this is your first real correctness test against the doc's golden scenario — the output must say "high risk," not just run without error. If it doesn't match, this is a real bug, not a formatting nitpick.

---

## Step 6 — Vision Agent (Gemini Vision)

**Prompt:**
```
Implement app/agents/vision_agent.py per Section 4.2 — takes an uploaded leaf/plant
image, calls Gemini Vision with a structured-JSON prompt, returns
{ condition, confidence, affected_area_pct, likely_causes[] }. If confidence < 60%,
return "inconclusive" rather than forcing a guess.

Write a test that sends a real sample leaf-disease image (download a few sample images
from PlantVillage's public dataset if none exists locally) and prints the actual
classification output and confidence score.
```

**Verify:** check the confidence score and condition genuinely correspond to what's in the test image — don't just check that JSON came back.

---

## Step 7 — Soil & Crop Health Agent

**Prompt:**
```
Implement app/agents/soil_crop_health_agent.py per Section 4.3 — this is a reasoning
agent (use Groq Llama) that calls the Phenology tool, FAO water tool, and ICAR nutrient
tool, then reasons over both water and nutrient status together (e.g. "moisture is
adequate but nitrogen is deficient at this stage — prioritize fertilizer over
irrigation this week").

Write a test with a field where soil moisture is fine but nitrogen is low, and print
the agent's actual reasoning output — confirm it correctly prioritizes nutrient over
irrigation, not just lists both facts separately.
```

**Verify:** read the actual reasoning text — does it make a real prioritization judgment, or just concatenate the two tool outputs? If it's just concatenating, ask Antigravity to strengthen the prompt so it genuinely reasons.

---

## Step 8 — Risk & Yield Impact Agent

**Prompt:**
```
Implement app/agents/risk_yield_impact_agent.py per Section 4.4 — calls the risk model
tool and yield-loss tool, reasons over both to produce a combined risk + estimated
yield impact statement.

Run this against the golden test set you'll build in Step 13 (Section 6.2) — for now,
just confirm it works with the same high-humidity scenario from Step 5 and prints a
combined risk + yield-impact statement, not just the raw risk score.
```

**Verify:** the output should read like a judgment ("high blight risk, estimated 15-20% yield loss if untreated"), not just pass through the tool's raw number.

---

## Step 9 — Market & Economic Advisory Agent

**Prompt:**
```
Implement app/agents/market_economic_agent.py per Section 4.5 — calls the Agmarknet
tool and scheme lookup tool, reasons over both (e.g. flags relevant insurance schemes
when risk context is high).

Test with the cotton/Andhra Pradesh scenario from Step 4 and print the combined
market + scheme output.
```

**Verify:** confirm scheme relevance actually reflects the risk/crop context passed in, not a static list regardless of input.

---

## Step 10 — Orchestrator (LangGraph wiring)

**Prompt:**
```
Implement app/graph.py using LangGraph's StateGraph per Section 3 — wire the
Orchestrator to dispatch to Vision, Soil & Crop Health, Risk & Yield Impact, and
Market & Economic Advisory agents according to the dependency structure in Section 3
(e.g. skip Vision if no photo uploaded).

Write a full end-to-end test: a field profile + a sample leaf photo, run through the
whole graph, and print each agent's output as it completes, in order.
```

**Verify:** watch the actual execution order — does Vision run in parallel with Weather-dependent agents like the diagram shows, or is everything running sequentially when it shouldn't be? This is worth actually checking, not assuming.

---

## Step 11 — Recommendation Synthesizer & Conflict Arbitrator

**Prompt:**
```
Implement app/agents/synthesizer_arbitrator.py per Section 8 — this is the most
important agent to get right. Implement:
1. Conflict detection between agent outputs
2. The three priority tiers (crop-loss prevention > resource-efficiency > convenience)
3. Confidence-weighted resolution (e.g. only override on a >70% confidence signal)
4. The arbitration_log schema exactly as shown in Section 8.3

Then create tests/golden_scenarios/conflict_scenarios.json with the two example
scenarios from Section 8: (1) irrigation-vs-incoming-rain direct contradiction, and
(2) fertilizer-vs-price-dip resource competition. Run both through the arbitrator and
print the actual arbitration_log output for each — I need to see conflict_detected,
conflicting_agents, resolution_tier, and resolution_explanation for both scenarios.
```

**Verify:** this is the single most important check in the whole build. Read the `resolution_explanation` for both scenarios — does it actually match the logic described in Section 8, or did it just pick one output arbitrarily? Don't move forward until this is right.

---

## Step 12 — Conversational Q&A Agent

**Prompt:**
```
Implement app/agents/qa_agent.py per Section 4.7 — RAG over a DecisionRecord's full
content (agent_outputs + arbitration_log + recommendations), answering follow-up
questions scoped strictly to explaining that decision, not open-domain farming advice.

Test with the decision record from Step 10, ask "why did you prioritize fertilizer
over irrigation?" and print the actual answer — confirm it references the real
reasoning from Step 7's output, not a generic answer.
```

**Verify:** the answer should cite specifics from your actual decision record (numbers, thresholds), not a vague generic response.

---

## Step 13 — Golden test set + evaluation scripts

**Prompt:**
```
Per Section 6 of the architecture doc, create tests/golden_scenarios/risk_scenarios.json
with 15-20 hand-constructed scenarios derived from the Smith Period/BLITECAST
literature, each with an expected risk level.

Implement evaluation/run_golden_tests.py to run all scenarios through the Risk & Yield
Impact Agent and output a pass/fail table with actual vs expected results.

Implement evaluation/run_ablation.py to run one full decision end-to-end with each
agent disabled in turn, and print how the final recommendation set changes each time.

Run both scripts now and show me the actual results tables.
```

**Verify:** this is your resume-quality artifact — check the pass rate is realistic (not suspiciously 100%, which usually means the test scenarios were written to match the code rather than the other way around).

---

## Step 14 — Routers + API endpoints

**Prompt:**
```
Implement app/routers/ (farms, fields, decisions, qa, feedback) as FastAPI routes
wiring together everything built so far. Add app/main.py tying routers together with
FastAPI's auto-generated /docs (Swagger UI) enabled.

Run the server and confirm /docs loads with all endpoints listed and testable.
```

**Verify:** open `/docs` in your browser yourself — this becomes your temporary frontend for testing everything before you build the real UI.

---

## Step 15 — Deployment prep

**Prompt:**
```
Prepare this backend for deployment to Render per Section 10 of the architecture doc —
create a render.yaml or equivalent, a Procfile if needed, and confirm environment
variables are read from Render's env settings, not hardcoded. Walk me through what each
deployment config file does before running the actual deploy.
```

**Verify:** ask it to explain the deploy config in plain language — you'll want to be able to describe this flow yourself in an interview.

---

## After this: frontend

Once Step 14's `/docs` UI lets you exercise every endpoint with real, correct output, you're ready to move to the frontend — building it against agent outputs you've already confirmed are correct, not guesses.
