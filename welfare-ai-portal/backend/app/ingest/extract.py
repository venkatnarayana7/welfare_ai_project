"""Text extraction for source documents (DRD s6.1 offline ingestion, FR-04).

PDF  -> PyMuPDF text per page; OCR fallback for scanned pages when Tesseract is installed.
HTML / plain text are accepted too (FR-03: "PDFs/HTML/text").

Page numbers and heading lines are kept on purpose: roadmap phase 3 chunks by section and every
citation must be able to say "title, version, page, section" (DRD s6.1, s4 step 8).

Quality gate (DRD s14 "OCR errors"): a document that parses badly is NOT trusted silently - it gets
status "needs_review" so a person checks it before it can enter the knowledge base.
"""

import re
import shutil
import statistics
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser

import pymupdf

MIN_PAGE_CHARS = 40  # a page with fewer characters counts as "low text" (probably scanned)
MAX_LOW_TEXT_SHARE = 0.20
MAX_REPLACEMENT_SHARE = 0.02  # U+FFFD share above this = garbled text
# Stray symbols that bad OCR text layers produce ("POST ~~ATRiC", "frotn"). Measured on the real corpus:
# clean official PDFs stay at or below 0.25 per 1,000 characters, a badly scanned one reached 2.4.
NOISE_SYMBOLS = "~^|¬`"
MAX_NOISE_PER_1K = 1.0
MAX_HEADINGS_PER_PAGE = 15


class ParseError(Exception):
    """The file cannot be read at all (corrupt, encrypted, unsupported type)."""


@dataclass
class ParsedPage:
    page: int  # 1-based, as printed in citations
    text: str
    headings: list[str] = field(default_factory=list)
    ocr: bool = False


@dataclass
class ParsedDocument:
    pages: list[ParsedPage]
    status: str  # "parsed" | "needs_review"
    notes: list[str]
    metrics: dict


def ocr_available() -> bool:
    return shutil.which("tesseract") is not None


# --------------------------------------------------------------------------- cleaning

_APOSTROPHE = re.compile(r"(?<=\w)�(?=(?:s|t|re|ll|ve|d|m)\b)")


def clean_text(text: str) -> str:
    text = text.replace("\x00", "")
    text = _APOSTROPHE.sub("'", text)  # "India�s" -> "India's" (broken curly apostrophe in some PDFs)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def detect_language(text: str) -> str:
    """'te' when Telugu script is a large share of the letters, else 'en'. Used for a sanity check
    against the language declared in the manifest, not for answering (that is roadmap phase 6)."""
    telugu = sum(1 for c in text if "ఀ" <= c <= "౿")
    letters = sum(1 for c in text if c.isalpha())
    return "te" if letters and telugu / letters > 0.2 else "en"


# --------------------------------------------------------------------------- PDF


def _page_headings(page: "pymupdf.Page") -> list[str]:
    """Heading candidates: short lines set larger than the page's body text, or bold at body size."""
    lines: list[tuple[str, float, bool]] = []
    sizes: Counter[float] = Counter()
    for block in page.get_text("dict").get("blocks", []):
        for line in block.get("lines", []):
            spans = [s for s in line.get("spans", []) if s["text"].strip()]
            if not spans:
                continue
            text = " ".join(s["text"].strip() for s in spans).strip()
            size = round(max(s["size"] for s in spans), 1)
            bold = all(s["flags"] & 16 or "bold" in s["font"].lower() for s in spans)
            lines.append((text, size, bold))
            for s in spans:
                sizes[round(s["size"], 1)] += len(s["text"])
    if not sizes:
        return []
    body = sizes.most_common(1)[0][0]
    out: list[str] = []
    for text, size, bold in lines:
        if 3 <= len(text) <= 120 and (size >= body * 1.15 or (bold and size >= body * 0.98)):
            if text not in out:
                out.append(text)
    return out[:MAX_HEADINGS_PER_PAGE]


def _parse_pdf(data: bytes, language: str) -> ParsedDocument:
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - any open failure means unreadable
        raise ParseError(f"Not a readable PDF: {exc}") from exc
    if doc.needs_pass:
        raise ParseError("PDF is password-protected")

    can_ocr = ocr_available()
    pages: list[ParsedPage] = []
    ocr_failed = 0
    for i, page in enumerate(doc, start=1):
        text = clean_text(page.get_text("text"))
        used_ocr = False
        if len(text) < MIN_PAGE_CHARS and page.get_images() and can_ocr:
            try:
                tp = page.get_textpage_ocr(language="tel+eng" if language == "te" else "eng", dpi=200, full=True)
                text = clean_text(page.get_text("text", textpage=tp))
                used_ocr = True
            except Exception:  # noqa: BLE001 - missing language data etc.; fall through to the quality gate
                ocr_failed += 1
        pages.append(ParsedPage(page=i, text=text, headings=_page_headings(page) if text else [], ocr=used_ocr))
    return _assess(pages, can_ocr=can_ocr, ocr_failed=ocr_failed, extra_notes=[])


