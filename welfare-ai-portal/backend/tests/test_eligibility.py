"""Phase 4 tests: the matching logic, ranking, the labelled cases (and that they can catch bugs), the evidence validator
and the database round trip."""

from pathlib import Path

import pytest

from app.db import SessionLocal
from app.eligibility import engine
from app.eligibility.cases import load_cases, run_cases
from app.eligibility.engine import evaluate_scheme, rank
from app.eligibility.rules import Evidence, Rule, SchemeRules, check_structure, load_rules
from app.eligibility.store import load_from_db, normalize, sync_to_db, validate_evidence
from app.ingest import service
from app.ingest.service import DocMeta, SchemeMeta
from test_ingest import OFFICIAL, make_pdf

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "data" / "schemes" / "rules.yaml"
CASES = ROOT / "data" / "eval" / "eligibility_cases.yaml"


def ev(doc="Doc", page=1, quote="q"):
    return [Evidence(document=doc, page=page, quote=quote)]


def rule(key, kind, attribute=None, operator=None, value=None, desc=None):
    return Rule(key=key, kind=kind, description=desc or key, attribute=attribute, operator=operator, value=value, evidence=ev())


def scheme(*rules, key="s", name="Scheme S", titles=None):
    return SchemeRules(key=key, name=name, sector="Housing", level="central", summary="s", source_titles=titles or [], rules=list(rules))


# =============================================================== the matching logic


def test_state_decision_order():
    age18 = rule("age", "require", "age", "gte", 18)
    urban = rule("urban", "require", "area_type", "eq", "urban")
    check = rule("check", "verify")

    assert evaluate_scheme(scheme(age18), {"age": 30}).state == "eligible"  # nothing left to check
    assert evaluate_scheme(scheme(age18, check), {"age": 30}).state == "possibly_eligible"  # something the profile cannot answer
    assert evaluate_scheme(scheme(age18, urban, check), {"age": 30}).state == "insufficient_information"  # area missing
    assert evaluate_scheme(scheme(age18, urban, check), {"age": 30, "area_type": "rural"}).state == "not_eligible"
    # a definite violation wins over missing information
    res = evaluate_scheme(scheme(age18, urban), {"age": 12})
    assert res.state == "not_eligible" and res.missing_fields == ["area_type" and "location"] and "Not met: age" in res.unmet


def test_exclude_support_and_verify_semantics():
    no_gov = rule("no-gov", "exclude", "occupation", "in", ["government_employee"])
    farmer = rule("farmer", "support", "occupation", "in", ["farmer"])
    s = scheme(no_gov, farmer)
    assert evaluate_scheme(s, {"occupation": "government_employee"}).state == "not_eligible"
    assert evaluate_scheme(s, {"occupation": "student"}).state == "eligible"
    assert evaluate_scheme(s, {}).state == "insufficient_information"  # an exclusion cannot be ruled out without the occupation
    # a support rule raises fit but never decides
    fit_farmer = evaluate_scheme(s, {"occupation": "farmer"}).fit
    fit_student = evaluate_scheme(s, {"occupation": "student"}).fit
    assert fit_farmer > fit_student and evaluate_scheme(s, {"occupation": "student"}).state == "eligible"


def test_income_bands_and_straddling_limits():
    le_6 = scheme(rule("inc", "require", "income", "lte", 600_000))
    assert evaluate_scheme(le_6, {"income_band": "up_to_3_lakh"}).state == "eligible"
    assert evaluate_scheme(le_6, {"income_band": "3_to_6_lakh"}).state == "eligible"  # upper limit is inclusive
    assert evaluate_scheme(le_6, {"income_band": "6_to_9_lakh"}).state == "not_eligible"
    odd = scheme(rule("inc", "require", "income", "lte", 450_000))  # falls INSIDE the 3-6 lakh band: cannot decide
    assert evaluate_scheme(odd, {"income_band": "3_to_6_lakh"}).state == "insufficient_information"
    assert evaluate_scheme(odd, {"income_band": "up_to_3_lakh"}).state == "eligible"
    assert evaluate_scheme(odd, {"income_band": "above_9_lakh"}).state == "not_eligible"


