# Evaluation summary (roadmap phase 8)

## Local portal check on 15 December 2026

The Windows embedded PostgreSQL run loaded 23 packaged editions and 875 passages.
All 66 retrieval labels resolved. Recall@5 was 0.909, Precision@5 was 0.788 and
MRR was 0.602. English recall was 0.895 across 57 questions and Telugu recall was
1.000 across nine. Reproduce with `python -m app.local_search --eval` in backend.

The live smoke test checks English and Telugu PM-KISAN answers through Next.js,
requires validated Groq responses with citations and tests refusal of a current
PM Internship stipend question. Run `node start-portal.mjs --groq --smoke` from
the project root with ports 3000 and 8000 free. This small check does not measure
overall answer quality, latency percentiles or service availability.

## Historical full evaluation

Every number below was measured on this project's own gold sets (written from the verified documents) and is reproducible with the command shown.
The sets are small. The paper's DRD lists these measures as targets; this is the evidence for them on a controlled 20-document corpus, not a
claim about real-world performance. One question is worth about 2 points (retrieval) or 4 points (Telugu answers).

| Stage | Measure | Result | Target | Met | Command / detail |
|---|---|---|---|---|---|
| Retrieval | Recall@5 | **0.909** (60/66, 24 documents; 0.885 on 18) | >= 0.85 | yes | `python -m app.rag.cli eval` · `RESULTS.md` |
| Retrieval | Precision@5 | **0.779** (0.796 on 18) | >= 0.75 | yes | same |
| Retrieval | Telugu recall@5 (direct, before translation) | 0.889 (8/9) | - | - | same |
| Eligibility | Accuracy on labelled decisions | **1.000** (261/261) | >= 0.90 | yes (logic only, see caveats) | `python -m app.eligibility.cli cases` · `ELIGIBILITY.md` |
| Eligibility | Rule quotes found in verified documents | 53/53 | - | - | `python -m app.eligibility.cli validate` |
| Answers | Citation coverage | **1.000** (53/53) | >= 0.95 | yes | `python -m app.llm.cli eval` · `ANSWERS.md` |
| Answers | Groundedness (first attempt) | **0.985** (67/68) | >= 0.90 | yes | same |
| Answers | Out-of-scope questions refused | **11/11** | refuse | yes | same |
| Answers | Latency P95 (retrieval to validated answer) | **7.3 s** (1.7 s on the earlier run; includes rewrite time) | <= 5-8 s | yes | same |
| Answers | Failure rate (fell back to cited passages) | **1.8%** (1/55, up to 3 attempts) | < 2% | yes, narrowly (7.3% in a run before the third attempt; one question changes it by 1.8 points) | same; 8 more questions got `NO_ANSWER` because retrieval did not find the page |
| Telugu | Validated AI answers (9 questions) | 6/9, 0 false refusals | - | - | `python -m app.llm.cli eval --lang te` · `ANSWERS.md` |
| Models | Embedding comparison, dense-only Recall@5 (e5 small/base/large, bge-m3, MiniLM) | e5-large and bge-m3 **0.923**, e5-small (in use) 0.865, e5-base 0.865, MiniLM 0.692 | - | - | run on Kaggle · `EMBEDDINGS.md`, `kaggle/` · kept e5-small; e5-large is the upgrade path |

## The three honest limits

1. **Targets unproven:** the answer failure rate was 1.8% on the latest run (target < 2%) but is within the noise of a 55-question set; the Telugu set is too small for a stable rate; the embedding comparison gain of the large models (about 3 questions) is within the noise of a 52-question set and was measured dense-only, so the portal still uses e5-small.
2. **The labels are mine.** I wrote the gold questions and eligibility cases from the documents, and also wrote the engine, so perfect scores on the
   eligibility cases show the code follows the specification, not that the specification matches every real-world case. A person should review
   `data/schemes/rules.yaml` and `data/schemes/rules.te.yaml` against the sources.
3. **Free-tier model.** Results come from one model (`gpt-oss-120b` on Groq's free tier). Run-to-run variation is a few points; the free quota (about 200K
   tokens a day for that model) limits how often the whole evaluation can be repeated. When the large model is out of quota the smaller fallback answers and fails the validator more often (an
   earlier run showed 8%), so a production deployment needs a paid key or a self-hosted model.

## What was not evaluated

- No user study with real citizens; no review of the answers by a welfare-scheme expert; no load test.
- No adversarial/prompt-injection test set beyond the unit tests (retrieved text is fenced as data, the validator rejects "you are eligible" claims and uncited numbers).
- Documents the corpus is still missing (the July 2026 VB-G RAM G rules, clean PMEGP guidelines, current PM Internship guidelines): questions on them are refused, which is the intended behaviour, but they limit usefulness. See `data/schemes/SOURCES.md`.

## Note on freshness

Answer-step, retrieval and failure-rate numbers were re-measured on 2 Dec 2026 after the query-rewrite change, the PMAY-Urban 2.0 guidelines and the third rewrite attempt (see the top of `ANSWERS.md`). The answer-step figures were measured on 19 documents / 55 questions; the official Act text was added afterwards and the answer step could not be re-run the same day (Groq's free daily quota was used up), so only retrieval was re-measured (66 questions, 24 verified documents, after the PM-JAY 70+ guidelines, a PM Internship note and the Ministry's NSAP guidelines were added). Eligibility numbers are unchanged (rules did not change). Refresh with `python -m app.llm.cli eval`.
