"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useLanguage } from "@/components/layout/LanguageProvider";
import { AuthError, authFetch, signOut, useMe } from "@/lib/auth";
import { authCopy } from "@/lib/auth-copy";
import { useReadablePage } from "@/lib/useReadablePage";

type UpdateReport = {
  monitor: { completed: string; sources: Record<string, { status: string; reason?: string }> } | null;
  index: { completed?: string; failed?: string; schemes?: number; pending_rules?: Record<string, string[]> } | null;
};
type Preview = { pages: { page: number; text: string }[] };

type Doc = {
  document_id: string;
  title: string;
  publisher: string | null;
  source_url: string | null;
  official_source: boolean;
  version: string | null;
  language: string;
  status: string;
  last_verified: string | null;
  scheme_name: string | null;
  sector: string | null;
  pages: number | null;
  notes: string[];
};

const SECTORS = ["Financial Assistance", "Healthcare", "Education", "Employment", "Housing", "Social Security"];
const STATUS_TONE: Record<string, string> = {
  verified: "bg-emerald-500/20 text-emerald-100 border-emerald-400/40",
  parsed: "bg-amber-500/20 text-amber-100 border-amber-400/40",
  needs_review: "bg-orange-500/20 text-orange-100 border-orange-400/40",
  superseded: "bg-white/10 text-white/70 border-white/25",
};