def test_missing_fields_name_the_profile_field_to_ask_for():
    s = scheme(rule("a", "require", "age", "gte", 18), rule("b", "require", "state", "in", ["Andhra Pradesh"]),
               rule("c", "require", "area_type", "eq", "rural"), rule("d", "exclude", "occupation", "in", ["professional"]))
    res = evaluate_scheme(s, {})
    assert res.state == "insufficient_information" and res.missing_fields == ["age", "location", "occupation"]  # state+area share 'location'


def test_ranking_orders_by_state_then_relevance_then_fit():
    elig = evaluate_scheme(scheme(rule("a", "require", "age", "gte", 18), key="elig", name="A elig"), {"age": 30})
    poss = evaluate_scheme(scheme(rule("a", "require", "age", "gte", 18), rule("v", "verify"), key="poss", name="B poss"), {"age": 30})
    insuf = evaluate_scheme(scheme(rule("a", "require", "age", "gte", 18), key="insuf", name="C insuf"), {})
    nope = evaluate_scheme(scheme(rule("a", "require", "age", "gte", 18), key="nope", name="D nope"), {"age": 5})
    assert [r.scheme.key for r in rank([nope, insuf, poss, elig])] == ["elig", "poss", "insuf", "nope"]
    # relevance to the question can lift a "possibly" scheme above an "eligible" one that does not match the question
    ranked = rank([elig, poss], relevance={"elig": 0.0, "poss": 1.0})
    assert ranked[0].scheme.key == "poss"
    assert [r.scheme.key for r in rank([poss, elig], relevance=None)] == ["elig", "poss"]  # no question: state decides


def test_source_authority_prefers_official_guidelines_over_summaries():
    assert engine.source_authority(["PM-KISAN Operational Guidelines (Revised)"]) > engine.source_authority(["PMEGP summary (UP portal)"])
    assert engine.source_authority(["Press Note - Launch of PMSBY"]) < engine.source_authority(["Gazette notification S.O. 2382(E)"])


# =============================================================== the real rules and the labelled cases


def test_the_real_rules_are_structurally_valid():
    schemes = load_rules(RULES)
    assert check_structure(schemes) == []
    assert len(schemes) >= 16 and all(r.evidence for s in schemes for r in s.rules)
    assert all(s.rules for s in schemes)


def test_labelled_cases_meet_the_target_and_regress_to_nothing():
    report = run_cases(load_rules(RULES), load_cases(CASES))
    wrong = [(p.case, p.scheme, p.expected, p.got) for p in report.pairs if not p.ok]
    assert len(report.pairs) >= 200
    assert report.accuracy >= 0.90, wrong  # the paper's target
    assert report.accuracy == 1.0, wrong  # and the labels are a specification: no silent drift
    assert report.missing_accuracy == 1.0


@pytest.mark.parametrize("breakage", ["strict-age", "exclude-as-require", "unknown-as-violation"])
def test_the_labelled_cases_catch_deliberate_bugs(monkeypatch, breakage):
    """A test set that cannot fail proves nothing: break the engine in three plausible ways and expect the cases to notice."""
    original_test = engine._test
    original_eval = engine.evaluate_rule

    if breakage == "strict-age":
        def broken(rule_, actual):
            if rule_.attribute == "age" and rule_.operator == "gte" and actual is not None:
                return actual > rule_.value  # off-by-one at every minimum age
            return original_test(rule_, actual)
        monkeypatch.setattr(engine, "_test", broken)
    elif breakage == "exclude-as-require":
        def broken_eval(rule_, profile):
            if rule_.kind == "exclude":
                rule_ = Rule(**{**rule_.__dict__, "kind": "require"})
            return original_eval(rule_, profile)
        monkeypatch.setattr(engine, "evaluate_rule", broken_eval)
    else:
        def broken_eval(rule_, profile):
            res = original_eval(rule_, profile)
            return engine.RuleResult(rule_, "violated") if res.outcome == "unknown" else res
        monkeypatch.setattr(engine, "evaluate_rule", broken_eval)

    report = run_cases(load_rules(RULES), load_cases(CASES))
    assert report.accuracy < 1.0 or report.missing_accuracy < 1.0, f"the cases did not notice '{breakage}'"


