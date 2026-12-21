"""Answer-step command line (run from backend/ with the virtual environment active, stack running, GROQ_API_KEY set):

    python -m app.llm.cli ask "How much does PM-KISAN pay?" [--lang en|te] [--profile '{"age": 32}']
    python -m app.llm.cli eval [--limit N]      end-to-end on data/eval/retrieval_gold.yaml: real retrieval + real model + validator

The evaluation reports the paper's answer metrics (DRD s9): groundedness, citation coverage, usefulness, P95 latency, failure rate,
and how out-of-scope questions are refused. It calls the real model (a few cents of quota); it is never part of the unit tests.
"""

import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path

import yaml

from app.db import SessionLocal
from app.llm.validate import numbers_in
from app.pipeline import detect_language, run_pipeline
from app.rag.evaluate import Question, load_gold
from app.schemas import ProfileIn

REPO = Path(__file__).resolve().parents[3]
GOLD = REPO / "data" / "eval" / "retrieval_gold.yaml"


def fact_in_answer(answer: str, q: Question) -> bool:
    """Does the answer contain at least one of the gold facts? Numeric facts compare numbers; others compare words."""
    ans_numbers, ans_text = numbers_in(answer), re.sub(r"[\s,]+", " ", answer).casefold()
    for e in q.expects:
        for fact in e.contains or [""]:
            fact_numbers = numbers_in(fact)
            if fact_numbers and fact_numbers <= ans_numbers:
                return True
            if not fact_numbers and fact.casefold() in ans_text:
                return True
    return not any(e.contains for e in q.expects)


def _percentile(values: list[float], p: float) -> float:
    return sorted(values)[min(len(values) - 1, int(round(p * (len(values) - 1))))] if values else 0.0


def cmd_ask(args) -> int:
    profile = ProfileIn(**json.loads(args.profile)) if args.profile else None
    with SessionLocal() as db:
        res = run_pipeline(args.question, args.lang or detect_language(args.question), profile, db=db, category=args.category)
    print(f"status={res.status} pipeline={res.pipeline} grounded={res.grounded}\n\n{res.answer}\n")
    for i, c in enumerate(res.citations, 1):
        print(f"[{i}] {c.document_title} p{c.page}: {(c.excerpt or '')[:110]}")
    print("\nanswer step:", json.dumps(res.meta, ensure_ascii=False, default=str)[:600])
    return 0


