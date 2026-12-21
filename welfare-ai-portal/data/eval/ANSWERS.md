# Phase 5 - answer step evaluation

Run: `python -m app.llm.cli eval` (full output saved to `storage/llm_eval_last.json`, git-ignored).
Model: `openai/gpt-oss-120b` on Groq (free tier), **no fallback model**, calls paced under the 8,000 tokens/minute limit.
Questions: the 52-question retrieval gold set (9 Telugu) + 11 out-of-scope questions (3 Telugu), over the 18 verified documents.

## Update, 2 December 2026 (third attempt, 19 documents, 55 questions)

Two changes since the table below: the PMAY-Urban 2.0 Scheme Guidelines (MoHUA, 112 pages) joined the verified corpus (19 documents), and the answer
step may rewrite a failing answer **twice** (3 attempts, `MAX_ATTEMPTS` in `backend/app/llm/answer.py`) instead of once. Each rewrite is told exactly which
check failed; the validator itself was not relaxed. The official text of the VB-G RAM G Act was added after these runs (retrieval re-measured in `RESULTS.md`; the free Groq daily quota was used up, so the answer step was not re-run on 20 documents). Same model (`gpt-oss-120b`, no fallback), 55 answerable questions (9 Telugu) + 11 out-of-scope.

| Measure | Run 1 (2 attempts) | Run 2 (3 attempts) | Target |
|---|---|---|---|
| Failure rate (answer fell back to cited passages) | 4/55 = 7.3% | **1/55 = 1.8%** | < 2% |
| Validated AI answers shown | 44/55 | 46/55 | - |
| Citation coverage, final answers | 49/49 = 1.000 | 53/53 = **1.000** | >= 0.95 |
| Groundedness, first attempt | 68/70 = 0.971 | 67/68 = **0.985** | >= 0.90 |
| Out-of-scope questions refused | 11/11 | **11/11** | refuse |
| Latency median / P95 | 1.9 s / 9.1 s | 2.0 s / 7.3 s | P95 <= 5-8 s |
| Usefulness proxy (answer states a gold fact) | 35/49 = 0.714 | 37/48 = 0.771 | - |

Run 1 had three Telugu answers and `pmegp-education` fail because one sentence had no citation (or "5" was not in the cited evidence); with a third attempt
all but `pmegp-education` recovered. Run 2 outcomes: 46 validated, 8 `NO_ANSWER` (retrieval did not surface the answering page), 1 failed; 5 answers needed a rewrite.
**Reading this honestly:** the 1.8% target is met on this run, but one failure fewer or more moves the rate by 1.8 points, the model is stochastic (run 1 on the same
day, before the change, was 7.3%), and a 55-question set cannot prove a rate that low. A failure is still never shown as an answer: the citizen gets the cited official passages.
The P95 now includes the extra rewrite time of the slowest questions (one question took 55 s when the free tier made it wait). Logs: `storage/eval_dec2.log`, `storage/eval_dec2_run2.log`.

## Result against the DRD targets (22 Nov 2026 run, 18 documents, 2 attempts)

| Measure | Result | Target | Met |
|---|---|---|---|
| Citation coverage (cited statements / statements, final answers) | 49/49 = **1.000** | >= 0.95 | yes |
| Groundedness, first attempt, before any retry (numbers supported by their cited evidence) | 59/60 = **0.983** | >= 0.90 | yes |
| Out-of-scope questions refused | **11/11** (English 8/8, Telugu 3/3) | refuse | yes |
| Latency, retrieval + eligibility + model + validation | median **1.0 s**, P95 **1.7 s** | P95 <= 5-8 s | yes |
| Failure rate (answer fell back to cited passages after two failed checks) | 2/50 model calls = **4.0%** | < 2% | **no** |

Outcomes of the 50 model calls: 40 validated AI answers, 8 `NO_ANSWER` (evidence did not answer the question), 2 failed.
A failure is never shown as an answer: the citizen gets the cited official passages instead.

## What the two failures were

- `te-kisan-amount` - the model slipped a character from another script into the Telugu answer twice; the foreign-script check rejected it.
- `pmegp-education` - the model wrote "5" which is not in the evidence it cited (twice); the number check rejected it.

