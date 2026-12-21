"""Eligibility command line (run from backend/ with the virtual environment active, stack running):

    python -m app.eligibility.cli validate                 check every rule's quote against the verified documents
    python -m app.eligibility.cli load                     validate, then write the rules to the database
    python -m app.eligibility.cli evaluate '{"age": 32, "occupation": "farmer", "location": "Andhra Pradesh", "area_type": "rural"}'
    python -m app.eligibility.cli cases                    accuracy on data/eval/eligibility_cases.yaml
"""

import argparse
import json
import sys
from pathlib import Path

from app.db import SessionLocal, init_db
from app.eligibility import engine
from app.eligibility.rules import load_rules
from app.eligibility.store import load_from_db, sync_to_db, validate_evidence

REPO = Path(__file__).resolve().parents[3]
DEFAULT_RULES = REPO / "data" / "schemes" / "rules.yaml"
DEFAULT_CASES = REPO / "data" / "eval" / "eligibility_cases.yaml"


def cmd_validate(args) -> int:
    schemes = load_rules(Path(args.rules))
    with SessionLocal() as db:
        problems = validate_evidence(db, schemes)
    if problems:
        print(f"{len(problems)} PROBLEM(S):")
        for p in problems:
            print("  -", p)
        return 1
    n_rules = sum(len(s.rules) for s in schemes)
    n_quotes = sum(len(r.evidence) for s in schemes for r in s.rules)
    print(f"OK: {len(schemes)} schemes, {n_rules} rules, {n_quotes} source quotes - every quote found on its page of a verified document")
    return 0


def cmd_load(args) -> int:
    init_db()
    schemes = load_rules(Path(args.rules))
    with SessionLocal() as db:
        problems = validate_evidence(db, schemes)
        if problems:
            print("Refusing to load - fix these first:")
            for p in problems:
                print("  -", p)
            return 1
        counts = sync_to_db(db, schemes)
    print("loaded:", counts)
    return 0


def cmd_evaluate(args) -> int:
    profile = json.loads(args.profile)
    with SessionLocal() as db:
        schemes = load_from_db(db)
    for r in engine.rank(engine.evaluate_all(schemes, profile)):
        print(f"\n{r.state.upper():26} {r.scheme.name}   (score {r.score:.2f}, fit {r.fit:.2f})")
        for line in r.unmet:
            print("   x", line)
        for line in r.met:
            print("   +", line)
        if r.missing_fields:
            print("   ? need:", ", ".join(r.missing_fields))
        for line in r.to_verify:
            print("   ! check:", line)
    return 0


def cmd_cases(args) -> int:
    from app.eligibility.cases import format_report, load_cases, run_cases

    report = run_cases(load_rules(Path(args.rules)), load_cases(Path(args.cases)))
    print(format_report(report, verbose=not args.summary))
    return 0 if report.accuracy >= 0.90 else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.eligibility.cli", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", default=str(DEFAULT_RULES))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate").set_defaults(fn=cmd_validate)
    sub.add_parser("load").set_defaults(fn=cmd_load)
    e = sub.add_parser("evaluate"); e.add_argument("profile"); e.set_defaults(fn=cmd_evaluate)
    c = sub.add_parser("cases"); c.add_argument("--cases", default=str(DEFAULT_CASES)); c.add_argument("--summary", action="store_true"); c.set_defaults(fn=cmd_cases)
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
