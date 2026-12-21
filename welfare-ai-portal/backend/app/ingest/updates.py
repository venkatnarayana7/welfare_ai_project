"""Check the fixed source register and stage revisions without publishing them."""
import argparse
import hashlib
import json
import logging
import ssl
import time
import uuid
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from urllib.parse import urlsplit

import httpx

from app.ingest.manifest import load_manifest

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data" / "schemes"
log = logging.getLogger("welfare.updates")
LIMIT = 25 * 1024 * 1024


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix("." + uuid.uuid4().hex + ".tmp")
    temp.write_bytes(data)
    temp.replace(path)


def check(entry, client, folder, previous, inbox, limit=LIMIT):
    url = entry.meta.source_url or ""
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not (parsed.hostname or "").endswith((".gov.in", ".nic.in"))
            or parsed.username is not None or parsed.password is not None or parsed.port not in (None, 443)):
        return {"status": "excluded", "reason": "Not an approved HTTPS government host"}
    headers = {}
    baseline = hashlib.sha256(inbox.read_bytes()).hexdigest() if inbox.is_file() else None
    prior = previous.get("sha256", "")
    cached = folder / f"{prior}.pdf"
    if (previous.get("url") == url and prior and (prior == baseline or cached.is_file())
            and previous.get("baseline") == baseline):
        if previous.get("etag"):
            headers["If-None-Match"] = previous["etag"]
        if previous.get("modified"):
            headers["If-Modified-Since"] = previous["modified"]
    with client.stream("GET", url, headers=headers, follow_redirects=False) as response:
        if response.status_code == 304 and headers:
            return dict(previous)
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code}")
        if int(response.headers.get("content-length", "0")) > limit:
            raise ValueError("Document too large")
        raw = bytearray()
        for block in response.iter_bytes(65536):
            if len(raw) + len(block) > limit:
                raise ValueError("Document too large")
            raw.extend(block)
        if not raw.startswith(b"%PDF-") or b"%%EOF" not in raw[-4096:]:
            raise ValueError("Invalid or incomplete PDF")
        digest = hashlib.sha256(raw).hexdigest()
        if digest != baseline:
            atomic_write(folder / f"{digest}.pdf", raw)
        return {"url": url, "status": "unchanged" if digest == baseline else "pending",
                "baseline": baseline, "sha256": digest, "size": len(raw),
                "etag": response.headers.get("etag"), "modified": response.headers.get("last-modified")}


def stage(db, entry, folder, row):
    from app.ingest.service import ingest_bytes

    data = (folder / (row["sha256"] + ".pdf")).read_bytes()
    if hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError("Staged checksum mismatch")
    version = f"Retrieved {now()} / SHA256 {row['sha256'][:12]}"
    result = ingest_bytes(db, data, entry.file, replace(entry.meta, version=version))
    row["document_id"] = str(result.document.document_id)
    row["status"] = result.document.status


def scan(folder, session_factory=None, *, data=DATA, transport=None, stop=None, retry_errors=False):
    folder = Path(folder)
    report = folder / "report.json"
    old = json.loads(report.read_text(encoding="utf-8"))["sources"] if report.exists() else {}
    rows = {}
    with httpx.Client(timeout=30, verify=ssl.create_default_context(), transport=transport, headers={"User-Agent": "WelfareAI-SourceMonitor/1.0"}) as client:
        for entry in load_manifest(data / "manifest.yaml"):
            if entry.meta.retired:
                continue
            if retry_errors and old.get(entry.key, {}).get("status") not in (None, "error"):
                rows[entry.key] = old[entry.key]
                continue
            if stop and stop.is_set():
                return None
            try:
                row = check(entry, client, folder, old.get(entry.key, {}), data / "inbox" / entry.file)
                if session_factory and row.get("sha256") and row.get("sha256") != row.get("baseline"):
                    with session_factory() as db:
                        stage(db, entry, folder, row)
            except (httpx.HTTPError, OSError, ValueError) as exc:
                row = {"status": "error", "reason": str(exc)[:180]}
            except Exception:
                log.exception("Registration failed for %s", entry.key)
                row = {"status": "error", "reason": "Registration failed"}
            rows[entry.key] = {**row, "checked": now()}
    result = {"completed": now(), "sources": rows}
    atomic_write(report, json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8"))
    return result


def monitor(folder, session_factory=None, stop=None, interval=86400):
    stop = stop or Event()
    report = Path(folder) / "report.json"
    while not stop.is_set():
        try:
            delay = max(0, min(interval, report.stat().st_mtime + interval - time.time())) if report.exists() else 0
            if stop.wait(delay):
                break
            result = scan(folder, session_factory, stop=stop)
            if result:
                log.info("Source check completed: %s", result["completed"])
        except Exception:
            log.exception("Source check failed")
            stop.wait(900)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--retry-errors", action="store_true")
    args = parser.parse_args()
    folder = ROOT / "storage" / "local-updates"
    if args.watch:
        monitor(folder)
    else:
        report = scan(folder, retry_errors=args.retry_errors)
        for key, row in report["sources"].items():
            print(key, row["status"], row.get("reason", ""), flush=True)