Both are the validator doing its job. With a 50-call sample, 2 failures is 4%; one fewer would be 2%, so this target is not reliably measurable at this size.

## Where the questions without an AI answer come from (12 of 52)

- 8 `NO_ANSWER`: retrieval did not surface a passage that answers the question (kisan-grievance, kisan-excluded, ap-pension-old-age, nsap-family-benefit, svanidhi-first-loan, te-ayushman-card, te-svanidhi, te-pmay-urban). The writer refuses rather than answering from a related passage. Telugu misses need query translation: **phase 6**.
- 2 stopped by the weak-evidence guard before any model call (svanidhi-third-loan, vbgramg-funding): similarity just under the threshold. A known false refusal, recorded in `RESULTS.md`.
- 2 failed (above).

## Usefulness proxy

31/44 answered questions contain a gold fact string (0.705). This undercounts: reading the 7 "misses" by hand, most are correct answers worded differently from the gold string (for example pmegp-subsidy gives "15% to 35%" and the cap per sector; te-pension-amount gives Rs.200 and Rs.500). It is a rough proxy, not an accuracy figure.

## Honest limits

- One model, one run, free-tier. Numbers move by a few points between runs (an earlier run today with the fallback model answering part of the time had a worse failure rate - 8% - because the smaller model fails the validator more often; the large model is the configuration to ship).
- The validator checks numbers, citation presence and coverage, language and tone. It does not prove each sentence's meaning is entailed by its source; that needs human review (phase 8).
- Free-tier quota (about 200K tokens/day for the large model) is the practical limit for repeated evaluation. Retry-after waits are built into the eval.
- Tests never call Groq; only `ask` and `eval` do.

## Telugu questions after phase 6 (query translation)

Run: `python -m app.llm.cli eval --lang te` (9 Telugu questions + 3 out-of-scope), same model and settings, on 22 Nov 2026.
A Telugu question is first translated to a short English search query (question text only), and that query searches the English documents.

| Telugu questions | Before translation (phase 5 run) | After translation |
|---|---|---|
| Validated AI answers shown | 5 of 9 | **6 of 9** |
| Refused although the documents hold the answer (weak-evidence guard) | 3 (ayushman-card, svanidhi, pmay-urban) | **0** |
| Answer failed the validator, cited passages shown instead | 1 | 2 (pmay-urban, vishwakarma: a sentence without a citation, twice) |
| Writer said the evidence does not answer it | 0 | 1 (kisan-amount: retrieval did not surface the page with the amount) |
| Out-of-scope Telugu questions refused | 3/3 | 3/3 |
| Groundedness, first attempt | - | 30/30 |
| Citation coverage of shown answers | - | 7/7 |

Reading this honestly: translation fixed the three false refusals (two now give a correct cited answer, the third reached the writer but failed one
citation check). The Telugu failure rate (2 of 9) is above the 2% target. Re-asking the same `vishwakarma` question gave a valid answer, so these
failures are run-to-run variation in whether the model leaves one sentence uncited, not a fixed defect; nine questions is too few to put a stable
percentage on it. Ideas for later if it matters: a Telugu-specific retry instruction, or a larger/paid model. The Telugu eligibility cards now use the
reviewed-by-nobody-yet machine translation in `data/schemes/rules.te.yaml`; that file needs a Telugu speaker before real use.

## Later changes not covered by the full numbers above (22 Nov 2026)

After the full run, three changes were made: every question (English too) is rewritten into the vocabulary of the documents before searching and
both searches are merged; a discovery question ("which schemes can I get?") is ranked by the citizen's details only; larger input fields and
conversation history in the front end. The rewrite fixed a real miss found by hand: "How much does PM-KISAN pay per year?" was refused before
(the passage with Rs.6000 was not retrieved) and now answers "Rs.6000 per year, three instalments of Rs.2000" with a citation; the chip questions
(PMAY eligibility, Ayushman Bharat card, PM-KISAN documents) also answer. **The full 63-question evaluation was started again but stopped at 16
questions because the free Groq quota ran out, so the headline numbers above still describe the run before these changes.** Re-run
`python -m app.llm.cli eval` with a fresh quota (about 100,000 tokens) to refresh them.