# =============================================================== evidence validator + database round trip


@pytest.fixture()
def db(client):  # `client` first so the tables exist
    with SessionLocal() as session:
        yield session


def _verified_doc(db, title, text):
    data = make_pdf([[("1. Rules", 18), (text, 11)]])
    d = service.ingest_bytes(db, data, "x.pdf", DocMeta(title=title, source_url=OFFICIAL, version="v1",
                                                        scheme=SchemeMeta(name=title, sector="Housing"))).document
    service.verify(db, d.document_id)
    return d


def test_normalize_ignores_quotes_dashes_and_spacing():
    assert normalize("Farmers’ families –  all\nlandholders") == normalize("Farmers' families - all landholders")


def test_validator_accepts_real_quotes_and_rejects_invented_ones(db):
    import uuid

    u = uuid.uuid4().hex[:6]
    title = f"Pension order {u}"
    _verified_doc(db, title, "Persons aged 60 years or above and belonging to poor families are eligible for the monthly pension.")
    good = rule("age", "require", "age", "gte", 60)
    good.evidence = [Evidence(document=title, page=1, quote="aged 60 years or above")]
    s = scheme(good, key=f"ok-{u}", name=f"Scheme ok {u}", titles=[title])
    assert validate_evidence(db, [s]) == []
    assert s.rules[0].evidence[0].document_id  # resolved to the real document

    bad_quote = scheme(rule("x", "require", "age", "gte", 60), key=f"b1-{u}", name=f"n1 {u}")
    bad_quote.rules[0].evidence = [Evidence(document=title, page=1, quote="aged 55 years or above")]  # invented threshold
    wrong_page = scheme(rule("x", "require", "age", "gte", 60), key=f"b2-{u}", name=f"n2 {u}")
    wrong_page.rules[0].evidence = [Evidence(document=title, page=2, quote="aged 60 years or above")]
    no_doc = scheme(rule("x", "require", "age", "gte", 60), key=f"b3-{u}", name=f"n3 {u}")
    no_doc.rules[0].evidence = [Evidence(document="No such document", page=1, quote="aged 60")]
    problems = validate_evidence(db, [bad_quote, wrong_page, no_doc])
    assert any("quote not found" in p for p in problems) and any("no page 2" in p for p in problems) and any("no VERIFIED document" in p for p in problems)


def test_a_rule_cannot_rest_on_an_unverified_document(db):
    import uuid

    u = uuid.uuid4().hex[:6]
    title = f"Unchecked circular {u}"
    data = make_pdf([[("1. Rules", 18), ("Everyone above 18 years is eligible for the benefit under this circular.", 11)]])
    service.ingest_bytes(db, data, "u.pdf", DocMeta(title=title, source_url=OFFICIAL))  # parsed, NOT verified
    r = rule("age", "require", "age", "gte", 18)
    r.evidence = [Evidence(document=title, page=1, quote="above 18 years")]
    assert any("no VERIFIED document" in p for p in validate_evidence(db, [scheme(r, key=f"u-{u}", name=f"nv {u}")]))