def cmd_eval(args) -> int:
    questions = [q for q in load_gold(GOLD) if not args.lang or q.language == args.lang][: args.limit or None]
    negatives = [n for n in yaml.safe_load(GOLD.read_text(encoding="utf-8"))["negatives"] if not args.lang or n["language"] == args.lang][: args.limit or None]
    rows, neg_rows = [], []
    with SessionLocal() as db:
        total = len(questions) + len(negatives)

        def ask_patiently(question: str, language: str):
            """Free-tier quota: when the large model is rate limited, wait out the retry time (no fallback model) instead of
            letting the weaker model answer, so the evaluation measures one model, not whichever happened to be free."""
            for _ in range(4):
                res = run_pipeline(question, language, None, db=db)
                m = re.search(r"retry in (\d+)s", str(res.meta.get("error", "")))
                if res.meta.get("llm_status") != "error" or not m:
                    return res
                print(f"      rate limited; waiting {int(m.group(1)) + 5}s", flush=True)
                time.sleep(int(m.group(1)) + 5)
            return res

        def pace(res) -> None:
            # Groq's free tier: 8,000 tokens/minute per model. Pace calls so the large model stays under it.
            time.sleep(max(args.pause, (res.meta.get("tokens") or 0) / 100))  # 6,000 tokens/min: under the free tier's 8,000/min limit, so the large model is not pushed into fallback

        for i, q in enumerate(questions, 1):
            t = time.perf_counter()
            res = ask_patiently(q.query, q.language)
            rows.append({"id": q.id, "lang": q.language, "seconds": time.perf_counter() - t, "res": res, "fact": fact_in_answer(res.answer, q)})
            print(f"[{i}/{total}] {q.id:24} {res.pipeline:9} llm={res.meta.get('llm_status', '-'):9} model={str(res.meta.get('model', '-'))[-12:]} {rows[-1]['seconds']:.1f}s", flush=True)
            pace(res)
        for j, n in enumerate(negatives, len(questions) + 1):
            res = ask_patiently(n["query"], n["language"])
            neg_rows.append({"id": n["id"], "lang": n["language"], "res": res})
            print(f"[{j}/{total}] {n['id']:24} {'refused' if res.status == 'no_evidence' else 'ANSWERED':9} llm={res.meta.get('llm_status', '-')}", flush=True)
            pace(res)

    rag = [r for r in rows if r["res"].pipeline == "rag"]
    metas = [r["res"].meta for r in rows if r["res"].meta.get("llm_status")]
    first = [m["first_attempt"] for m in metas if "first_attempt" in m]
    material = sum(m.get("material", 0) for m in metas if m.get("llm_status") == "ok")
    cited = sum(m.get("cited_material", 0) for m in metas if m.get("llm_status") == "ok")
    f_numbers = sum(f["numbers"] for f in first)
    f_bad = sum(f["ungrounded"] for f in first)
    f_mat = sum(f["material"] for f in first)
    f_cit = sum(f["cited_material"] for f in first)
    status_counts: dict[str, int] = {}
    for m in metas:
        status_counts[m["llm_status"]] = status_counts.get(m["llm_status"], 0) + 1
    secs = [r["seconds"] for r in rows]
    answered = [r for r in rows if r["res"].status == "answered"]
    refused = [r for r in neg_rows if r["res"].status == "no_evidence"]

    print(f"\nQuestions: {len(rows)} answerable ({sum(r['lang']=='te' for r in rows)} Telugu) + {len(neg_rows)} out-of-scope")
    print(f"Answer step outcomes: {status_counts}   (ok = validated AI answer; failed/error = fell back to cited passages)")
    print(f"AI-written answers shown: {len(rag)}/{len(rows)}   failure rate (failed+error): {(status_counts.get('failed',0)+status_counts.get('error',0))/max(len(metas),1):.1%}   (target < 2% errors)")
    print(f"Citation coverage, final answers (cited statements / statements): {cited}/{material} = {cited/material if material else 1:.3f}   (target >= 0.95)")
    print(f"Groundedness, FIRST attempt before any retry (numbers supported by their cited evidence): {f_numbers - f_bad}/{f_numbers} = {(f_numbers-f_bad)/f_numbers if f_numbers else 1:.3f}   (target >= 0.90)")
    print(f"  first-attempt citation coverage: {f_cit}/{f_mat} = {f_cit/f_mat if f_mat else 1:.3f}   first attempt passed all checks: {sum(f['ok'] for f in first)}/{len(first)}")
    print(f"Usefulness proxy - the answer states a gold fact: {sum(r['fact'] for r in answered)}/{len(answered)} answered = {sum(r['fact'] for r in answered)/max(len(answered),1):.3f}")
    print(f"Latency (retrieval + eligibility + model + validation): median {statistics.median(secs):.2f}s   P95 {_percentile(secs, 0.95):.2f}s   max {max(secs):.2f}s   (target P95 <= 5-8 s)")
    print(f"Out-of-scope questions refused: {len(refused)}/{len(neg_rows)}  (english {sum(1 for r in refused if r['lang']=='en')}/{sum(1 for r in neg_rows if r['lang']=='en')}, telugu {sum(1 for r in refused if r['lang']=='te')}/{sum(1 for r in neg_rows if r['lang']=='te')})")
    print("\nPer question (rag = AI answer shown):")
    for r in rows:
        m = r["res"].meta
        print(f"  {r['id']:24} {r['res'].pipeline:9} llm={m.get('llm_status','-'):9} att={m.get('attempts','-')} cov={m.get('coverage','-')} fact={'Y' if r['fact'] else 'n'} {r['seconds']:.1f}s")
    print("\nOut-of-scope:")
    for r in neg_rows:
        print(f"  {r['id']:22} {'REFUSED ' if r['res'].status == 'no_evidence' else 'ANSWERED'} {r['res'].answer[:90].replace(chr(10), ' ')}")
    out = REPO / "storage" / "llm_eval_last.json"
    out.write_text(json.dumps({"rows": [{"id": r["id"], "answer": r["res"].answer, "meta": r["res"].meta, "fact": r["fact"]} for r in rows],
                               "negatives": [{"id": r["id"], "answer": r["res"].answer, "status": r["res"].status} for r in neg_rows]},
                              ensure_ascii=False, default=str, indent=1), encoding="utf-8")
    print(f"\n(full answers saved to {out})")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.llm.cli", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ask"); a.add_argument("question"); a.add_argument("--lang"); a.add_argument("--profile"); a.add_argument("--category"); a.set_defaults(fn=cmd_ask)
    e = sub.add_parser("eval"); e.add_argument("--limit", type=int); e.add_argument("--lang", choices=["en", "te"]); e.add_argument("--pause", type=float, default=2.0); e.set_defaults(fn=cmd_eval)
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