export default function AdminPage() {
  useReadablePage();
  const { lang } = useLanguage();
  const c = authCopy[lang].admin;
  const me = useMe();
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [updates, setUpdates] = useState<UpdateReport | null>(null);
  const [preview, setPreview] = useState<{ id: string; data: Preview } | null>(null);
  const [filter, setFilter] = useState("all");
  const [message, setMessage] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setDocs(await authFetch<Doc[]>("/admin/sources"));
      setUpdates(await authFetch<UpdateReport>("/admin/updates"));
    } catch (e) {
      setMessage(e instanceof AuthError ? e.message : c.failed);
    }
  }, [c.failed]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- fetch once the signed-in admin is known
    if (me?.role === "admin") void load();
  }, [me, load]);

  const counts = useMemo(() => {
    const n: Record<string, number> = { all: docs?.length ?? 0 };
    for (const d of docs ?? []) n[d.status] = (n[d.status] ?? 0) + 1;
    return n;
  }, [docs]);

  const shown = (docs ?? []).filter((d) => filter === "all" || d.status === filter);

  async function act(d: Doc, kind: "verify" | "verify-force" | "reingest") {
    if (kind === "verify-force" && !window.confirm(`${c.verifyAnyway}?\n\n${d.title}\n${d.notes.join("\n")}`)) return;
    setBusyId(d.document_id);
    setMessage(null);
    try {
      if (kind === "reingest") await authFetch(`/admin/ingestion/${d.document_id}`, { method: "POST" });
      else await authFetch(`/admin/documents/${d.document_id}/verify${kind === "verify-force" ? "?force=true" : ""}`, { method: "POST" });
      await load();
    } catch (e) {
      setMessage(e instanceof AuthError ? e.message : c.failed);
    } finally {
      setBusyId(null);
    }
  }

  async function showPreview(id: string) {
    if (preview?.id === id) {
      setPreview(null);
      return;
    }
    setBusyId(id);
    try {
      const data = await authFetch<Preview>("/admin/documents/" + id + "/preview");
      setPreview({ id, data });
    } catch {
      setMessage(c.failed);
    } finally {
      setBusyId(null);
    }
  }

  const te = lang === "te";
  const shell = "mx-auto w-full max-w-5xl px-5 py-10";
  if (me === undefined) return <main className={shell} />;
  if (!me || me.role !== "admin") {
    return (
      <main className={shell}>
        <h1 className="text-2xl font-bold">{c.title}</h1>
        <p className="mt-3 text-white/80">{me ? c.noAccess : c.signInFirst}</p>
        <Link href="/admin/sign-in" className="mt-5 inline-block rounded-md bg-brand px-4 py-2 font-medium hover:bg-brand-hover">
          {authCopy[lang].signInTab}
        </Link>
      </main>
    );
  }

  const filters: [string, string][] = [
    ["all", c.all],
    ["verified", c.verified],
    ["parsed", c.pending],
    ["needs_review", c.held],
    ["superseded", c.superseded],
  ];

  return (
    <main className={shell}>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="max-w-2xl">
          <h1 className="text-2xl font-bold">{c.title}</h1>
          <p className="mt-2 text-white/75">{c.subtitle}</p>
        </div>
        <button type="button" onClick={signOut} className="text-sm underline">{authCopy[lang].signOut}</button>
        <Link href="/" className="text-sm text-white/70 underline underline-offset-4 hover:text-white">
          {authCopy[lang].back}
        </Link>
      </header>

      {updates && (updates.monitor || updates.index) && (
        <section className="mt-6 rounded-xl border border-white/20 bg-white/5 p-4 text-sm">
          <h2 className="font-semibold">{te ? "మూల పత్రాల తనిఖీ" : "Source monitoring"}</h2>
          {updates.monitor && (
            <details className="mt-2">
              <summary className="cursor-pointer">
                {te ? "చివరి తనిఖీ" : "Last check"} · {new Date(updates.monitor.completed).toLocaleString()} ·{" "}
                {Object.keys(updates.monitor.sources).length} {te ? "మూలాలు" : "sources"} ·{" "}
                {Object.values(updates.monitor.sources).filter(row => row.status === "error").length} {te ? "లోపాలు" : "errors"}
              </summary>
              <ul className="mt-2 max-h-64 overflow-auto">
                {Object.entries(updates.monitor.sources).map(([key, row]) => (
                  <li key={key} className="py-1">{key} · {row.status} {row.reason}</li>
                ))}
              </ul>
            </details>
          )}
          {updates.index?.failed && <p role="alert">{te ? "సూచిక నవీకరణ విఫలమైంది" : "Index update failed. See server logs."}</p>}
          {updates.index?.completed && (
            <p className="mt-2">{te ? "సూచిక నవీకరణ" : "Index updated"} · {new Date(updates.index.completed).toLocaleString()} ·{" "}
              {updates.index.schemes} {te ? "పథకాలు" : "schemes"} · {Object.keys(updates.index.pending_rules ?? {}).length} {te ? "పరిశీలనలో" : "awaiting rule validation"}
            </p>
          )}
        </section>
      )}

      <div className="mt-6 flex flex-wrap items-center gap-2">
        {filters.map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setFilter(key)}
            aria-pressed={filter === key}
            className={`rounded-full border px-3 py-1.5 text-sm ${filter === key ? "border-white/70 bg-white/15" : "border-white/25 text-white/75 hover:bg-white/10"}`}
          >
            {label} <span className="text-white/60">{counts[key] ?? 0}</span>
          </button>
        ))}
        <button type="button" onClick={() => void load()} className="ml-auto rounded-md border border-white/30 px-3 py-1.5 text-sm hover:bg-white/10">
          {c.refresh}
        </button>
      </div>

      {message && (
        <p role="alert" className="mt-4 rounded-md border border-red-400/50 bg-red-500/15 px-3 py-2 text-sm text-red-100">
          {message}
        </p>
      )}

      <div className="mt-4 overflow-x-auto rounded-xl border border-white/15">
        <table className="w-full min-w-[44rem] text-left text-sm">
          <thead className="bg-white/5 text-white/70">
            <tr>
              <th className="px-3 py-2.5 font-medium">{c.colDocument}</th>
              <th className="px-3 py-2.5 font-medium">{c.colScheme}</th>
              <th className="px-3 py-2.5 font-medium">{c.colStatus}</th>
              <th className="px-3 py-2.5 font-medium">{c.colChecked}</th>
              <th className="px-3 py-2.5 font-medium">{c.colActions}</th>
            </tr>
          </thead>
          <tbody>
            {docs && shown.length === 0 && (
              <tr>
                <td colSpan={5} className="px-3 py-6 text-center text-white/60">
                  {c.empty}
                </td>
              </tr>
            )}
            {shown.map((d) => (
              <tr key={d.document_id} className="border-t border-white/10 align-top">
                <td className="max-w-[22rem] px-3 py-3">
                  <p className="font-medium">{d.title}</p>
                  {d.version && <p className="mt-1 text-xs text-white/75">{d.version}</p>}
                  {!!d.pages && (
                    <button type="button" className="mt-2 underline" disabled={busyId !== null} onClick={() => void showPreview(d.document_id)}>
                      {te ? "పాఠ్యాన్ని పరిశీలించండి" : "Review extracted text"}
                    </button>
                  )}
                  {preview?.id === d.document_id && (
                    <div className="mt-2 max-h-72 overflow-auto rounded-lg bg-black/20 p-3">
                      {preview.data.pages.map(p => <p key={p.page} className="mb-4 whitespace-pre-wrap break-words">{p.page} · {p.text}</p>)}
                    </div>
                  )}
                  <p className="mt-1 text-xs text-white/60">
                    {d.pages ? `${d.pages} ${c.pages} · ` : ""}
                    <span className={d.official_source ? "text-emerald-200" : "text-amber-200"}>{d.official_source ? c.official : c.notOfficial}</span>
                    {d.source_url && (
                      <>
                        {" · "}
                        <a href={d.source_url} target="_blank" rel="noreferrer" className="underline underline-offset-2">
                          source
                        </a>
                      </>
                    )}
                  </p>
                  {d.notes.length > 0 && d.status !== "verified" && <p className="mt-1 text-xs text-amber-100/90">{d.notes[0]}</p>}
                </td>
                <td className="px-3 py-3 text-white/85">
                  {d.scheme_name ?? "—"}
                  {d.sector && <p className="text-xs text-white/55">{d.sector}</p>}
                </td>
                <td className="px-3 py-3">
                  <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs ${STATUS_TONE[d.status] ?? "border-white/25"}`}>{d.status}</span>
                </td>
                <td className="px-3 py-3 whitespace-nowrap text-white/75">{d.last_verified ?? "—"}</td>
                <td className="px-3 py-3">
                  <div className="flex flex-wrap gap-2">
                    {d.status === "parsed" && (
                      <button disabled={busyId === d.document_id} onClick={() => void act(d, "verify")} className="rounded-md bg-brand px-2.5 py-1 text-xs font-medium hover:bg-brand-hover disabled:opacity-50">
                        {c.verify}
                      </button>
                    )}
                    {d.status === "needs_review" && (
                      <button disabled={busyId === d.document_id} onClick={() => void act(d, "verify-force")} className="rounded-md border border-orange-300/60 px-2.5 py-1 text-xs hover:bg-white/10 disabled:opacity-50">
                        {c.verifyAnyway}
                      </button>
                    )}
                    {(d.status === "parsed" || d.status === "needs_review" || d.status === "uploaded") && (
                      <button disabled={busyId === d.document_id} onClick={() => void act(d, "reingest")} className="rounded-md border border-white/30 px-2.5 py-1 text-xs hover:bg-white/10 disabled:opacity-50">
                        {c.reingest}
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <UploadForm onDone={load} />
    </main>
  );
}

function UploadForm({ onDone }: { onDone: () => Promise<void> }) {
  const { lang } = useLanguage();
  const c = authCopy[lang].admin;
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    for (const [k, v] of Array.from(data.entries())) if (v === "") data.delete(k);
    setBusy(true);
    setResult(null);
    try {
      const out = await authFetch<{ outcome: string; notes: string[] }>("/admin/documents", { method: "POST", body: data });
      setResult({ ok: true, text: [out.outcome === "duplicate" ? c.duplicate : c.uploaded, ...out.notes].join(" ") });
      form.reset();
      await onDone();
    } catch (err) {
      setResult({ ok: false, text: `${c.failed}: ${err instanceof AuthError ? err.message : ""}` });
    } finally {
      setBusy(false);
    }
  }

  const input = "w-full rounded-lg border border-white/30 bg-white/10 px-4 py-3 text-base text-white placeholder:text-white/45 outline-none focus:border-white/70";
  return (
    <section className="mt-10 rounded-xl border border-white/15 bg-white/5 p-5">
      <h2 className="text-lg font-semibold">{c.uploadTitle}</h2>
      <form onSubmit={submit} className="mt-4 grid gap-4 sm:grid-cols-2">
        <label className="flex flex-col gap-1.5 text-base sm:col-span-2">
          {c.file}
          <input name="file" type="file" required accept=".pdf,.txt,.md,.html,application/pdf,text/plain" className={input} />
        </label>
        <label className="flex flex-col gap-1.5 text-base sm:col-span-2">
          {c.docTitle}
          <input name="title" required minLength={3} maxLength={400} className={input} />
        </label>
        <label className="flex flex-col gap-1.5 text-base">
          {c.publisher}
          <input name="publisher" maxLength={200} className={input} />
        </label>
        <label className="flex flex-col gap-1.5 text-base">
          {c.sourceUrl}
          <input name="source_url" type="url" maxLength={1000} placeholder="https://…gov.in/…" className={input} />
        </label>
        <label className="flex flex-col gap-1.5 text-base">
          {c.version}
          <input name="version" maxLength={200} className={input} />
        </label>
        <label className="flex flex-col gap-1.5 text-base">
          {c.schemeName}
          <input name="scheme_name" maxLength={300} className={input} />
        </label>
        <label className="flex flex-col gap-1.5 text-base">
          {c.sector}
          <select name="sector" defaultValue="" className={input}>
            <option value="" className="text-black">
              —
            </option>
            {SECTORS.map((s) => (
              <option key={s} value={s} className="text-black">
                {s}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-base">
          {c.language}
          <select name="language" defaultValue="en" className={input}>
            <option value="en" className="text-black">
              English
            </option>
            <option value="te" className="text-black">
              తెలుగు
            </option>
          </select>
        </label>
        <div className="flex items-center gap-4 sm:col-span-2">
          <button type="submit" disabled={busy} className="rounded-md bg-brand px-4 py-2 font-medium hover:bg-brand-hover disabled:opacity-50">
            {busy ? "…" : c.upload}
          </button>
          {result && (
            <p role="status" className={`text-sm ${result.ok ? "text-emerald-200" : "text-red-200"}`}>
              {result.text}
            </p>
          )}
        </div>
      </form>
    </section>
  );
}
