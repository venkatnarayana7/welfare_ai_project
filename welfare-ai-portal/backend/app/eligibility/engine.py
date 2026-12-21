"""Eligibility matching and ranking (Arch M9 Eligibility Matching Engine + M10 Recommendation Generator;
DRD s6.2: Eligible / Possibly eligible / Not eligible / Insufficient information).

Pure logic over plain data, so every decision is explainable and unit-testable.

How a scheme's state is decided
  1. any `require` rule violated, or `exclude` rule matched        -> not_eligible   (the document states a checkable condition the profile fails)
  2. else any rule that needs a profile field the citizen left out -> insufficient_information  (and we say WHICH fields)
  3. else any `verify` condition the profile cannot answer         -> possibly_eligible          (and we list what to check)
  4. else                                                          -> eligible

The engine never claims certainty it does not have: a scheme with `verify` conditions can reach "possibly eligible" at best,
which is the paper's rule that "model confidence is not legal eligibility" (DRD s8).
"""

from dataclasses import dataclass, field

from app import vocab
from app.eligibility.rules import Evidence, Rule, SchemeRules

STATES = ("eligible", "possibly_eligible", "insufficient_information", "not_eligible")
STATE_SCORE = {"eligible": 1.0, "possibly_eligible": 0.7, "insufficient_information": 0.35, "not_eligible": 0.0}

Profile = dict  # keys: age, occupation, income_band, location, area_type, social_category (any may be missing / None)


@dataclass
class RuleResult:
    rule: Rule
    outcome: str  # satisfied | violated | unknown | verify | supported | unsupported


@dataclass
class SchemeResult:
    scheme: SchemeRules
    state: str
    met: list[str] = field(default_factory=list)  # conditions the profile satisfies
    unmet: list[str] = field(default_factory=list)  # conditions the profile fails (why not eligible)
    missing_fields: list[str] = field(default_factory=list)  # profile fields needed to decide
    to_verify: list[str] = field(default_factory=list)  # conditions the citizen must check themselves
    evidence: list[Evidence] = field(default_factory=list)  # the passages behind the decisive rules
    fit: float = 0.5
    score: float = 0.0
    rule_results: list[RuleResult] = field(default_factory=list)


# --------------------------------------------------------------------------- single rule


def _value(profile: Profile, attribute: str):
    return {
        "age": profile.get("age"),
        "income": profile.get("income_band"),
        "occupation": profile.get("occupation"),
        "state": profile.get("location"),
        "area_type": profile.get("area_type"),
        "social_category": profile.get("social_category"),
    }[attribute]


def _test(rule: Rule, actual) -> bool | None:
    """True / False when decidable, None when the profile cannot decide."""
    if actual in (None, ""):
        return None
    op, v = rule.operator, rule.value
    if rule.attribute == "income":
        if actual not in vocab.INCOME_BANDS:
            return None
        lo, hi = vocab.INCOME_BANDS[actual]  # income is in (lo, hi]
        if op == "lte":  # income <= v
            if hi is not None and hi <= v:
                return True
            if lo >= v:
                return False
            return None  # the band straddles the limit
        if op == "gte":  # income >= v
            if lo >= v:
                return True
            if hi is not None and hi < v:
                return False
            return None
        return None
    if op == "gte":
        return actual >= v
    if op == "lte":
        return actual <= v
    if op == "between":
        return v[0] <= actual <= v[1]
    if op == "eq":
        return actual == v
    if op == "in":
        return actual in (v if isinstance(v, list) else [v])
    return None


def evaluate_rule(rule: Rule, profile: Profile) -> RuleResult:
    if rule.kind == "verify":
        return RuleResult(rule, "verify")
    result = _test(rule, _value(profile, rule.attribute))
    if rule.kind == "support":
        return RuleResult(rule, "supported" if result else "unsupported")
    if result is None:
        return RuleResult(rule, "unknown")
    if rule.kind == "require":
        return RuleResult(rule, "satisfied" if result else "violated")
    return RuleResult(rule, "violated" if result else "satisfied")  # exclude: matching the rule is the violation


# --------------------------------------------------------------------------- one scheme


def evaluate_scheme(scheme: SchemeRules, profile: Profile) -> SchemeResult:
    results = [evaluate_rule(r, profile) for r in scheme.rules]
    res = SchemeResult(scheme=scheme, state="eligible", rule_results=results)

    for rr in results:
        r = rr.rule
        if rr.outcome == "violated":
            res.unmet.append(("Excluded: " if r.kind == "exclude" else "Not met: ") + r.description)
            res.evidence += r.evidence
        elif rr.outcome == "satisfied":
            if r.kind == "require":  # a passed exclusion ("professionals are excluded") is not worth listing as a met condition
                res.met.append(r.description)
            res.evidence += r.evidence
        elif rr.outcome == "unknown":
            field_name = vocab.ATTRIBUTE_TO_FIELD[r.attribute]
            if field_name not in res.missing_fields:
                res.missing_fields.append(field_name)
        elif rr.outcome == "verify":
            res.to_verify.append(r.description)
            res.evidence += r.evidence

    if res.unmet:
        res.state = "not_eligible"
    elif res.missing_fields:
        res.state = "insufficient_information"
    elif res.to_verify:
        res.state = "possibly_eligible"
    else:
        res.state = "eligible"

    judged = [rr for rr in results if rr.rule.kind in ("require", "support")]
    good = sum(1 for rr in judged if rr.outcome in ("satisfied", "supported"))
    res.fit = good / len(judged) if judged else 0.5
    return res


def evaluate_all(schemes: list[SchemeRules], profile: Profile) -> list[SchemeResult]:
    return [evaluate_scheme(s, profile) for s in schemes]


# --------------------------------------------------------------------------- ranking


def source_authority(titles: list[str]) -> float:
    """Evidence quality (DRD s2.1 FR-07): how authoritative the source documents are.
    Gazette / operational guidelines / government orders > ministry (PIB) notes > state-portal summaries."""
    best = 0.4
    for t in titles:
        low = t.lower()
        if any(k in low for k in ("gazette", "operational guidelines", "g.o.", "guidelines")):
            best = max(best, 1.0)
        elif "pib" in low or "launch" in low or "press note" in low or "act " in low or " act" in low:
            best = max(best, 0.8)
        elif any(k in low for k in ("summary", "salient", "copy")):
            best = max(best, 0.6)
        else:
            best = max(best, 0.7)
    return best


W_STATE, W_RELEVANCE, W_FIT, W_EVIDENCE = 0.45, 0.30, 0.15, 0.10


def rank(results: list[SchemeResult], relevance: dict[str, float] | None = None) -> list[SchemeResult]:
    """Order by eligibility state, relevance to the citizen's question, profile fit and evidence quality
    (DRD FR-07 "rank by relevance, eligibility fit and evidence quality"). `relevance` maps scheme key -> 0..1;
    without a question every scheme is equally relevant (0.5)."""
    for r in results:
        rel = 0.5 if relevance is None else relevance.get(r.scheme.key, 0.0)
        r.score = (W_STATE * STATE_SCORE[r.state] + W_RELEVANCE * rel + W_FIT * r.fit
                   + W_EVIDENCE * source_authority(r.scheme.source_titles))
    return sorted(results, key=lambda r: (-r.score, r.scheme.name))
