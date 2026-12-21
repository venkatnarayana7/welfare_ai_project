# Eligibility engine results (roadmap phase 4)

Measured 2026-11-21. Rules: `data/schemes/rules.yaml` (16 schemes, 49 rules, 53 source quotes). Test cases:
`data/eval/eligibility_cases.yaml`. Re-run with `python -m app.eligibility.cli validate` and `python -m app.eligibility.cli cases`.

## Headline

| Measure | Result | Target (DRD s9) |
|---|---|---|
| Eligibility accuracy (labelled decisions) | **1.000** (261 / 261) | >= 0.90 |
| Missing-information questions asked correctly (FR-12) | 1.000 (15 / 15) | - |
| Source quotes found on their stated page of a VERIFIED document | **53 / 53** | - |

By expected state: possibly eligible 148/148, not eligible 88/88, insufficient information 25/25.

## What the numbers do and do not show - read this before quoting them

* **The 261 labels test the matching LOGIC, not the rules' content.** I wrote the labels from the conditions in the verified documents and from the
  state definitions in the paper, before looking at engine output, but I also wrote the engine, so a perfect score mainly shows the code does what the
  specification says. Two checks keep it honest: (1) three deliberately broken engines (off-by-one on minimum ages, exclusions treated as
  requirements, unknown treated as violated) are each caught by the cases (`test_the_labelled_cases_catch_deliberate_bugs`); (2) the labels include every
  age boundary (17/18, 39/40/41, 50/51, 59/60, 70/71, 80), missing information, rural/urban, state, occupation exclusions and 13 whole citizens.
* **The CONTENT of each rule is guaranteed by the validator, not by the cases.** `validate` fails if any rule's quote is not on its stated page of a
  verified document, so no rule can be invented or drift from its source. It cannot tell whether I read a document *correctly*: a person should read
  `rules.yaml` against the sources before relying on it (the quotes are right there next to each rule).
* **No scheme can reach "eligible"; "possibly eligible" is the ceiling.** Every scheme has at least one condition the five-factor profile cannot answer
  (poverty-line status, owning land, being a widow or disabled, having a bank account, having no pucca house). Those are shown as "please check", never
  guessed. This is the paper's own rule (DRD s8: "model confidence is not legal eligibility"). The "eligible" state is implemented and unit-tested on
  synthetic schemes.
* **Only conditions the verified documents state are encoded.** Example: the Andhra Pradesh pension G.O. lists categories and amounts but not the age or
  ration-card conditions, so the NTR Bharosa rules are "you live in Andhra Pradesh" plus "please check the category and the further conditions".
  PM-JAY's guidelines predate later expansions, so it is a single "please check your family is on the SECC list" item.
* **Reasons are English in both languages** until the multilingual layer (roadmap phase 6); the Telugu interface labels, option names and notes are
  translated.

## State definitions (DRD s6.2)

1. a `require` rule violated, or an `exclude` rule matched -> **not eligible** (the document states a checkable condition the profile fails)
2. else a rule needs a profile field the citizen left out -> **insufficient information**, and the fields are named
3. else a `verify` condition remains -> **possibly eligible**, and the conditions are listed
4. else **eligible**

Ranking (DRD FR-07): 0.45 eligibility state + 0.30 relevance to the question + 0.15 profile fit + 0.10 source authority.

## Found while testing live (both fixed, with regression tests)

* "What schemes can I get?" was refused: a generic question resembles no single passage, so the search guard dropped every hit before the eligibility
  step ran. Discovery questions now go to the eligibility engine regardless of the passage search.
* A citizen who entered only their age got five age-only schemes and no follow-up question, although many schemes were blocked on occupation and
  location. The chat now asks for the details that block the most schemes.
