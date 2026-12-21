"""Ephemeral, loopback-only PostgreSQL with pgvector for development and tests."""
import subprocess
from contextlib import contextmanager
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "pg-local" / "server.mjs"


@contextmanager
def embedded_database():
    with subprocess.Popen(["node", str(SCRIPT)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as server:
        try:
            address = server.stdout.readline().strip()
            if not address.startswith("127.0.0.1:") or not address.split(":")[1].isdigit():
                raise RuntimeError("Embedded PostgreSQL failed to start. Run npm ci --prefix backend/pg-local.")
            yield f"postgresql+psycopg://postgres@{address}/postgres?sslmode=disable"
        finally:
            server.stdin.close()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.terminate()

