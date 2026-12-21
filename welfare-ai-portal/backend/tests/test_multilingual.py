"""Phase 6: Telugu question -> English search query, and Telugu wording of the eligibility cards."""

import uuid

from app.eligibility.cli import DEFAULT_RULES
from app.eligibility.rules import load_rules
from app.llm import translate
from app.llm.client import LLMError, LLMResult
from app.localize import localize_recommendations, te, telugu_texts
from app.schemas import SchemeRecommendation


class _Client:
    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def complete(self, system, user, temperature=0.0):
        self.calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        return LLMResult(text=self.reply, model="fake", seconds=0.0, tokens=10)


def setup_function(_):
    translate._memo.clear()


def test_a_good_translation_is_used_and_cached():
    c = _Client('"PM-KISAN annual financial assistance"')
    q = "రైతులకు ఏడాదికి ఎంత సహాయం?"
    assert translate.to_english(q, c) == "PM-KISAN annual financial assistance"
    assert translate.to_english(q, c) == "PM-KISAN annual financial assistance"
    assert c.calls == 1


def test_bad_translations_are_rejected_so_the_original_question_is_searched():
    q = "రైతులకు ఎంత సహాయం?"
    for bad in ["", "రైతులకు ఎంత సహాయం?", "line one\nline two", "x" * 300, "한국어 질문", "Here is the answer: " + "ఎంత"]:
        translate._memo.clear()
        assert translate.to_english(q, _Client(bad)) is None


def test_an_unreachable_model_is_not_cached():
    c = _Client(LLMError("down"))
    assert translate.to_english("ఎంత?", c) is None
    c.reply = "how much"
    assert translate.to_english("ఎంత?", c) == "how much"


def test_every_fixed_scheme_text_has_a_telugu_version():
    texts = set()
    for s in load_rules(DEFAULT_RULES):
        texts.add(s.summary)
        texts.update(r.description for r in s.rules)
    missing = [t for t in texts if t not in telugu_texts()]
    assert not missing, f"{len(missing)} texts without Telugu, run python -m app.llm.translate_rules: {missing[:2]}"


def test_reasons_keep_their_meaning_prefix_in_telugu():
    rule = next(r for s in load_rules(DEFAULT_RULES) for r in s.rules)
    assert te("Not met: " + rule.description).startswith("తీరలేదు: ")
    assert te("Excluded: " + rule.description).startswith("మినహాయింపు: ")
    assert te("something with no entry") == "something with no entry"


def test_recommendations_are_localized_only_for_telugu():
    s = load_rules(DEFAULT_RULES)[0]
    rec = SchemeRecommendation(scheme_id=uuid.uuid4(), scheme_name=s.name, summary=s.summary, eligibility_state="possibly_eligible",
                               reasons=[s.rules[0].description], to_verify=[s.rules[0].description], citations=[], next_step="n")
    assert localize_recommendations([rec], "en")[0].summary == s.summary
    out = localize_recommendations([rec], "te")[0]
    assert out.summary != s.summary and out.reasons[0] != s.rules[0].description and out.scheme_name == s.name


def test_a_question_typed_in_telugu_is_answered_in_telugu_even_on_an_english_page(client):
    r = client.post("/api/v1/chat", json={"message": "రైతులకు పథకాలు", "language": "en"}).json()
    assert r["language"] == "te"
    r = client.post("/api/v1/chat", json={"message": "schemes for farmers", "language": "en"}).json()
    assert r["language"] == "en"
