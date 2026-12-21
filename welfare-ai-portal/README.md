# Welfare AI Framework

A bilingual welfare scheme directory and assistant. Citizens use the portal as guests. Only administrators sign in.

## Stack (Tech Stack DRD §3 — "Frontend")

| Concern | Choice |
|---|---|
| Framework | Next.js 16 (App Router) + React 19 |
| Language | TypeScript (strict) |
| Styling | Tailwind CSS v4 |
| Icons | lucide-react (+ two hand-drawn SVGs: logo mark, accessibility glyph) |
| Fonts | Open Sans + Noto Sans Telugu, self-hosted via `next/font/local` (SIL OFL) |

## Quick start (Windows, one click)

Double-click **START-WELFARE-AI.bat** and keep the window open. The browser opens on this PC. No login or Docker is needed. See START-HERE.txt for offline options and setup. The default mode checks registered government PDFs daily while running and catches up on launch. Changes wait for review in storage/local-updates alongside report.json.

## Local search without Docker

With the Python environment from START-HERE.txt and the bundled PDF inbox, run
`START-WELFARE-AI.bat --search`. The first launch needs npm access if the embedded
database packages are absent. For a fresh checkout download the pinned model
from the repository root using the backend Python environment.

```powershell
backend\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('intfloat/multilingual-e5-small',revision='614241f622f53c4eeff9890bdc4f31cfecc418b3',local_dir='storage/e5',allow_patterns=['*.json','model.safetensors','sentencepiece.bpe.model'],ignore_patterns=['onnx/*','openvino/*'])"
npm ci --prefix backend/pg-local --ignore-scripts
npm run build
node start-portal.mjs --search --smoke
```

The local server uses a new in-memory PostgreSQL instance on loopback for each run.
It imports 23 editions from the project's documented source register using the hashes in
`data/schemes/retrieval-sources.json`, rechecks all quotes and uses the normal hybrid
search and eligibility pipeline. This reproduces a packaged snapshot and does not
certify that government guidance is current. No live document statuses change.
The local server caches passage vectors on disk and temporarily keeps query rewrites in memory. It does not save conversations. The main launcher sends the typed question, relevant passages and derived results to Groq. For a live test, run `START-WELFARE-AI.bat --smoke`. To repeat the retrieval benchmark, run `python -m app.local_search --eval` in the backend environment. Use Docker for the full multi-user deployment.

For backend tests, run `python -m pytest -q -rs` under backend with the virtual
environment active. The three pgvector checks use PostgreSQL when available and
fall back to the installed embedded runtime. Set `WELFARE_TEST_PGLITE=1` to
select the latter explicitly. Both paths run the original migrations and assertions.

## Documentation

| File | What it is |
|---|---|
| `docs/01-Website-Screen-Documentation.pdf` | Home screen element by element, states, responsive layout, content sources, code map, what remains |
| `docs/02-Project-Progress-Report.pdf` | Early snapshot (Phase 1). It is out of date: for the finished state read `docs/PROJECT-SUMMARY.md` and `data/eval/EVALUATION.md` |
| `docs/PROJECT-SUMMARY.md` | What was built, results against the papers' targets, limits, five-minute demo |

## Run (any OS)

Backend services (PostgreSQL + pgvector, Redis, FastAPI) — needs Docker:

```bash
docker compose up -d --build      # API http://localhost:8000/docs , readiness http://localhost:8000/health
```

Website:

```bash
npm install
npm run dev      # http://localhost:3000  (the chat screen needs the backend above)
npm run build && npm start
```

Backend tests (no Docker needed, they use a throwaway SQLite file):

```bash
cd backend
py -3 -m venv .venv && .venv\Scripts\pip install -r requirements.txt     # first time only
.venv\Scripts\python -m pytest -q
```

Optional: put `ADMIN_EMAIL` / `ADMIN_PASSWORD` in the environment before `docker compose up` to create the first administrator (then sign in at `/admin/sign-in`). Deploying to a server: `docs/DEPLOYMENT.md`.

## Build progress (Tech Stack DRD §13 roadmap)