def test_sync_and_load_round_trip_and_removal(db):
    import uuid

    u = uuid.uuid4().hex[:6]
    title = f"Housing note {u}"
    original = _verified_doc(db, title, "Urban families with annual income up to 3 lakh and no pucca house are eligible under the scheme.")
    r1 = rule("urban", "require", "area_type", "eq", "urban", "You live in an urban area.")
    r2 = rule("pucca", "verify", desc="You have no pucca house.")
    for r in (r1, r2):
        r.evidence = [Evidence(document=title, page=1, quote="no pucca house")]
    s = scheme(r1, r2, key=f"hn-{u}", name=f"Housing scheme {u}", titles=[title])
    assert validate_evidence(db, [s]) == []
    assert sync_to_db(db, [s]) == {"schemes": 1, "rules": 2}
    assert sync_to_db(db, [s]) == {"schemes": 1, "rules": 2}  # idempotent

    loaded = next(x for x in load_from_db(db) if x.name == f"Housing scheme {u}")
    assert [r.key for r in loaded.rules] == ["urban", "pucca"] and loaded.rules[1].kind == "verify" and loaded.rules[1].attribute is None
    assert loaded.rules[0].evidence[0].quote == "no pucca house" and loaded.rules[0].evidence[0].document == title
    assert evaluate_scheme(loaded, {"area_type": "urban"}).state == "possibly_eligible"

    s.rules = [r1]  # rule removed from rules.yaml -> removed from the database
    sync_to_db(db, [s])
    assert [r.key for r in next(x for x in load_from_db(db) if x.name == f"Housing scheme {u}").rules] == ["urban"]

    replacement = service.ingest_bytes(
        db, make_pdf([[("2. New rules", 18), ("Families with no pucca house can apply under the revised housing programme.", 11)]]),
        "new.pdf", DocMeta(title=title, source_url=OFFICIAL, version="v2")
    ).document
    _, retired = service.verify(db, replacement.document_id)
    assert original.document_id in retired
    assert all(x.name != s.name for x in load_from_db(db))
    assert validate_evidence(db, [s]) == []
    sync_to_db(db, [s])
    assert any(x.name == s.name for x in load_from_db(db))


# =============================================================== recommendations: the chat step and the API


@pytest.fixture(scope="module")
def real_rules(client):
    """The real rules.yaml written to the test database (evidence quotes are validated separately against the live corpus)."""
    with SessionLocal() as session:
        from app.models import Document

        schemes = load_rules(RULES)
        for scheme_def in schemes:
            doc = Document(title=scheme_def.name, status="verified", source_url=OFFICIAL)
            session.add(doc)
            session.flush()
            for rule_def in scheme_def.rules:
                for evidence in rule_def.evidence:
                    evidence.document_id = str(doc.document_id)
                    evidence.document_title = evidence.document
        sync_to_db(session, schemes)


FARMER = {"age": 32, "occupation": "farmer", "income_band": "up_to_3_lakh", "location": "Andhra Pradesh", "area_type": "rural", "social_category": "obc"}


def _hit(title, sim=0.9):
    from app.rag.retrieval import Hit

    h = Hit(chunk_id=None, document_id=None, title=title, version=None, source_url=None, last_verified=None, page=1, section=None,
            text="t", sector=None, scheme_name=None, score=1.0)
    h.vector_similarity = sim
    return h


def test_a_discovery_question_ranks_all_schemes_and_hides_the_ones_you_cannot_get(db, real_rules):
    from app.pipeline import recommend
    from app.schemas import ProfileIn

    recs, asked = recommend(db, "What schemes can a farmer get?", [], ProfileIn(**FARMER), "en")
    assert 1 <= len(recs) <= 5
    assert recs[0].scheme_name.startswith("PM-KISAN")  # a farmer's best fit
    assert all(r.eligibility_state != "not_eligible" for r in recs)
    top = recs[0]
    assert top.summary and top.to_verify and top.citations and top.citations[0].excerpt  # explained and sourced
    assert top.next_step


def test_a_question_about_one_scheme_explains_why_you_are_not_eligible(db, real_rules):
    from app.pipeline import recommend
    from app.schemas import ProfileIn

    hits = [_hit("PMAY-Urban 2.0 launch background note (PIB, Sep 2024)")]
    recs, _ = recommend(db, "How much does PMAY urban give?", hits, ProfileIn(**FARMER), "en")  # a rural farmer asks about the urban scheme
    assert [r.scheme_name for r in recs] == ["Pradhan Mantri Awas Yojana - Urban 2.0 (PMAY-U 2.0)"]
    r = recs[0]
    assert r.eligibility_state == "not_eligible" and any("urban area" in x for x in r.reasons)
    assert any("for eligible urban poor and middle-class families" in (c.excerpt or "") for c in r.citations)  # the source of the rule


