"""Rule definitions and the rules.yaml loader (DRD s5 EligibilityRule; s6.1 rules keep their source as authority).

Pure data - no database, no model - so the logic around it is easy to test."""

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from app import vocab

KINDS = ("require", "exclude", "support", "verify")
OPERATORS = {
    "age": {"gte", "lte", "between"},
    "income": {"gte", "lte"},
    "occupation": {"in"},
    "state": {"in", "eq"},
    "area_type": {"eq", "in"},
    "social_category": {"in"},
}
ALLOWED_VALUES = {
    "occupation": set(vocab.OCCUPATIONS),
    "state": set(vocab.STATES),
    "area_type": set(vocab.AREA_TYPES),
    "social_category": set(vocab.SOCIAL_CATEGORIES),
}


@dataclass
class Evidence:
    document: str  # substring of a VERIFIED document's title
    page: int
    quote: str  # exact passage of that page
    document_id: str | None = None  # filled when resolved against the database
    document_title: str | None = None
    source_url: str | None = None
    version: str | None = None


@dataclass
class Rule:
    key: str
    kind: str
    description: str
    attribute: str | None = None
    operator: str | None = None
    value: object = None
    evidence: list[Evidence] = field(default_factory=list)


@dataclass
class SchemeRules:
    key: str
    name: str
    sector: str
    level: str
    summary: str
    state: str | None = None
    source_titles: list[str] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    scheme_id: str | None = None  # database id, when loaded from the database


def _check_rule(scheme_key: str, r: Rule) -> list[str]:
    """Structural problems of one rule (does not look at documents)."""
    where, problems = f"{scheme_key}/{r.key}", []
    if r.kind not in KINDS:
        return [f"{where}: kind '{r.kind}' must be one of {KINDS}"]
    if not r.description:
        problems.append(f"{where}: missing description")
    if not r.evidence:
        problems.append(f"{where}: every rule needs at least one evidence quote")
    if r.kind == "verify":
        if r.attribute or r.operator:
            problems.append(f"{where}: a verify rule must not have an attribute or operator")
        return problems
    if r.attribute not in OPERATORS:
        return problems + [f"{where}: attribute '{r.attribute}' must be one of {sorted(OPERATORS)}"]
    if r.operator not in OPERATORS[r.attribute]:
        problems.append(f"{where}: operator '{r.operator}' is not valid for {r.attribute} (use {sorted(OPERATORS[r.attribute])})")
    if r.attribute in ALLOWED_VALUES:
        values = r.value if isinstance(r.value, list) else [r.value]
        bad = [v for v in values if v not in ALLOWED_VALUES[r.attribute]]
        if bad:
            problems.append(f"{where}: {bad} are not valid {r.attribute} codes")
    if r.operator == "between" and not (isinstance(r.value, list) and len(r.value) == 2 and r.value[0] <= r.value[1]):
        problems.append(f"{where}: 'between' needs [low, high]")
    if r.attribute in ("age", "income") and r.operator in ("gte", "lte") and not isinstance(r.value, (int, float)):
        problems.append(f"{where}: {r.operator} needs a number")
    return problems


def check_structure(schemes: list[SchemeRules]) -> list[str]:
    problems: list[str] = []
    keys: set[str] = set()
    for s in schemes:
        if s.key in keys:
            problems.append(f"duplicate scheme key {s.key}")
        keys.add(s.key)
        if s.sector not in ("Financial Assistance", "Healthcare", "Education", "Employment", "Housing", "Social Security"):
            problems.append(f"{s.key}: unknown sector '{s.sector}'")
        if not s.rules:
            problems.append(f"{s.key}: no rules")
        rule_keys: set[str] = set()
        for r in s.rules:
            if r.key in rule_keys:
                problems.append(f"{s.key}: duplicate rule key {r.key}")
            rule_keys.add(r.key)
            problems += _check_rule(s.key, r)
    return problems


def load_rules(path: Path) -> list[SchemeRules]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out: list[SchemeRules] = []
    for s in raw.get("schemes", []):
        rules = []
        for r in s.get("rules", []):
            ev = r.get("evidence") or []
            rules.append(Rule(
                key=r["key"], kind=r["kind"], description=(r.get("description") or "").strip(), attribute=r.get("attribute"),
                operator=r.get("operator"), value=r.get("value"),
                evidence=[Evidence(document=e["document"], page=int(e["page"]), quote=e["quote"]) for e in ev]))
        out.append(SchemeRules(key=s["key"], name=s["name"], sector=s["sector"], level=s.get("level", "central"),
                               summary=(s.get("summary") or "").strip(), state=s.get("state"),
                               source_titles=list(s.get("source_titles", [])), rules=rules))
    return out
