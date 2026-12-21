# Deployment guide (roadmap phase 9)

Two ways to run the system. Use the first for development and demos on a laptop, the second for a server.

| | Command | What runs | Reachable from |
|---|---|---|---|
| Development | `docker compose up -d --build` then `npm run dev` | database, cache, API in Docker; site from `npm` | this computer only (`127.0.0.1`) |
| Production-style | `docker compose -f docker-compose.prod.yml up -d --build` | database, cache, API, site and an HTTPS entrance, all in Docker | the internet, ports 80 and 443 only |

## First deployment on a server

Needs a Linux server with Docker, 4 GB RAM or more (the embedding model uses about 1 GB), and, for HTTPS, a domain pointing at it.

1. Copy the project folder to the server (include `storage/` and `data/` so the already-read documents, rules and Telugu wording come along; leave out `node_modules`).
2. `cp .env.production.example .env` and fill it in:
   - `POSTGRES_PASSWORD`, `JWT_SECRET`: generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. The API **refuses to start** in production with the development secret.
   - `SITE_ADDRESS`: your domain. A certificate is obtained automatically. Use `localhost` for a local trial.
   - `ADMIN_EMAIL`, `ADMIN_PASSWORD`: the first administrator.
   - `GROQ_API_KEY`: for the AI-written answers. Leave empty to show cited passages only.
3. `docker compose -f docker-compose.prod.yml up -d --build`. The first build takes several minutes (downloads CPU PyTorch).
4. Open `https://your-domain/`. The first question after a restart takes about 15 seconds while the embedding model loads.
5. Confirm administrator access at /admin/sign-in, then remove `ADMIN_EMAIL` and `ADMIN_PASSWORD` from `.env`.

The database starts empty. Load the documents once (from the server, in the `backend` container):

```bash
docker compose -f docker-compose.prod.yml exec backend python -m app.ingest.cli ingest    # parse + register the documents in data/schemes/inbox (see README "Corpus workflow")
# Review each parsed document against the official publication before verifying it at /admin.
# Keep old editions, unreadable scans and unconfirmed sources out of the index.
docker compose -f docker-compose.prod.yml exec backend python -m app.rag.cli index          # embed the verified documents
docker compose -f docker-compose.prod.yml exec backend python -m app.eligibility.cli load   # load the eligibility rules
```

After replacing a document, repeat the index and rule load commands. Affected schemes are hidden until their quotes pass validation against the new edition. Check /api/v1/schemes for the resulting directory.

## What protects it

- Only Caddy is published; the database, cache and API have no ports on the host.
- HTTPS with HSTS, `nosniff`, no framing (Caddyfile in `deploy/`).
- Passwords are stored hashed; sign-in uses short-lived signed tokens; the administrator pages and API need the administrator role.
- Rate limit of 30 requests a minute per client on the API (Redis).
- Secrets live only in `.env` (git-ignored). Nothing about the citizen except the question text, public passages and derived eligibility statements is sent to the answer model; the chat says so under every AI-written answer.
- Every administrator action and sign-in is written to the audit log.

## Backups and updates

```bash
# database (daily, from cron)
docker compose -f docker-compose.prod.yml exec -T db pg_dump -U welfare welfare | gzip > backup-$(date +%F).sql.gz
# restore
gunzip -c backup-2026-01-01.sql.gz | docker compose -f docker-compose.prod.yml exec -T db psql -U welfare welfare
# the storage/ folder (original documents, parsed text) is plain files: back it up with the database

# update after changing code
docker compose -f docker-compose.prod.yml up -d --build
```

Database changes run automatically at start (Alembic migrations).

## Before showing it to real citizens

- Have a Telugu speaker review `data/schemes/rules.te.yaml` (machine-translated eligibility wording).
- Rotate the Groq key if it was ever shared outside `.env`.
- The free Groq tier allows about 1,000 requests and 200,000 large-model tokens a day: enough for a demo, not for public traffic. Move to a paid key or a self-hosted model for real use (the model is behind one small client, `backend/app/llm/client.py`).
- Re-run the evaluations (`data/eval/*.md`) after any change to documents, rules, prompts or models.