# --------------------------------------------------------------------------- HTML / text


class _TextOnly(HTMLParser):
    _SKIP = {"script", "style", "noscript", "head"}
    _BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table"}

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.headings: list[str] = []
        self._skip = 0
        self._in_heading = False
        self._heading_buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip += 1
        if tag in self._BLOCK:
            self.parts.append("\n")
        if tag in {"h1", "h2", "h3", "h4"}:
            self._in_heading, self._heading_buf = True, []

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip:
            self._skip -= 1
        if tag in {"h1", "h2", "h3", "h4"} and self._in_heading:
            self._in_heading = False
            h = " ".join("".join(self._heading_buf).split())
            if h:
                self.headings.append(h)
        if tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._skip:
            return
        self.parts.append(data)
        if self._in_heading:
            self._heading_buf.append(data)


def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16"):
        try:
            return data.decode(enc)
        except UnicodeError:
            continue
    return data.decode("latin-1", errors="replace")


def _parse_html(data: bytes) -> ParsedDocument:
    p = _TextOnly()
    p.feed(_decode(data))
    text = clean_text("".join(p.parts))
    return _assess([ParsedPage(page=1, text=text, headings=p.headings[:MAX_HEADINGS_PER_PAGE])], can_ocr=False, ocr_failed=0, extra_notes=[])


def _parse_text(data: bytes) -> ParsedDocument:
    raw = _decode(data)
    chunks = raw.split("\f") if "\f" in raw else [raw]  # form feed = page break
    pages = [ParsedPage(page=i, text=clean_text(c)) for i, c in enumerate(chunks, start=1)]
    return _assess(pages, can_ocr=False, ocr_failed=0, extra_notes=[])


# --------------------------------------------------------------------------- quality gate


def _assess(pages: list[ParsedPage], can_ocr: bool, ocr_failed: int, extra_notes: list[str]) -> ParsedDocument:
    notes = list(extra_notes)
    total_chars = sum(len(p.text) for p in pages)
    low = [p.page for p in pages if len(p.text) < MIN_PAGE_CHARS]
    repl = sum(p.text.count("�") for p in pages)
    repl_share = repl / total_chars if total_chars else 0.0
    all_text = "\n".join(p.text for p in pages)

    problems = False
    if not pages or total_chars == 0:
        problems = True
        notes.append("No extractable text." + ("" if can_ocr else " Looks scanned and Tesseract OCR is not installed."))
    elif len(low) / len(pages) > MAX_LOW_TEXT_SHARE:
        problems = True
        notes.append(f"{len(low)} of {len(pages)} pages have almost no text (pages {low[:10]}); likely scanned images - run OCR or check manually.")
    if repl_share > MAX_REPLACEMENT_SHARE:
        problems = True
        notes.append(f"Garbled characters: {repl_share:.1%} of the text could not be decoded.")
    elif repl:
        notes.append(f"{repl} undecodable character(s) left in the text (below the {MAX_REPLACEMENT_SHARE:.0%} limit).")
    noise = sum(all_text.count(c) for c in NOISE_SYMBOLS) / total_chars * 1000 if total_chars else 0.0
    if noise > MAX_NOISE_PER_1K:
        problems = True
        notes.append(f"Poor text layer: {noise:.1f} stray symbols per 1,000 characters (limit {MAX_NOISE_PER_1K:g}). "
                     "Probably a scan with bad OCR - numbers and names may be wrong; get a cleaner official copy or re-OCR it.")
    if ocr_failed:
        notes.append(f"OCR failed on {ocr_failed} page(s).")

    metrics = {
        "pages": len(pages),
        "chars": total_chars,
        "avg_chars_per_page": round(statistics.fmean(len(p.text) for p in pages)) if pages else 0,
        "low_text_pages": low,
        "ocr_pages": [p.page for p in pages if p.ocr],
        "replacement_char_share": round(repl_share, 5),
        "noise_symbols_per_1k": round(noise, 2),
        "headings": sum(len(p.headings) for p in pages),
        "detected_language": detect_language(all_text) if all_text else None,
    }
    return ParsedDocument(pages=pages, status="needs_review" if problems else "parsed", notes=notes, metrics=metrics)


# --------------------------------------------------------------------------- entry point


def sniff_kind(data: bytes, filename: str) -> str:
    name = filename.lower()
    if data[:5] == b"%PDF-":
        return "pdf"
    if name.endswith((".html", ".htm")):
        return "html"
    if name.endswith(".txt"):
        return "text"
    raise ParseError("Unsupported file type (expected PDF, HTML or plain text)")


def parse_document(data: bytes, filename: str, language: str = "en") -> ParsedDocument:
    kind = sniff_kind(data, filename)
    parsed = _parse_pdf(data, language) if kind == "pdf" else _parse_html(data) if kind == "html" else _parse_text(data)
    detected = parsed.metrics.get("detected_language")
    if detected and detected != language:
        parsed.notes.append(f"Declared language is '{language}' but the text looks like '{detected}'.")
    return parsed
