"""Grounding validator (DRD s4 step 9 "check unsupported claims and missing citations"; s14 "LLM hallucination").

Pure code, no model: an LLM answer is accepted only if ALL of these hold. If not, the pipeline retries once and then
falls back to showing the cited source passages, never an unchecked answer.

  1. every citation marker [n] points at a real evidence item, and there is at least one
  2. material sentences (anything that states something, i.e. not a question or a refusal) carry a citation (coverage >= MIN_COVERAGE)
  3. every number in a sentence appears in the evidence it cites (or in the eligibility statements / the citizen's own question)
  4. it does not claim the citizen IS eligible (rules only ever say "possibly" or "not eligible")
  5. it is written in the requested language
"""

import re
from dataclasses import dataclass, field

MIN_COVERAGE = 0.8
_TELUGU_DIGITS = str.maketrans("౦౧౨౩౪౫౬౭౮౯", "0123456789")
_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_MARK = re.compile(r"\[(\d+)\]")
_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
          "ten": "10", "twelve": "12", "fifteen": "15", "twenty": "20", "thirty": "30", "forty": "40", "fifty": "50",
          "sixty": "60", "seventy": "70", "eighty": "80", "ninety": "90", "hundred": "100"}
_OVERCONFIDENT = re.compile(r"\byou (are|re) (definitely |certainly )?eligible\b|\byou qualify\b|\byou (will|shall) (get|receive)\b|\byou are entitled\b", re.I)
_FOREIGN_SCRIPT = re.compile("[가-힯぀-ヿ一-鿿Ѐ-ӿ؀-ۿ]")
_REFUSAL = re.compile(r"cannot verify|can't verify|unable to verify|ధృవీకరించలేను", re.I)


@dataclass
class Validation:
    ok: bool
    text: str  # the answer with citation markers normalised to [n]
    problems: list[str] = field(default_factory=list)
    coverage: float = 1.0  # cited material sentences / material sentences
    grounding: float = 1.0  # supported numbers / all numbers
    cited: list[int] = field(default_factory=list)
    numbers: int = 0
    ungrounded_numbers: int = 0
    material: int = 0  # statements that needed a citation
    cited_material: int = 0  # ... and have one


def normalise(text: str) -> str:
    """Make citation markers uniform: 【1】 / [1,2] / ［1］ -> [1] [2]; markers that drifted after the full stop move before it."""
    text = text.replace("【", "[").replace("】", "]").replace("［", "[").replace("］", "]")
    text = re.sub(r"\[(\d+)\s*[,;]\s*(\d+)\]", r"[\1][\2]", text)
    text = re.sub(r"([.!?।])\s+((?:\[\d+\]\s*)+)", lambda m: " " + m.group(2).strip() + m.group(1) + " ", text)
    text = re.sub(r"(?<=[^\s\]])(\[\d+\])", r" \1", text)  # "year[1]" -> "year [1]", but keep "[1][2]" together
    return re.sub(r"[ \t]+", " ", text).strip()


def numbers_in(text: str) -> set[str]:
    """Numeric tokens, comma- and script-insensitive ("Rs.6,000/-" -> 6000; "13.06.2024" -> 13.06, 13, 06, 2024); number words count too."""
    text = text.translate(_TELUGU_DIGITS)
    out: set[str] = set()
    for m in _NUM.finditer(text):
        tok = m.group().rstrip(",.").replace(",", "")
        out.add(tok)
        out.update(part.lstrip("0") or "0" for part in tok.split(".") if part)
    for w in re.findall(r"[a-z]+", text.lower()):
        if w in _WORDS:
            out.add(_WORDS[w])
    return out


# A sentence ends at . ! ? or । followed by space and the START of a new sentence (a capital, a Telugu letter, a bracket or a
# quote) - NOT after an abbreviation or before a figure: "Rs. 6000 per year" and "No. 43" must stay in one sentence.
_SENTENCE_END = re.compile(r"(?<!\bRs)(?<!\bNo)(?<!\bDr)(?<!\bSt)(?<![\d])(?<=[.!?।])\s+(?=[A-Zఀ-౿(\[\"'“])|(?<=\d)(?<=[.!?।])\s+(?=[A-Zఀ-౿(\[\"'“])")


def _sentences(text: str) -> list[str]:
    parts: list[str] = []
    for line in text.split("\n"):
        line = line.strip().lstrip("-•*").strip()
        if line:
            parts += [p.strip() for p in _SENTENCE_END.split(line) if p.strip()]
    return parts


def _telugu_share(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    return sum(1 for c in letters if "ఀ" <= c <= "౿") / len(letters) if letters else 0.0


def validate_answer(answer: str, evidence: dict[int, str], language: str, allowed_extra: str = "", question: str = "") -> Validation:
    """`evidence` maps evidence number -> its text; `allowed_extra` is the eligibility statements given to the model."""
    text = normalise(answer)
    problems: list[str] = []
    extra_numbers = numbers_in(allowed_extra) | numbers_in(question)
    cited_all: list[int] = []
    material = cited_material = numbers_total = numbers_bad = 0

    for sent in _sentences(text):
        ids = [int(n) for n in _MARK.findall(sent)]
        cited_all += ids
        bad_ids = [n for n in ids if n not in evidence]
        if bad_ids:
            problems.append(f"cites evidence {bad_ids} which does not exist")
        valid = [n for n in ids if n in evidence]
        body = _MARK.sub("", sent).strip()
        is_material = not (body.endswith("?") or _REFUSAL.search(body) or len(body.split()) < 4)
        if is_material:
            material += 1
            if valid:
                cited_material += 1
        allowed = set(extra_numbers)
        for n in valid:
            allowed |= numbers_in(evidence[n])
        for num in numbers_in(body):
            numbers_total += 1
            if num not in allowed:
                numbers_bad += 1
                problems.append(f"number {num} is not in the evidence it cites" if valid else f"number {num} appears in an uncited sentence")
        if re.search(r"\b(?:all|every) (?:farmer |farming )?famil(?:y|ies)\b|(?<!అర్హత కలిగిన )(?<!అర్హత గల )ప్రతి రైతు కుటుంబానికి", body, re.I):
            problems.append("avoid implying universal coverage; describe eligible households and any documented conditions")
        if _OVERCONFIDENT.search(body):
            problems.append("claims the citizen is eligible (only rules may decide eligibility, and they say 'possibly')")

    coverage = cited_material / material if material else 1.0
    if not cited_all:
        problems.append("no citations")
    if coverage < MIN_COVERAGE:
        problems.append(f"only {cited_material} of {material} statements carry a citation")
    share = _telugu_share(text)
    if language == "te" and share < 0.2:
        problems.append("not written in Telugu")
    if language == "en" and share > 0.1:
        problems.append("not written in English")
    if _FOREIGN_SCRIPT.search(text):  # seen with the real model: a stray Korean "씩" inside a Telugu sentence
        problems.append("contains characters from an unexpected script (Korean, Chinese, Japanese, Cyrillic or Arabic)")

    return Validation(ok=not problems, text=text, problems=list(dict.fromkeys(problems)), coverage=coverage,
                      grounding=1.0 if not numbers_total else (numbers_total - numbers_bad) / numbers_total,
                      cited=sorted(set(cited_all)), numbers=numbers_total, ungrounded_numbers=numbers_bad,
                      material=material, cited_material=cited_material)