| Phase | Status |
|---|---|
| 1 Foundation — Docker, schema, auth, UI shell | **Done**: FastAPI + 11-table schema (pgvector) + JWT/RBAC auth + Redis rate limit + Docker Compose + Alembic migrations + admin sign-in + chat screen |
| 2 Corpus — 10–30 verified scheme documents | **Done**: manifest, parse (PyMuPDF + quality gate), checksum, versioning, admin upload/ingest/sources API, CLI. 32 official documents across all 6 sectors: **24 verified** (including the official text of the VB-G RAM G Act, 2025, the NHA guidelines for PM-JAY 70+ and the Ministry's NSAP guidelines), 1 parsed but held back (garbled PM Internship scan), 3 held for review by the quality gate, 4 old editions kept as superseded. Documents that could not be fetched from here (nic.in hosts did not resolve) are listed in `data/schemes/SOURCES.md` |
| 3 RAG — chunking, embeddings, retrieval, citations | **Done and measured**: Alembic migrations, section-aware chunker (355 chunks), hybrid search (pgvector + IDF-weighted full-text, rank fusion) with `multilingual-e5-small`, weak-evidence guard, cited passages in the chat. On the 66-question gold set over 24 verified documents: **Recall@5 0.909, Precision@5 0.779** (targets 0.85 / 0.75; 0.885 / 0.796 on the original 18 documents / 52 questions); Telugu→English recall 0.89. Details, misses and limits: `data/eval/RESULTS.md` |
| 4 Eligibility — rule schema, matching, ranking | **Done and measured**: 16 schemes / 49 rules, each rule carrying an exact quote of a verified document (validator: 53/53 found); engine with the four states of the paper, ranking and targeted "what do I still need to tell you" questions; profile form now dropdowns; `GET /api/v1/recommendations`. **Accuracy 261/261 labelled decisions** (target 0.90) - what that does and does not show: `data/eval/ELIGIBILITY.md` |
| 5 Conversational AI — LLM answer + grounding validator | **Done and measured**: Groq `gpt-oss-120b` writes a short cited answer from numbered official passages and the rule engine's eligibility results; a validator checks citations, numbers, language and tone, retries once, else falls back to cited passages; refuses unverified schemes; full-screen Claude-style chat screen. **Citation coverage 1.000, groundedness 0.985, out-of-scope refusal 11/11, P95 7.3 s** (targets 0.95 / 0.90 / refuse / 5-8 s); failure rate 1.8% (1/55) vs < 2% target after a third rewrite attempt was added on 2 Dec 2026 (within the noise of a small set). Details and limits: `data/eval/ANSWERS.md` |
| 6 Multilingual — Telugu | **Done**: a Telugu question is translated to an English search query (question text only) before the hybrid search, so Telugu questions find the English documents far more often; eligibility cards (summaries, conditions, "please check" items) show Telugu wording from `data/schemes/rules.te.yaml` (machine translated, **needs a Telugu speaker's review**); whole site and answers in Telugu. Effect measured in `data/eval/ANSWERS.md` |
| 7 UX and admin | Guest chat and eligibility checks, searchable scheme directory, administrator console at `/admin` |
| 8 Evaluation | **Done**: retrieval, eligibility and answer results with their limits are in `data/eval/` (`EVALUATION.md` is the summary). The embedding-model comparison was run on Kaggle on 22 Nov 2026 (`kaggle/`, `data/eval/EMBEDDINGS.md`): e5-large and bge-m3 0.923 vs e5-small 0.865 dense Recall@5; e5-small kept. Nothing was trained on the laptop |
| 9 Deployment | Optional configuration only, no public deployment. `docker-compose.prod.yml` (HTTPS entrance, private network, production secrets enforced), `Dockerfile.web`, `.env.production.example`, backup/update guide: `docs/DEPLOYMENT.md` |
| 10 Packaging | **Done**: `docs/PROJECT-SUMMARY.md` (what was built, results against the paper's targets, limits, demo script), this README, `START-HERE.txt` |

### Answer step (phase 5)

The answer is written by an open model served by Groq (`openai/gpt-oss-120b`) and then checked by a grounding validator before the citizen sees it.
Put the key in the git-ignored `.env` at the repo root (`GROQ_API_KEY=...`, see `.env.example`); `docker compose` passes it to the backend.
Without a key the chat falls back to showing cited passages.

```bash
cd backend
python -m app.llm.cli ask "How much does PM-KISAN pay?"        # one question end to end, with what the validator did
python -m app.llm.cli eval                                      # all gold questions with the real model (spends a little quota)
```

What goes to the model: the question, the numbered official passages and the derived eligibility results - never a name, e-mail, account id or raw profile record.
The chat tells the citizen when an AI model wrote the wording. The validator rejects an answer unless every citation exists, every number is in the evidence it cites,
statements are cited, it does not claim the citizen *is* eligible, and it is in the right language; it retries once, then falls back to the passages.

### Eligibility workflow (phase 4)

```bash
cd backend
python -m app.eligibility.cli validate    # every rule's quote must exist on its page of a verified document
python -m app.eligibility.cli load        # validate, then write the rules to the database
python -m app.eligibility.cli evaluate '{"age": 32, "occupation": "farmer", "location": "Andhra Pradesh", "area_type": "rural"}'
python -m app.eligibility.cli cases       # accuracy on data/eval/eligibility_cases.yaml
```

Rules live in `data/schemes/rules.yaml` (kind `require` / `exclude` / `support` / `verify`). A rule only says "not eligible" when a verified document states a condition the five-factor profile can check; everything else is a "please check" item.

### Retrieval workflow (phase 3)

```bash
cd backend
python -m app.rag.cli index [--rebuild]   # chunk + embed every VERIFIED document into pgvector
python -m app.rag.cli search "how much does PM-KISAN pay?" -k 5
python -m app.rag.cli eval                # Recall@K / Precision@K on data/eval/retrieval_gold.yaml (labels are validated first)
alembic upgrade head                      # schema migrations (also applied automatically at backend start)
```

Set `EMBEDDING_PROVIDER=hash` to run everything offline with the lexical stand-in (tests, baselines). Host-side commands connect to `127.0.0.1`, not `localhost` (on this Windows setup `localhost` costs ~90 s per connection).

### Corpus workflow (phase 2)

```bash
cd backend      # virtual environment active, docker compose up -d running
python -m app.ingest.cli status      # manifest vs inbox folder vs database
python -m app.ingest.cli fetch       # download missing files from their official URLs (size-checked)
python -m app.ingest.cli ingest      # parse + register (checksum, versions, quality check)
python -m app.ingest.cli show <id>   # parse report and first lines, to compare with the official site
python -m app.ingest.cli verify <id> # a person confirms it matches the official source
```

A document is `parsed` after ingestion and only becomes `verified` when a person confirms it; only `verified` documents will feed retrieval.
A new edition of the same document is kept as a separate version and supersedes the old one when it is verified.

The chat API (`POST /api/v1/chat`) returns a cited, validated answer (or the cited passages, or the grounding guard's "cannot verify" when nothing relevant is found). `backend/app/pipeline.py` is the single place the steps are wired together.

## Structure

```
backend/                FastAPI service (Python)
  app/main.py           app, /health, request-id + latency middleware
  app/models.py         the 11 entities of DRD §5 (PostgreSQL + pgvector)
  app/api/v1/           auth · profile · chat · recommendations · admin routers
  app/ingest/           extract (PDF/HTML/text) · service (versioning) · manifest · cli
  app/rag/              chunker · embedder · indexer · retrieval (hybrid) · evaluate · cli
  app/llm/              client (Groq) · prompt · validate (grounding checks) · answer (retry + fallbacks) · translate (Telugu -> English query) · cli
  app/localize.py       Telugu wording of the eligibility cards (data/schemes/rules.te.yaml)
  app/eligibility/      rules (loader) · engine (match + rank) · store (validate quotes, DB sync) · cases · cli
  app/vocab.py          controlled values for the five eligibility factors
  migrations/           Alembic: 0001 baseline, 0002 retrieval indexes, 0003 eligibility rules
  app/pipeline.py       the chat pipeline: guard -> translate -> retrieve -> eligibility -> written answer -> validator
  app/security.py · deps.py · ratelimit.py · audit.py
  tests/                pytest ( the model is always a fake in tests; retrieval tests use a throwaway PostgreSQL database)
data/schemes/           manifest.yaml (official sources) · rules.yaml (eligibility rules) · SOURCES.md · inbox/ (downloaded PDFs, not in git)
data/eval/              retrieval_gold.yaml (52 labelled + 11 out-of-scope questions, English + Telugu) · RESULTS.md · eligibility_cases.yaml (261 labelled decisions) · ELIGIBILITY.md · ANSWERS.md · EMBEDDINGS.md · EVALUATION.md
kaggle/                 chunks.json + gold.json + embedding_comparison.py (run on Kaggle)
storage/                original files + parsed text (not in git)
docker-compose.yml      development: db (pgvector) · redis · backend
docker-compose.prod.yml production-style: + website image + HTTPS entrance (deploy/Caddyfile)
app/
  layout.tsx            fonts, metadata, LanguageProvider
  page.tsx              TopBar → Hero → StatsBar (+ AccessibilityWidget)
  globals.css           design tokens + rem scaling model
  chat/                 real chat screen (components/chat/ChatScreen.tsx)
  schemes/              searchable bilingual directory
  admin/                administrator console (documents)
components/
  layout/  TopBar · LanguageSwitcher · LanguageProvider · Logo · SiteHeader · PrimaryNav · HeaderActions
  home/    Hero · SearchBox · StatsBar
  chat/    ChatScreen
  a11y/    AccessibilityWidget
lib/
  api.ts                typed client for the backend (/api/v1 is proxied by next.config.ts)
  content.ts            English copy + data, each block annotated with its source document
  copy.te.ts            Telugu copy (same structure); copy.ts assembles English + Telugu
  copy-types.ts         the shape every language must provide
  useDismiss.ts         outside-click / Esc handling for popovers
```

## Scaling model

The reference is a 1920 × 1000 desktop view. All sizes are `rem` with 1rem = 16px of that canvas, and the root font
size follows the viewport (`100vw / 120`, clamped). The page keeps identical proportions at any desktop width — 1:1 at
1920px, the two-thirds view of the screenshot at 1280px. Below 1024px it switches to a mobile layout (hamburger menu,
stacked search, 2-column stats). The accessibility button multiplies the root size (90–130 %) and offers a high-contrast mode.

## Current portal behavior

- The directory and homepage counts use GET /api/v1/schemes. A dash means the service is unavailable or loading.
- Citizens can start a chat and enter optional details without registering. New Chat clears the draft, messages and details in the page. Full mode stores anonymous messages in PostgreSQL. The local demo does not store conversations.
- Admin authentication is available in full mode. Existing user records are preserved. Citizen registration and new citizen logins are disabled.
- Review Telugu wording with a native speaker before public release.
