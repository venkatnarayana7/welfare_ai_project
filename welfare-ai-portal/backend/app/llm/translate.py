"""Telugu question -> English search query (Arch M2 "multilingual", roadmap phase 6).

The official documents are in English, and the keyword half of the hybrid search only reads Latin words. A Telugu question
is therefore translated to a short English search query before retrieval. Only the question text is sent to the model
(never a profile, name or account), and the translation is used for SEARCH only: the citizen still gets the answer in
Telugu, written from the English passages and cited to them.

Safety: if the model is unreachable, or returns something that does not look like a short English query, the caller keeps
the original question (the phase-3 cross-lingual search), so translation can only help, never block an answer.
"""

import re

from app.llm.client import LLMError

SYSTEM = ("You turn a citizen's question about Indian government welfare schemes (English or Telugu) into ONE English search query for the official "
          "scheme documents. Keep scheme names and acronyms exactly (PM-KISAN, PMAY, Ayushman Bharat, SVANidhi...) and every number. "
          "Add ONLY the words official documents use for what the citizen actually asks, never for anything else. Examples of the idea: "
          "asks how much / what it pays -> financial benefit amount; asks who can apply -> eligibility criteria; asks what to bring -> documents required; "
          "asks how to apply -> application procedure. "
          "At most 20 words. Reply with ONLY the query, no quotes, no explanation.")

_TELUGU = re.compile("[ఀ-౿]")


def looks_like_query(text: str, original: str) -> bool:
    """A usable query: short, one line, Latin letters only (so no Telugu is left over)."""
    text = text.strip()
    if not text or len(text) > 240 or "\n" in text or _TELUGU.search(text):
        return False
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 3 and all(c.isascii() for c in letters)


_memo: dict[str, str | None] = {}


def to_english(question: str, client) -> str | None:
    """English search query for a question in either language (translated if Telugu, plus the words the documents use), or None."""
    question = question.strip()
    if question in _memo:
        return _memo[question]
    try:
        res = client.complete(SYSTEM, question, temperature=0.0)
    except LLMError:
        return None  # not cached: a rate limit is temporary
    text = res.text.strip().strip("\"'`“”")
    result = text if looks_like_query(text, question) else None
    if len(_memo) > 2000:
        _memo.clear()
    _memo[question] = result
    return result
