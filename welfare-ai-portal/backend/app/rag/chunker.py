"""Section-aware chunking (DRD s6.1: "preserve page/section boundaries for citations; chunk by semantic
section"). Pure functions - no database, no model - so they are fast to test.

Rules
  * a chunk never crosses a page, so its citation page is exact
  * the section is the last heading seen (headings carry over from earlier pages)
  * chunks target ~TARGET_WORDS words (an e5-small input of 512 tokens is ~300 English words; Telugu needs more tokens per word)
  * repeated page headers/footers are dropped; bare page numbers are dropped
  * tiny leftovers are merged into the previous chunk of the same page
"""

import re
from collections import Counter
from dataclasses import dataclass

TARGET_WORDS = 170
MAX_WORDS = 240
MIN_WORDS = 18
OVERLAP_WORDS = 25


@dataclass
class ChunkSpec:
    page: int
    section: str | None
    text: str

    @property
    def words(self) -> int:
        return len(self.text.split())


_PAGE_NUMBER = re.compile(r"^\s*(page\s*)?\d{1,3}(\s*(of|/)\s*\d{1,3})?\s*$", re.I)


def _norm(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip().lower()


def _boilerplate_lines(pages: list[dict]) -> set[str]:
    """Short lines that repeat on most pages (running headers/footers) - useless for retrieval."""
    if len(pages) < 5:
        return set()
    counts: Counter[str] = Counter()
    for pg in pages:
        for ln in {_norm(x) for x in pg["text"].splitlines() if x.strip()}:
            if len(ln) < 90:
                counts[ln] += 1
    return {ln for ln, n in counts.items() if n >= max(4, 0.6 * len(pages))}


def _paragraphs(lines: list[str], headings: set[str]) -> list[tuple[str, bool]]:
    """Group lines into (text, is_heading) blocks. Blank lines and headings end a paragraph; heading lines that
    follow each other with no blank line are one wrapped heading ("Who is eligible to get" + "benefits?")."""
    blocks: list[tuple[str, bool]] = []
    buf: list[str] = []
    adjacent_heading = False  # the previous non-blank line was a heading

    def flush() -> None:
        if buf:
            blocks.append((" ".join(buf), False))
            buf.clear()

    for ln in lines:
        s = ln.strip()
        if not s:
            flush()
            adjacent_heading = False
        elif _norm(s) in headings:
            if adjacent_heading and blocks and blocks[-1][1]:
                blocks[-1] = (blocks[-1][0] + " " + s, True)
            else:
                flush()
                blocks.append((s, True))
            adjacent_heading = True
        else:
            buf.append(s)
            adjacent_heading = False
    flush()
    return blocks


def _split_long(text: str) -> list[str]:
    """Split an over-long paragraph at sentence ends so no piece exceeds MAX_WORDS."""
    if len(text.split()) <= MAX_WORDS:
        return [text]
    sentences = re.split(r"(?<=[.!?;])\s+", text)
    out: list[str] = []
    cur: list[str] = []
    for s in sentences:
        if cur and len(" ".join(cur + [s]).split()) > MAX_WORDS:
            out.append(" ".join(cur))
            cur = []
        cur.append(s)
    if cur:
        out.append(" ".join(cur))
    # a single sentence can still be too long: hard-split by words
    final: list[str] = []
    for piece in out:
        words = piece.split()
        for i in range(0, len(words), MAX_WORDS):
            final.append(" ".join(words[i:i + MAX_WORDS]))
    return final


def chunk_document(pages: list[dict], title: str | None = None) -> list[ChunkSpec]:
    """`pages` is the parsed JSON's page list: [{page, text, headings, ...}]."""
    boiler = _boilerplate_lines(pages)
    section: str | None = None  # last heading seen; carries over from earlier pages
    chunks: list[ChunkSpec] = []

    for pg in pages:
        headings = {_norm(h) for h in pg.get("headings", [])}
        lines = [ln for ln in pg["text"].splitlines() if _norm(ln) not in boiler and not _PAGE_NUMBER.match(ln)]
        page_chunks: list[ChunkSpec] = []
        cur: list[str] = []  # paragraphs of the chunk being built
        cur_section = section  # section in effect where this chunk starts
        fresh = True  # True while `cur` holds only overlap carried from the previous chunk

        def close(keep_overlap: bool) -> None:
            nonlocal cur, fresh
            text = " ".join(cur).strip()
            if text and not fresh:
                page_chunks.append(ChunkSpec(page=pg["page"], section=cur_section, text=text))
            words = text.split()
            cur = [" ".join(words[-OVERLAP_WORDS:])] if keep_overlap and not fresh and len(words) > OVERLAP_WORDS * 2 else []
            fresh = True

        for text, is_heading in _paragraphs(lines, headings):
            if is_heading:
                close(keep_overlap=False)  # a new section starts: no overlap across the boundary
                section = text.strip()[:300]
                cur_section = section
                continue
            for piece in _split_long(text):
                if not fresh and len(" ".join(cur + [piece]).split()) > TARGET_WORDS:
                    close(keep_overlap=True)
                    cur_section = section
                if not cur:
                    cur_section = section
                cur.append(piece)
                fresh = False
        close(keep_overlap=False)

        # merge a tiny final piece into the previous chunk of this page
        merged: list[ChunkSpec] = []
        for c in page_chunks:
            if merged and c.words < MIN_WORDS:
                merged[-1].text += " " + c.text
            else:
                merged.append(c)
        chunks.extend(c for c in merged if c.words >= 5)  # drop crumbs (stray numbers, lone words)

    return chunks


def embedding_text(title: str, section: str | None, text: str) -> str:
    """What is actually embedded: the document title and section give each chunk its context
    ("PM-KISAN FAQ | Possible FAQs" + the passage), which helps short, generic passages retrieve correctly."""
    head = title if not section else f"{title} | {section}"
    return f"{head}\n{text}"
