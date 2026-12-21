"""Labelled eligibility test cases (DRD s9: eligibility accuracy >= 0.90 "rule matching against labelled cases").

A case is a citizen profile plus the state each named scheme MUST get. Each (case, scheme) pair is one labelled decision."""

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from app.eligibility.engine import evaluate_scheme
from app.eligibility.rules import SchemeRules


@dataclass
class Case:
    id: str
    profile: dict
    expect: dict[str, str]  # scheme key -> expected state
    note: str = ""
    missing: dict[str, list[str]] = field(default_factory=dict)  # scheme key -> fields the engine must ask for


@dataclass
class Pair:
    case: str
    scheme: str
    expected: str
    got: str

    @property
    def ok(self) -> bool:
        return self.expected == self.got


@dataclass
class CaseReport:
    pairs: list[Pair]
    missing_checks: list[tuple[str, str, list[str], list[str]]]  # case, scheme, expected fields, got fields

    @property
    def accuracy(self) -> float:
        return sum(p.ok for p in self.pairs) / len(self.pairs) if self.pairs else 0.0

    @property
    def missing_accuracy(self) -> float:
        ok = sum(1 for _, _, exp, got in self.missing_checks if sorted(exp) == sorted(got))
        return ok / len(self.missing_checks) if self.missing_checks else 1.0


SHORT = {"E": "eligible", "P": "possibly_eligible", "I": "insufficient_information", "N": "not_eligible"}


def load_cases(path: Path) -> list[Case]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cases, seen = [], set()
    for c in raw.get("cases", []):
        if c["id"] in seen:
            raise ValueError(f"duplicate case id {c['id']}")
        seen.add(c["id"])
        expect = {k: SHORT.get(v, v) for k, v in c["expect"].items()}  # E/P/I/N shorthand
        cases.append(Case(id=c["id"], profile=c.get("profile") or {}, expect=expect, note=c.get("note", ""),
                          missing=c.get("missing") or {}))
    return cases


def run_cases(schemes: list[SchemeRules], cases: list[Case]) -> CaseReport:
    by_key = {s.key: s for s in schemes}
    pairs, missing = [], []
    for c in cases:
        for key, expected in c.expect.items():
            if key not in by_key:
                raise KeyError(f"case {c.id}: unknown scheme '{key}'")
            res = evaluate_scheme(by_key[key], c.profile)
            pairs.append(Pair(c.id, key, expected, res.state))
        for key, fields in c.missing.items():
            missing.append((c.id, key, fields, evaluate_scheme(by_key[key], c.profile).missing_fields))
    return CaseReport(pairs, missing)


def format_report(rep: CaseReport, verbose: bool = True) -> str:
    lines = []
    wrong = [p for p in rep.pairs if not p.ok]
    if verbose:
        for p in wrong:
            lines.append(f"WRONG  {p.case:34} {p.scheme:16} expected {p.expected:24} got {p.got}")
        for case, key, exp, got in rep.missing_checks:
            if sorted(exp) != sorted(got):
                lines.append(f"WRONG  {case:34} {key:16} must ask for {exp} but asks for {got}")
        if wrong:
            lines.append("")
    confusion = Counter((p.expected, p.got) for p in rep.pairs)
    lines.append(f"Labelled decisions: {len(rep.pairs)}   correct: {sum(p.ok for p in rep.pairs)}")
    lines.append(f"Eligibility accuracy  {rep.accuracy:.3f}   (target >= 0.90)  {'PASS' if rep.accuracy >= 0.90 else 'below target'}")
    lines.append(f"Missing-field questions asked correctly: {rep.missing_accuracy:.3f}  ({len(rep.missing_checks)} checks)")
    lines.append("expected state -> (got): " + ", ".join(f"{e}->{g} x{n}" for (e, g), n in sorted(confusion.items()) if e != g) or "no confusions")
    for state in ("eligible", "possibly_eligible", "insufficient_information", "not_eligible"):
        total = sum(1 for p in rep.pairs if p.expected == state)
        if total:
            lines.append(f"  {state:26} {sum(1 for p in rep.pairs if p.expected == state and p.ok)}/{total}")
    return "\n".join(lines)
