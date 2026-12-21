# Corpus sources - what is loaded, what was left out, what is missing

Target (roadmap phase 2): **10-30 verified official documents** across the six sectors.
Every file was downloaded from its official URL and checked against the size seen on the official site; its identity was then read from its own title page before it was added to `manifest.yaml`.

Last updated 2026-12-02 (24 verified, 1 parsed but held back, 3 held for review, 4 old editions).

## Loaded (see manifest.yaml for exact sources and versions)

| Sector | Document | Status |
|---|---|---|
| Financial Assistance | PM-KISAN Operational Guidelines (Revised as on 29.03.2020) | verified |
| Financial Assistance | PM-KISAN FAQ | verified |
| Financial Assistance | PM-KISAN clarification on clauses 3.3 / 3.4 | verified |
| Financial Assistance | PM-KISAN Operational Guidelines (original edition) | superseded (old edition) |
| Financial Assistance | PM SVANidhi - PIB backgrounder, 20 Dec 2025 | verified |
| Social Security | AP G.O.Ms.No.43 (13.06.2024) NTR Bharosa pension enhancement | verified |
| Social Security | PIB: National Social Assistance Programme backgrounder (Nov 2025) | verified |
| Social Security | DFS press note: PMSBY / PMJJBY / APY launch (2015, background only) | verified |
| Healthcare | PM-JAY Beneficiary Identification Guidelines (undated, 2018-19 content) | verified |
| Healthcare | PM-JAY Pradhan Mantri Arogya Mitra guidelines (undated, 2018-19 content) | verified |
| Healthcare | PMMVY - PIB backgrounder, 24 Aug 2025 | **needs review** (2 image-only pages) |
| Healthcare | PMMVY FAQ, PIB Jan 2022 | superseded (old edition) |
| Housing | PMAY-Urban 2.0 launch note (PIB, Sep 2024) - has the EWS/LIG/MIG eligibility criteria | verified |
| Housing | PMAY-Urban 2.0 Scheme Guidelines (MoHUA, Sep 2024, 112 pages; downloaded from pmaymis.gov.in on 2 Dec 2026) | verified |
| Housing | PMAY-G backgrounder (PIB, 31 Mar 2026) | verified |
| Housing | PMAY-G "A Door to Dignity" booklet (PIB, Sep 2021) - older, amounts to re-check | verified |
| Education | SC Post-Matric Scholarship guidelines 2020-21 to 2025-26 | **needs review** (bad OCR text layer; period ended) |
| Employment | **The VB-G RAM G Act, 2025 (Act No. 36 of 2025) - official text from India Code, as on 1 July 2026, 37 pages** | verified |
| Employment | VB-G RAM G Act 2025 - PIB explainer, 22 Dec 2025 (125 days, funding 60:40, unemployment allowance) | verified |
| Employment | VB-G RAM G Act 2025 - PIB note on commencement, 11 May 2026 | verified |
| Employment | Gazette notification S.O. 2382(E), 11 May 2026: the Act comes into force on 1 July 2026 (English text readable, Hindi garbled) | verified |
| Employment | VB-G RAM G Bill backgrounder, 16 Dec 2025 (Bill stage) | superseded (old edition) |
| Employment | PM Vishwakarma - PIB backgrounder, 16 Sep 2025 | verified |
| Employment | PM Vishwakarma - launch note, 18 Sep 2023 | superseded (old edition) |
| Employment | PM Internship Scheme - PIB note, 12 Oct 2024 (**pilot; stipend/eligibility have changed since**) | parsed, awaiting verification |
| Employment | PMEGP - Delhi KVIB copy of the Ministry's salient features, Nov 2022 | verified |
| Employment | PMEGP - Uttar Pradesh MSME portal summary, Feb 2025 | verified |
| Employment | PMEGP - full guidelines (scan, 36 pages) | **needs review** (bad OCR text layer) |

## Local retrieval snapshot