def test_the_chat_asks_for_the_details_that_block_the_most_schemes(db, real_rules):
    from app.pipeline import recommend
    from app.schemas import ProfileIn

    recs, asked = recommend(db, "What schemes can I get?", [], ProfileIn(age=30), "en")
    assert recs and all(r.eligibility_state != "not_eligible" for r in recs)
    assert set(asked) >= {"location", "occupation"} and len(asked) <= 3  # what stops several schemes from being decided
    assert asked[0] == "location"  # location blocks the most schemes (state-only and rural/urban-only ones)
    full, none_needed = recommend(db, "What schemes can a farmer get?", [], ProfileIn(**FARMER), "en")
    assert none_needed == []  # a complete profile: nothing more to ask


def test_recommendations_endpoint_supports_guests_and_saved_profiles(client, citizen_headers, real_rules):
    assert client.get("/api/v1/recommendations").json()
    directory = client.get("/api/v1/schemes?language=te").json()
    assert any(s["name"].startswith("PM-KISAN") for s in directory)
    assert all(set(s) == {"name", "sector", "summary"} for s in directory)
    assert client.post("/api/v1/profile", headers=citizen_headers, json=FARMER).status_code == 200
    r = client.get("/api/v1/recommendations", headers=citizen_headers)
    assert r.status_code == 200
    body = r.json()
    assert body and body[0]["scheme_name"].startswith("PM-KISAN") and all(x["eligibility_state"] != "not_eligible" for x in body)
    everything = client.get("/api/v1/recommendations", headers=citizen_headers, params={"include_not_eligible": True, "limit": 20}).json()
    assert len(everything) > len(body) and any(x["eligibility_state"] == "not_eligible" for x in everything)
    housing = client.get("/api/v1/recommendations", headers=citizen_headers, params={"sector": "Housing"}).json()
    assert housing and all("Awaas" in x["scheme_name"] or "Awas" in x["scheme_name"] for x in housing)  # only housing schemes, the rural one for a farmer


def test_a_discovery_question_is_answered_even_when_no_passage_matches(monkeypatch, db, real_rules):
    """Found live: "What schemes can I get?" resembles no single passage, so the search returns nothing - the citizen's
    profile must still produce a shortlist instead of the "cannot verify" refusal."""
    from types import SimpleNamespace

    from app import pipeline
    from app.schemas import ProfileIn

    class PgLike:  # the real session, but reporting PostgreSQL so the pipeline takes the retrieval path
        def __init__(self, inner):
            self._inner = inner

        def get_bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        def begin_nested(self):
            return pipeline_null()

        def __getattr__(self, name):
            return getattr(self._inner, name)

    def pipeline_null():
        from test_rag import _NullContext

        return _NullContext()

    monkeypatch.setattr(pipeline, "retrieve_evidence", lambda *a, **k: [])  # the passage search finds nothing
    res = pipeline.run_pipeline("What schemes can I get?", "en", ProfileIn(**FARMER), db=PgLike(db))
    assert res.status == "answered" and res.recommendations and res.recommendations[0].scheme_name.startswith("PM-KISAN")
    res2 = pipeline.run_pipeline("How do I cook biryani?", "en", ProfileIn(**FARMER), db=PgLike(db))  # NOT a discovery question
    assert res2.status == "no_evidence" and not res2.recommendations
    res3 = pipeline.run_pipeline("What schemes can I get?", "en", ProfileIn(age=30), db=PgLike(db))
    assert res3.recommendations and set(res3.clarification_fields) >= {"location", "occupation"}  # sparse profile: asks for what blocks schemes
