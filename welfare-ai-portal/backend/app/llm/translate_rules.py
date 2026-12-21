"""One-off: translate the fixed scheme texts (summaries + rule descriptions) into Telugu with the hosted model.

    python -m app.llm.translate_rules            # writes data/schemes/rules.te.yaml (only texts not translated yet)

The output is a plain reviewable file. A Telugu speaker should read it before the portal is shown to citizens
(machine translation of eligibility wording must be checked by a person). Only fixed public texts are sent, never user data.
"""

import json
import re
import sys
import time

import yaml

from app.eligibility.cli import DEFAULT_RULES
from app.eligibility.rules import load_rules
from app.llm.client import get_llm
from app.localize import TE_FILE

SYSTEM = ("You translate short sentences about Indian government welfare scheme rules from English into simple, clear Telugu for citizens. "
          "Keep scheme names, acronyms (PM-KISAN, PMAY, EWS, SC, ST, OBC), numbers and rupee amounts exactly as written (use Rs / ₹ as given). "
          "Reply with ONLY a JSON object mapping each input number (as a string) to its Telugu translation.")


def fixed_texts() -> list[str]:
    seen: dict[str, None] = {}
    for scheme in load_rules(DEFAULT_RULES):
        seen[scheme.summary] = None
        for r in scheme.rules:
            seen[r.description] = None
    return list(seen)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    llm = get_llm()
    if llm is None:
        print("GROQ_API_KEY is not set")
        return 1
    done = (yaml.safe_load(TE_FILE.read_text(encoding="utf-8")) or {}).get("texts", {}) if TE_FILE.exists() else {}
    todo = [t for t in fixed_texts() if t not in done]
    print(f"{len(done)} already translated, {len(todo)} to do")
    for i in range(0, len(todo), 3):
        batch = todo[i:i + 3]
        res = llm.complete(SYSTEM, json.dumps({str(n): t for n, t in enumerate(batch)}, ensure_ascii=False), temperature=0.0)
        m = re.search(r"\{.*\}", res.text, re.S)
        got = json.loads(m.group(0)) if m else {}
        for n, text in enumerate(batch):
            te_text = str(got.get(str(n), "")).strip()
            if te_text and re.search("[ఀ-౿]", te_text):
                done[text] = te_text
        print(f"  batch {i // 3 + 1}: {sum(1 for t in batch if t in done)}/{len(batch)} translated")
        TE_FILE.write_text("# Telugu wording of the fixed scheme texts (machine translated - to be reviewed by a Telugu speaker).\n"
                           + yaml.safe_dump({"texts": done}, allow_unicode=True, sort_keys=False, width=1000), encoding="utf-8")
        time.sleep(5)
    print(f"done: {len(done)} texts in {TE_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