The local runner uses the 23 title and SHA-256 pairs in `retrieval-sources.json`.
The March 2025 PIB Internship backgrounder was recorded as verified in
`../eval/RESULTS.md`. It supports questions about that historical pilot only.
The October 2024 note and the garbled 2026 letter are excluded from search.
Current eligibility and rates still need human review.

## Downloaded but deliberately left out (in `data/schemes/candidates/`)

| File | Why |
|---|---|
| PM-JAY Capacity Building Guidelines (v1.0, 22.01.2019, 95 pages) | Staff training manual, not citizen-facing; would dilute retrieval |
| PM-JAY "Streamlining systems & processes at hospitals" | Hospital operations, not citizen-facing |
| ST Post-Matric Scholarship regulation (applicable from 01.07.2010) | A 2010 edition - outdated |

## Things to know

- **Employment is now covered** (VB-G RAM G, PM Vishwakarma, PM Internship, PMEGP), the Act's own text is loaded; the 1 July 2026 rules are not (see the gaps below).
- **MGNREGA no longer exists.** It was repealed on **1 July 2026** and replaced by the **VB-G RAM G Act, 2025** (125 days of work). Old MGNREGA guidelines would give outdated answers, so they are not in the corpus. Old MGNREGA guidelines stay out.
- **PM-JAY documents predate the Sept 2024 expansion** to citizens aged 70+. Do not answer age-based PM-JAY eligibility from them alone.
- Only `verified` documents will feed retrieval (phase 3).

## Still missing - please download from the official site in your browser if you can

Drop the PDF into `data/schemes/inbox/`, add its entry to `manifest.yaml` (title, publisher, official URL, version, byte size read from its title page) and run `python -m app.ingest.cli ingest`, then `verify`, then `python -m app.rag.cli index`.
On 2 Dec 2026 the `nsap.nic.in` and `pmayg.nic.in` hosts did not resolve from the development machine and `pminternship.mca.gov.in` returned 404, so those rows need a normal browser.

| Sector | What to get | Where |
|---|---|---|
| **Employment** | VB-G RAM G **Rules** notified by Gazette on 1 July 2026 (transition, wages and unemployment allowance, 2 Nov 2026 grievance rules) | egazette.gov.in or rural.gov.in |
| Employment | A **clean, current copy of the PMEGP guidelines** (the downloaded one is a scan) | kviconline.gov.in -> PMEGP, or msme.gov.in |
| Employment | **Clean copy of the PM Internship Scheme guidelines** (MCA O.M. 12 Mar 2026). The only copy found is in a Tamil Nadu DoTE letter whose scanned text is garbled (e.g. the family-income limit is unreadable), so it is registered but **not verified** and not used for answers | pminternship.mca.gov.in |
| Healthcare | A current *general* PM-JAY operational guideline (the 70+ expansion guidelines of Nov 2024 are now loaded; the only general one is the 2018-19 beneficiary identification text) | pmjay.gov.in or nha.gov.in -> Resources |
| Healthcare | Dr. NTR Vaidya Seva (Aarogyasri) official guidelines / G.O. | drntrvaidyaseva.ap.gov.in |
| Education | A clean, current post-matric scholarship guideline (SC / ST / OBC) | scholarships.gov.in -> Scheme Guidelines, or socialjustice.gov.in |
| Education | AP "Talliki Vandanam" official G.O. | AP G.O. portal (goir.ap.gov.in) |
| Housing | PMAY-G Framework for Implementation (2022) (the PMAY-U 2.0 Scheme Guidelines are now loaded) | pmayg.nic.in -> Documents |
| Social Security | Atal Pension Yojana rules. (The Ministry's NSAP guidelines of Oct 2014 are loaded; a later amendment, if any, is still worth checking on nsap.nic.in.) | pfrda.org.in |
| Financial Assistance | AP "Annadata Sukhibhava" official G.O. | AP agriculture department |

I found **no official G.O. for Talliki Vandanam or Annadata Sukhibhava** - only news and aggregator pages, which must not be used as sources.
