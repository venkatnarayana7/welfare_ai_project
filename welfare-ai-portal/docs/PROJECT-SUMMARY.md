# Welfare AI Framework — project summary

**A Retrieval-Augmented Multilingual Conversational AI Framework for Personalized Welfare Scheme Recommendation and Citizen-Centric Public Service Delivery.**
A citizen asks about welfare schemes in English or Telugu and gets an answer that is written only from verified official documents, with every
statement cited, plus a rule-based eligibility check that says what is met, what is not, and what the citizen must still confirm.

## Current Windows launch modes

- START-WELFARE-AI.bat runs hybrid retrieval and live Groq generation. The external model receives the typed question, selected official passages and derived checks. Do not enter identifying details.
- START-WELFARE-AI.bat --search keeps retrieval offline. Both modes use the same 23-document snapshot, 875 indexed passages and 16 schemes.
- Default local mode checks registered government links every 24 hours while open or when next launched. Updated files wait for review in storage/local-updates.
- Live generation uses a fixed collection of documents. Administrators must check for new editions before presenting the results as current.

## What was built (against the papers' architecture)

| Paper module | Where it lives | State |
|---|---|---|
| Citizen interface (full-screen chat, language switch, accessibility, optional details, scheme directory) | `app/`, `components/` (Next.js 16, Tailwind 4) | done |
| Authentication, roles, audit log, rate limit | `backend/app/api/v1/auth.py`, `security.py`, `audit.py`, `ratelimit.py` | done |
| Document ingestion, versions, verification, admin console | `backend/app/ingest/`, `/admin` | done; 32 documents, 24 verified |
| Chunking, embeddings, hybrid retrieval (pgvector + full-text), weak-evidence guard | `backend/app/rag/` | done, measured |
| Eligibility engine: 16 schemes, 49 rules, each with a source quote | `backend/app/eligibility/`, `data/schemes/rules.yaml` | done, measured |
| Answer writer (Groq open model) + grounding validator + fallbacks | `backend/app/llm/` | done, measured |
| Multilingual: Telugu question translated for search, Telugu cards and answers | `backend/app/llm/translate.py`, `app/localize.py` | done; Telugu wording needs human review |
| Evaluation sets and reports | `data/eval/`, `kaggle/` | done; embedding comparison run on Kaggle (e5-small kept) |
| Deployment | `docker-compose.prod.yml`, `Dockerfile.web`, `deploy/Caddyfile`, `docs/DEPLOYMENT.md` | optional, undeployed |

## How a question is answered

1. The question is checked: a scheme we hold no verified document for is refused by name (it is never answered from a different scheme).
2. The question is rewritten as a short English search query worded like the documents ("how much does it pay" becomes "financial benefit amount per year"; a Telugu question is translated at the same time). Only the question text leaves the machine. Both the rewrite and the original question are searched and merged.
3. Hybrid search over **verified** documents only; passages the question does not really match are dropped (weak-evidence guard).
4. The rule engine checks the citizen's saved/typed details against each scheme's rules: eligible / possibly eligible / not eligible / need more information. The strongest outcome is "possibly eligible"; legal eligibility is never claimed.
5. The model writes a short answer from the numbered passages and the eligibility results. A validator rejects it unless every citation exists, every number appears in the cited evidence, statements are cited, it does not say "you are eligible", and it is in the right language. Up to two retries, then the cited passages are shown instead.
6. The citizen sees the answer (appearing word by word) with clickable citations, the scheme cards, the sources, and a notice that an AI model wrote the wording. New Chat clears the on-screen conversation and optional profile details.

Privacy: the question is sent as typed along with selected public passages and derived checks. No separate account or raw profile is sent.

## Results against the paper's targets

See `data/eval/EVALUATION.md` for the full table and limits. In short: retrieval Recall@5 0.909 and Precision@5 0.779 (targets 0.85 / 0.75), eligibility
accuracy 261/261 on the logic cases, citation coverage 1.000, groundedness 0.985, P95 latency 7.3 s, out-of-scope refusal 11/11, and an answer failure rate of 1.8%
(target under 2%; met narrowly after a third rewrite attempt was added, and within the noise of a 55-question set). The embedding-model comparison was run on Kaggle: e5-large and bge-m3 reach dense Recall@5 0.923
against 0.865 for the e5-small in use; e5-small was kept (CPU-friendly, no migration), with e5-large as the upgrade path (`data/eval/EMBEDDINGS.md`).

## Five-minute demo with the full Docker backend

The local rules demo only shows the packaged scheme cards, rule checks and source links. The retrieval and AI metrics below and in the evaluation files apply to the original full backend.

1. Home page → switch to తెలుగు and back (every text changes).
2. Open the assistant, ask **"How many days of guaranteed wage employment does a rural household get under the VB-G RAM G Act?"** → cited answer, click [1].
3. Open **Your details**, choose farmer · rural · Andhra Pradesh · age 45, ask **"Which schemes can I get?"** → ranked cards with what is met and what to check yourself.
4. Ask in Telugu: **వీధి వ్యాపారులకు రుణం ఎంత లభిస్తుంది?** → answer in Telugu, cited to the English document.
5. Ask **"How do I apply for a passport?"** → honest refusal ("I can't verify an answer from official sources yet").
6. Open /schemes, filter by sector, and ask about a scheme. Administration is separate at /admin.

## Known limits and what is still open

- Needs a Telugu speaker to review `data/schemes/rules.te.yaml` (machine translated) before real citizens use it.
- Documents still missing: the July 2026 VB-G RAM G rules (the Act's own text is now loaded), clean PMEGP guidelines, current PM Internship guidelines. Questions on them are refused, which is the intended behaviour.
- The answer model is a free Groq key: fine for a demo, rate-limited for public use; the free large-model quota (about 200K tokens/day) caps how often the evaluation can be re-run.
- Eligibility uses only the five factors of the papers (age, occupation, income band, location, social category); other conditions are "please check" items.
- The Kaggle embedding comparison is done (`kaggle/welfare-ai-embedding-comparison.ipynb`); nothing was trained on the laptop. Switching to e5-large would need a migration, new thresholds and a re-run of both evaluations.
- Rotate the Groq API key after the capstone (it was shared in chat).
