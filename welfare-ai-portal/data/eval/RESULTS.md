# Retrieval results (roadmap phase 3)

**Latest (2 Dec 2026, after the user supplied the Ministry's NSAP guidelines, October 2014, 56 pages, 110 chunks; 66 questions, 24 verified documents): Recall@5 0.909 (60/66), Precision@5 0.779, MRR 0.598 (English 0.895, Telugu 1.000). The one new miss is `nsap-sanction-time`: the 60-day rule is in the right document but outside the top five.**

**Before that (2 Dec 2026, later the same day):** with the NHA *Guidelines on expansion of AB PM-JAY to Senior Citizens of 70+* (18 pages) and the PIB PM Internship note of 21 Mar 2025 also verified and indexed, and five more gold questions, the 62-question result is **Recall@5 0.903 (56/62), Precision@5 0.787, MRR 0.585** over 23 verified documents (English 0.887, Telugu 1.000).

**Earlier on 2 Dec 2026:** after the PMAY-Urban 2.0 Scheme Guidelines (MoHUA, 112 pages, 282 chunks) and the official text of the VB-G RAM G Act (37 pages, 88 chunks) were verified and indexed, and five questions about them added to the gold set,
the 57-question result is **Recall@5 0.895 (51/57), Precision@5 0.782, MRR 0.583** over 20 documents (English 0.875, Telugu 1.000). The older figures below were measured on 18 documents / 52 questions.

Measured 2026-11-21 on `retrieval_gold.yaml`: **52 answerable questions** (43 English, 9 Telugu) and **11 out-of-scope questions**,
against **18 verified official documents / 355 chunks** covering all six sectors. Embedding model: `intfloat/multilingual-e5-small`
(384-d, CPU inference). Re-run with `python -m app.rag.cli eval` (labels are validated first).

These are the first real measurements. The paper's DRD lists these metrics as *targets*; this is evidence for them on a small, controlled corpus.
Questions were written from the documents before looking at retrieval output. The set is small, so treat a one-question difference
(= 0.019 recall at 52 questions) as noise.

## Headline (K = 5, shipped configuration)

| Metric | Result | Target (DRD s9) |
|---|---|---|
| Recall@5 (right document **and** the right fact in a top-5 chunk) | **0.885** (46 / 52) | >= 0.85 |
| Precision@5 (share of top-5 chunks from a relevant document) | **0.796** | >= 0.75 |
| MRR | 0.657 | - |
| English recall@5 | 0.884 (38 / 43) | - |
| Telugu recall@5 (Telugu question -> English document) | 0.889 (8 / 9) | - |

## History - how the corpus size affected the same questions

| Corpus | Questions | Recall@5 | Precision@5 |
|---|---|---|---|
| 12 verified documents (before employment) | original 37 | 0.865 | 0.778 |
| 18 verified documents (after employment) | the same original 37 | 0.838 | 0.773 |
| 18 verified documents | 15 new employment questions | 1.000 | 0.853 |
| 18 verified documents | all 52 | **0.885** | **0.796** |

Adding documents creates competition: one original question (`kisan-excluded`) fell out of the top 5 (the right passage is #1 for the vector
search but #32 for the keyword search, which the blend drops to #8). The 15 employment questions were added after the employment documents were
verified, written from the facts in those documents; all 15 are found. Both targets hold on the full set.

## How the retrieval got here

| Step (original 37 questions) | Recall@5 | Precision@5 | Telugu recall |
|---|---|---|---|
| Offline word-hash stand-in (no semantics) | 0.730 | 0.632 | 0.333 |
| Real model, keyword side ranked by PostgreSQL `ts_rank_cd` | 0.838 | 0.773 | 0.833 |
| Real model + **IDF-weighted keyword ranking** (rare words count more) | **0.865** | 0.778 | 0.833 |

The IDF fix: PostgreSQL's `ts_rank_cd` ignores word rarity, so "PM" and "KISAN" dominated keyword results and an equal-weight fusion let that
noisy list push good semantic hits down.

## Fusion comparison on all 52 questions

| Configuration | Recall@5 | Precision@5 | MRR |
|---|---|---|---|
| vector only | 0.865 | 0.815 | 0.645 |
| keyword only (IDF) | 0.827 | 0.727 | 0.621 |
| hybrid 1 : 1 | 0.885 | 0.800 | 0.646 |
| **hybrid 1 : 0.7 (shipped)** | 0.885 | 0.796 | 0.657 |
| hybrid 1 : 0.5 | 0.885 | 0.796 | 0.641 |
| hybrid 1 : 0.3 | 0.865 | 0.796 | 0.646 |
| hybrid 2 : 1 | 0.885 | 0.796 | 0.641 |

On 52 questions hybrid beats either list alone on recall (+1 question over vector-only, +3 over keyword-only) and 1 : 0.7 has the best ranking
order among the hybrids. The hybrid settings are within noise of each other; weights are unchanged from the 37-question tuning. Phase 8
re-evaluates on a larger set.

## Questions still missed at K = 5 (honest list)

| Question | Why |
|---|---|
| `kisan-excluded` | right passage is #1 semantically but its words ("Institutional", "Constitutional posts") barely match the question's keywords |
| `kisan-grievance` | "complain" vs "grievance redressal": a paraphrase gap for a small model |
| `ap-pension-old-age` | the amount sits in a table row of the G.O.; many pension chunks compete |
| `nsap-family-benefit` | "main earning member dies" vs "death of primary breadwinner" |
| `svanidhi-first-loan` | found by keywords (#1) but out-voted by similar loan passages |
| `te-pmay-urban` | Telugu -> English across two housing schemes |

Likely fixes, in order: a cross-encoder reranker (Phase 5), a larger embedding model (`bge-m3`, `multilingual-e5-base`; compare on Kaggle GPU in
Phase 8), and more labelled questions.

## Weak-evidence guard (DRD s6.2 / s10: refuse when the documents have no answer)

A passage is shown only if its semantic similarity to the question is above a threshold. Calibrated on the original 37 answerable + 11
out-of-scope questions (the thresholds were NOT re-tuned after adding employment):

| | best-passage similarity |
|---|---|
| English answerable | 0.837 - 0.918 (median 0.891) |
| Telugu answerable | 0.778 - 0.852 (median 0.812) |
| English out-of-scope | 0.764 - 0.847 (highest: passport, a government-service topic) |
| Telugu out-of-scope | 0.727 - 0.835 |

The ranges **overlap**, so a similarity threshold cannot separate them cleanly with this model, and Telugu scores sit on a lower scale than
English. Shipped thresholds: **English 0.84, Telugu 0.75** (`app/config.py`). End-to-end through the real chat path, on the 18-document corpus:

| | answerable still answered | out-of-scope refused |
|---|---|---|
| English | 41 / 43 | 7 / 8 |
| Telugu | 9 / 9 | 1 / 3 |

Known limitation: **Telugu out-of-scope questions are mostly not refused**, and an out-of-scope question about a *related government service*
(passport, ration card) can still surface loosely related passages. The stronger guard is the paper's grounding validator plus a reranker
(roadmap phase 5). The citizen always sees the source passage and the disclaimer, and Phase 3 shows passages, not a generated answer.
Concrete example (2026-11-21): asking "What is the Prime Minister's Internship Scheme stipend?" while that document is deliberately unverified
returns the closest *verified* passage - PM Vishwakarma's "stipend of Rs 500 per day" - because the word "stipend" matches and similarity clears the
threshold. The source title is shown, but a scheme-name check (does any returned passage mention the scheme the citizen named?) is needed; it belongs
with the phase 5 answer validator.
Re-calibrate the thresholds whenever the embedding model changes.
