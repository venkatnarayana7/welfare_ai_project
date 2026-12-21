"""Telugu wording for the eligibility cards (roadmap phase 6).

The scheme summaries and rule descriptions are fixed texts in `data/schemes/rules.yaml`. Their Telugu versions live in
`data/schemes/rules.te.yaml` (English text -> Telugu text), produced once by `python -m app.llm.translate_rules` and meant to
be reviewed by a Telugu speaker. They are NOT translated at request time: nothing about the citizen is sent anywhere, the
wording is the same every time and can be corrected in one file. Where a text has no Telugu entry the English is shown.
"""

from functools import lru_cache
from pathlib import Path

import yaml

TE_FILE = Path(__file__).resolve().parents[2] / "data" / "schemes" / "rules.te.yaml"
PREFIX_TE = {"Not met: ": "తీరలేదు: ", "Excluded: ": "మినహాయింపు: "}


@lru_cache(maxsize=1)
def telugu_texts() -> dict[str, str]:
    if not TE_FILE.exists():
        return {}
    data = yaml.safe_load(TE_FILE.read_text(encoding="utf-8")) or {}
    return {str(k): str(v) for k, v in (data.get("texts") or {}).items() if v}


def te(text: str) -> str:
    """Telugu for one fixed text (English when there is none yet)."""
    for prefix, te_prefix in PREFIX_TE.items():
        if text.startswith(prefix):
            return te_prefix + telugu_texts().get(text[len(prefix):], text[len(prefix):])
    return telugu_texts().get(text, text)


def localize_recommendations(recs: list, language: str) -> list:
    """Copies of the recommendations with summary, reasons and to-check items in the citizen's language."""
    if language != "te":
        return recs
    return [r.model_copy(update={"summary": te(r.summary) if r.summary else r.summary,
                                 "reasons": [te(x) for x in r.reasons],
                                 "to_verify": [te(x) for x in r.to_verify]}) for r in recs]
