# FitForge: AI-powered fitness & nutrition platform

A full-stack fitness and nutrition app built with React 19 + MUI, FastAPI, async SQLAlchemy, PostgreSQL (Neon-ready), Redis, an ARQ worker and OpenAI or Gemini.

Its core design rule: **the AI suggests and the code checks.** Catalogue-backed calories, macros and targets come from the food database and tested formulas. For foods missing from the catalogue, the AI can provide a clearly labelled, user-confirmed nutrition estimate with a calorie range. The language model also identifies foods in photos, proposes meals (restricted to your own foods) and picks which data tools to call.

## What works

| Area | Implemented |
|---|---|
| Auth | Register/login, 15-min access JWT kept in memory, httpOnly refresh cookie with **rotation + reuse detection** (a stolen refresh token kills the whole session family), per-user data isolation on every query |
| Onboarding | 5-step wizard covering body, goal, lifestyle, equipment, schedule, diet pattern, allergies, restrictions, available/preferred/disliked foods, budget and cooking time. It then generates a fitness profile, a workout plan, a meal plan and reminders |
| Calculations | BMI; Mifflin-St Jeor BMR; TDEE with activity and occupation; goal-based deficit/surplus (capped); calorie floor; protein on a reference weight for BMI ≥ 30; body-fat **range** (Relative Fat Mass with waist, else Deurenberg); water target. Every estimate is labelled as one |
| Dashboard | Body metrics, today's nutrition vs targets, water tracker, activity with **estimated vs measured burn kept separate**, charts for weight (7-day trend), intake vs target, weekly deficit/surplus and workout consistency, measurement changes, strength progress |
| Food logging | (A) search + quantity in g/ml/household units (katori, piece, slice…); (B) **photo → vision model → DB-matched items with gram and kcal ranges → user review**; (C) photo + exact known quantities that override the guesses; (D) **AI nutrition estimate for an unlisted food**, with a portion-specific macro/calorie range and user confirmation (saved as an estimated diary snapshot, not a verified catalogue food); Open Food Facts barcode lookup (cached in Redis); custom foods, recipes, saved meals |
| Meal plans | Daily/weekly plans built **only from the user's available foods**, filtered by diet/allergies/dislikes, with portions solved in code to hit targets; honest notes when the pantry can't reach the protein target; replace a meal with similar-nutrition alternatives, swap ingredients, scale portions, log to the diary, save |
| Calorie budget | Weekly budget with remaining allowance and a suggested daily target (each day's cut is capped at 15% / 300 kcal and never goes below the floor; leftovers are absorbed, not "paid back"); event planning ("wedding on Saturday"); monthly surplus/deficit history |
| Workouts | 10 plan types × splits by days/week × equipment × experience × session length; recovery days; progression rules; switch plans (old ones archived); edit any day; log sessions with a rest timer; history (paginated); per-exercise progress charts (best set, Epley e1RM); personal records; templates |
| Cardio & steps | Walking, running, cycling, skipping, treadmill, other. Speed/pace derived from distance; calories from MET × weight × time (labelled as estimates); manual steps with a 14-day chart |
| AI coach | Tool-calling loop over 8 read-only tools (diary, targets, weight trend, weekly budget, training, plateau analysis, food suggestions from your pantry, exercise alternatives). Guardrails in the system prompt; daily rate limit; full call/cost audit table |
| Reports | Weekly/monthly reports (weight, est. body-fat change, avg kcal/protein, consistency, strength, cardio, steps, goal completion) and A-vs-B comparison of any two periods |
| Lessons | 61-exercise library with steps, tips, common mistakes and equipment, plus beginner guides (written content, not AI) |
| Reminders | Meals, water, workouts, activity, weigh-ins, weekly review. Defaults come from your schedule; browser notifications fire while the app is open |
| Engineering | Modular domains (router → service → pure engine), Pydantic validation, consistent JSON errors, structured JSON logs with request IDs, Alembic migrations, ARQ background jobs (falls back to in-process if Redis is down), Docker Compose, GitHub Actions CI, light/dark theme, responsive layout |

### Clearly marked as planned (not faked)
- **Automatic step counting**: browsers can't read the phone's step sensor. Manual entry works today; Android Health Connect / Apple HealthKit sync needs a native mobile wrapper.
- **Push reminders when the app is closed** (Web Push or mobile). Today reminders fire while a tab is open.
- **RAG/pgvector**: not needed, because the coach uses structured tool calls over relational data (more accurate for numbers). pgvector would suit semantic search over lesson content later.

## Architecture

```
React SPA (Vite, MUI, React Query, Redux Toolkit, Recharts)
        │  /api  (same origin via Vite proxy / nginx → httpOnly refresh cookie)
FastAPI ── domains/: auth · profile · metrics · nutrition · budget · training · ai · analytics · reminders
   │          each: router (HTTP) → service (DB) → pure engine (calculations, planner, budget) ← unit-tested
   ├── PostgreSQL / Neon (24 tables, Alembic, pg_trgm fuzzy food search)
   ├── Redis (Open Food Facts cache, AI rate limits, job queue)
   ├── ARQ worker (AI meal-plan generation; job status polled by the client)
   └── LLM gateway (plain REST: OpenAI-compatible or Gemini; JSON-schema structured output; mock provider)
```

Key decisions:
- **Redux vs React Query:** Redux holds only session/UI state (access token in memory, theme). All server data lives in React Query's cache.
- **Food snapshots:** diary rows copy nutrients at log time, so later food-DB edits never rewrite history.
- **AI meal plans:** the JSON schema's `slug` field is an `enum` of the user's allowed foods, so the model *can't* invent foods. Code then validates every item, sizes portions and computes macros. Invalid meals fall back to the rule-based planner.
- **Photo logging:** the model returns names + gram *ranges*; names are fuzzy-matched (pg_trgm) to the DB; nothing is saved until the user confirms. Images are downscaled and re-encoded, which strips EXIF/GPS.
- **Mock AI provider:** the whole app (including photo logging and the coach) works offline for demos and tests.

## Run it locally (no Docker)

Prereqs: Python 3.12+, Node 20+, PostgreSQL 14+ (or Neon), Redis (optional).

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # set DATABASE_URL + JWT_SECRET (openssl rand -hex 32)
alembic upgrade head          # creates all tables (+ pg_trgm)
python -m app.seed            # 81 foods + 61 exercises
uvicorn app.main:app --reload # API docs: http://localhost:8000/api/docs
arq app.workers.worker.WorkerSettings   # optional, in another terminal (AI jobs)

# frontend
cd ../frontend
npm install
npm run dev                   # http://localhost:5173 (proxies /api to :8000)
```

### Using Neon
1. Copy the connection string from the Neon console.
2. Change `postgresql://` to `postgresql+asyncpg://`, and replace `?sslmode=require&channel_binding=require` with `?ssl=require`.
3. Put it in `backend/.env` as `DATABASE_URL=...`. If you use the **pooled** host (`-pooler`), also set `DB_DISABLE_PREPARED_STATEMENTS=true`.
4. `alembic upgrade head && python -m app.seed`. Neon supports `pg_trgm`, which the migration enables.

Never commit `.env`; it's in `.gitignore`.

### Turning on real AI
In `backend/.env`: `AI_PROVIDER=openai` + `OPENAI_API_KEY=...` (or `gemini` + `GEMINI_API_KEY`). Model names are configurable (`OPENAI_MODEL`, `OPENAI_VISION_MODEL`, `GEMINI_MODEL`); check the provider's current model list. Keys stay on the server and are never sent to the browser.

## Docker
```bash
cp backend/.env.example backend/.env    # set JWT_SECRET
docker compose up --build               # http://localhost:8080
```

## Tests
```bash
cd backend && pytest -q        # 41 tests: formulas, budget engine, plan generator, meal planner,
                               # LLM gateway (fake transport), and API flows incl. auth rotation & data isolation
python scripts/e2e_smoke.py    # UI end-to-end via Playwright (needs API + Vite running)
```

## Data sources & disclaimers
- Food values are approximations from USDA FoodData Central and IFCT 2017. For broader Indian coverage, import the open **Indian Nutrient Databank** (1,095 foods, 1,014 recipes).
- Calorie, body-fat and burn figures are population-formula **estimates**, and the UI says so wherever they appear. The app does not give medical advice.
