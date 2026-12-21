"""Corpus manifest (data/schemes/manifest.yaml): the list of official source documents the knowledge
base is built from - where each comes from, who published it, which version, which language.

Only documents from official government sources belong here (DRD s8 "Source authority")."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from app.ingest.service import DocMeta, SchemeMeta

SECTORS = ("Financial Assistance", "Healthcare", "Education", "Employment", "Housing", "Social Security")  # Paper s1.1


@dataclass
class ManifestEntry:
    key: str
    file: str  # file name inside the inbox folder
    meta: DocMeta
    expected_bytes: int | None = None  # size seen on the official site; a download that differs is rejected


def check_lengths(key: str, meta: DocMeta) -> None:
    """Fail at load time (not halfway through an ingest) when a value is longer than its database column."""
    from app.models import Document, Scheme

    pairs = [(Document, "title", meta.title), (Document, "publisher", meta.publisher),
             (Document, "source_url", meta.source_url), (Document, "version", meta.version)]
    if meta.scheme:
        s = meta.scheme
        pairs += [(Scheme, "name", s.name), (Scheme, "ministry", s.ministry), (Scheme, "state", s.state),
                  (Scheme, "level", s.level), (Scheme, "sector", s.sector)]
    for model, column, value in pairs:
        limit = model.__table__.c[column].type.length
        if value and limit and len(value) > limit:
            raise ValueError(f"{key}: {model.__name__}.{column} is {len(value)} characters; the column allows {limit}")


def load_manifest(path: Path) -> list[ManifestEntry]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries: list[ManifestEntry] = []
    seen: set[str] = set()
    for item in raw.get("documents", []):
        key = item["key"]
        if key in seen:
            raise ValueError(f"Duplicate manifest key: {key}")
        seen.add(key)
        sch = item.get("scheme")
        if sch and sch.get("sector") and sch["sector"] not in SECTORS:
            raise ValueError(f"{key}: sector '{sch['sector']}' must be one of {SECTORS}")
        scheme = SchemeMeta(name=sch["name"], ministry=sch.get("ministry"), state=sch.get("state"),
                            level=sch.get("level"), sector=sch.get("sector")) if sch else None
        meta = DocMeta(title=item["title"], publisher=item.get("publisher"), source_url=item.get("source_url"),
                       version=item.get("version"), language=item.get("language", "en"), scheme=scheme,
                       retired=item.get("status") == "superseded")
        check_lengths(key, meta)
        entries.append(ManifestEntry(key=key, file=item["file"], meta=meta, expected_bytes=item.get("expected_bytes")))
    return entries
