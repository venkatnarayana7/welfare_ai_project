"use client";

import { AnswerMode } from "@/components/chat/AnswerMode";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowUp, Check, ChevronDown, Copy, ShieldCheck, SlidersHorizontal, SquarePen } from "lucide-react";
import { Fragment, useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { useCopy, useLanguage } from "@/components/layout/LanguageProvider";
import { ApiError, sendChat, type ChatResponse, type Profile, type ProfileField } from "@/lib/api";
import { hero, languages } from "@/lib/content";
import { areaTypes, incomeBands, occupations, socialCategories, states, type Option } from "@/lib/profile-options";

type Turn =
  | { id: number; role: "user"; text: string }
  | { id: number; role: "assistant"; reply: ChatResponse; live?: boolean }
  | { id: number; role: "error"; kind: "network" | "rate_limit" | "server" };

type Fields = Record<ProfileField | "area_type", string>;
const EMPTY_FIELDS: Fields = { age: "", occupation: "", income_band: "", location: "", area_type: "", social_category: "" };

/**
 * Full-screen citizen chat (Stack §12 POST /api/v1/chat), laid out like a modern assistant: a centred reading column that
 * scrolls the whole window, user messages as bubbles, the assistant's answer as plain text with clickable [n] citations,
 * and a composer pinned to the bottom. The home-page search arrives as ?q=&category=; the question is sent once on arrival.
 */
export function ChatScreen() {
  const t = useCopy();
  const c = t.chat;
  const { lang, setLang } = useLanguage();
  const params = useSearchParams();

  const initialQ = params.get("q")?.trim() ?? "";
  const rawCategory = params.get("category");
  const category = rawCategory && rawCategory !== hero.categories[0] ? rawCategory : undefined;

  const [turns, setTurns] = useState<Turn[]>(() => (initialQ ? [{ id: 0, role: "user", text: initialQ }] : []));
  const [busy, setBusy] = useState(Boolean(initialQ));
  const [draft, setDraft] = useState("");
  const [detailsOpen, setDetailsOpen] = useState(params.get("details") === "1");
  const [fields, setFields] = useState<Fields>(EMPTY_FIELDS);
  const conversationId = useRef<string | undefined>(undefined);
  const nextId = useRef(1);
  const started = useRef(false);
  const bottom = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  // The home page scales every size with the window width; a full-screen chat needs ordinary 16px text.
  useEffect(() => {
    document.documentElement.classList.add("chat-page");
    return () => document.documentElement.classList.remove("chat-page");
  }, []);

  function buildProfile(): Profile | undefined {
    const p: Profile = {};
    const age = Number.parseInt(fields.age, 10);
    if (Number.isFinite(age)) p.age = age;
    for (const k of ["occupation", "income_band", "location", "area_type", "social_category"] as const) {
      if (fields[k]) p[k] = fields[k];
    }
    return Object.keys(p).length ? p : undefined;
  }

  /** Ask the backend and append the reply (or an error). Only sets state after the await. */
  async function exchange(message: string) {
    try {
      const profile = buildProfile();
      const reply = await sendChat({
        message,
        language: lang,
        category,
        profile,
        conversation_id: conversationId.current,
      });
      conversationId.current = reply.conversation_id;
      setTurns((prev) => [...prev, { id: nextId.current++, role: "assistant", reply, live: true }]);
    } catch (e) {
      const kind = e instanceof ApiError ? e.kind : "server";
      setTurns((prev) => [...prev, { id: nextId.current++, role: "error", kind }]);
    } finally {
      setBusy(false);
    }
  }

  // Send the question that came from the home page, exactly once (guards React strict-mode double run).
  useEffect(() => {
    if (initialQ && !started.current) {
      started.current = true;
      void exchange(initialQ);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- intentionally runs once on arrival
  }, []);

  useEffect(() => {
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    bottom.current?.scrollIntoView({ block: "end", behavior: calm ? "auto" : "smooth" });
  }, [turns, busy]);

  // The input grows with what is typed (up to about six lines), like a chat composer.
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const fit = () => {
      el.style.height = "auto";
      // empty: let `rows={1}` decide (a measurement taken before the box has its final width would wrap the placeholder)
      el.style.height = draft ? `${Math.min(el.scrollHeight, 224)}px` : "";
    };
    fit();
    const frame = requestAnimationFrame(fit);
    window.addEventListener("resize", fit);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", fit);
    };
  }, [draft]);

  function send(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    setDraft("");
    setBusy(true);
    setTurns((prev) => [...prev, { id: nextId.current++, role: "user", text: message }]);
    void exchange(message);
    box.current?.focus();
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    send(draft);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends, Shift+Enter adds a line. Never send while an input method (e.g. Telugu) is composing a character.
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      send(draft);
    }
  }

  function newChat() {
    conversationId.current = undefined;
    setTurns([]);
    setFields(EMPTY_FIELDS);
    setDraft("");
    setDetailsOpen(false);
    setBusy(false);
    box.current?.focus();
  }

  const other = languages.find((l) => l.code !== lang)!;
  const errorText = { network: c.errorNetwork, rate_limit: c.errorRate, server: c.errorServer };
  const filled = Object.values(fields).filter(Boolean).length;

  return (
    <div className="bg-hero flex h-svh flex-col overflow-hidden">
      <header className="flex h-12 shrink-0 items-center gap-2 border-b border-white/10 px-3">
        <Link href="/" className="flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm text-white/80 hover:bg-white/10">
          <span aria-hidden>←</span> {c.backHome}
        </Link>
        <h1 className="min-w-0 flex-1 truncate text-center text-sm font-semibold text-white/90">{c.title}</h1>
        <button
          type="button"
          onClick={newChat}
          disabled={busy || (!turns.length && !filled && !draft)}
          className="flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm text-white/80 hover:bg-white/10 disabled:opacity-40"
        >
          <SquarePen size={16} aria-hidden /> <span className="hidden sm:inline">{c.newChat}</span>
          <span className="sr-only sm:hidden">{c.newChat}</span>
        </button>
        <button
          type="button"
          onClick={() => setLang(other.code)}
          lang={other.code}
          aria-label={`${c.switchTo} ${other.name}`}
          className="text-saffron rounded-lg px-2 py-1.5 text-sm font-semibold hover:bg-white/10"
        >
          {other.native}
        </button>
      </header>

      <main id="main-content" className="min-h-0 flex-1 overflow-y-auto">
        <div role="log" aria-live="polite" className="mx-auto flex min-h-full w-full max-w-4xl flex-col gap-7 px-4 py-6">
          {turns.length === 0 && <EmptyState onPick={send} />}

          {turns.map((turn) => {
            if (turn.role === "user") return <UserMessage key={turn.id} text={turn.text} />;
            if (turn.role === "error") {
              return (
                <p key={turn.id} role="alert" className="rounded-xl border border-red-400/50 bg-red-950/40 px-4 py-3 text-red-100">
                  {errorText[turn.kind]}
                </p>
              );
            }
            return <AssistantMessage key={turn.id} id={turn.id} reply={turn.reply} live={turn.live} />;
          })}

          {busy && <Thinking />}
          <div ref={bottom} />
        </div>
      </main>

      <footer className="shrink-0 px-3 pt-2 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        <div className="mx-auto w-full max-w-4xl">
          {detailsOpen && (
            <section aria-label={c.detailsTitle} className="mb-2 rounded-2xl border border-white/15 bg-black/25 p-3">
              <p className="text-sm text-white/70">{c.detailsHint}</p>
              <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                <label className="flex flex-col gap-1.5 text-base">
                  {c.fields.age}
                  <input
                    type="number"
                    min={0}
                    max={120}
                    value={fields.age}
                    onChange={(e) => setFields((f) => ({ ...f, age: e.target.value }))}
                    className="bg-field text-ink rounded-md px-3 py-3 text-base"
                  />
                </label>
                <ProfileSelect label={c.fields.occupation} value={fields.occupation} options={occupations} onChange={(v) => setFields((f) => ({ ...f, occupation: v }))} />
                <ProfileSelect label={c.fields.income_band} value={fields.income_band} options={incomeBands} onChange={(v) => setFields((f) => ({ ...f, income_band: v }))} />
                <ProfileSelect label={c.fields.social_category} value={fields.social_category} options={socialCategories} onChange={(v) => setFields((f) => ({ ...f, social_category: v }))} />
                <ProfileSelect
                  label={c.stateLabel}
                  value={fields.location}
                  options={states.map((name) => ({ code: name, label: { en: name, te: name } }))}
                  onChange={(v) => setFields((f) => ({ ...f, location: v }))}
                />
                <ProfileSelect label={c.areaLabel} value={fields.area_type} options={areaTypes} onChange={(v) => setFields((f) => ({ ...f, area_type: v }))} />
              </div>
            </section>
          )}

          <form onSubmit={onSubmit} className="rounded-2xl border border-white/20 bg-black/30 p-3 shadow-lg focus-within:border-white/50">
            <textarea
              ref={box}
              rows={1}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={onKeyDown}
              maxLength={2000}
              placeholder={c.placeholder}
              aria-label={c.placeholder}
              className="block max-h-56 min-h-[3.5rem] w-full resize-none bg-transparent px-3 py-3 text-[1.125rem] leading-7 text-white outline-none placeholder:text-white/50"
            />
            <div className="flex items-center justify-between gap-2 px-1 pt-1">
              <button
                type="button"
                onClick={() => setDetailsOpen((o) => !o)}
                aria-expanded={detailsOpen}
                className="flex items-center gap-1.5 rounded-lg px-2 py-1.5 text-sm text-white/80 hover:bg-white/10"
              >
                <SlidersHorizontal size={16} aria-hidden />
                <span>{c.detailsTitle}</span>
                {filled > 0 && <span className="bg-brand rounded-full px-1.5 text-xs font-semibold">{filled}</span>}
                <ChevronDown size={14} aria-hidden className={detailsOpen ? "rotate-180 transition-transform" : "transition-transform"} />
              </button>
              <button
                type="submit"
                disabled={busy || !draft.trim()}
                aria-label={c.send}
                className="bg-brand hover:bg-brand-hover grid size-9 place-items-center rounded-full disabled:bg-white/15 disabled:text-white/40"
              >
                <ArrowUp size={18} aria-hidden />
              </button>
            </div>
          </form>
          <AnswerMode />
          <p className="mt-1.5 text-center text-xs text-white/50">{c.hint}</p>
        </div>
      </footer>
    </div>
  );
}

/* ------------------------------------------------------------------ pieces */

function EmptyState({ onPick }: { onPick: (q: string) => void }) {
  const c = useCopy().chat;
  return (
    <div className="my-auto flex flex-col items-center gap-4 py-10 text-center">
      <span className="grid size-12 place-items-center rounded-full bg-white/10">
        <ShieldCheck size={24} aria-hidden />
      </span>
      <h2 className="text-2xl font-semibold sm:text-3xl">{c.emptyTitle}</h2>
      <p className="max-w-xl text-white/75">{c.emptyBody}</p>
      <div className="mt-2 grid w-full grid-cols-1 gap-2 sm:grid-cols-2">
        {c.suggestions.map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => onPick(s)}
            className="rounded-xl border border-white/15 px-4 py-3 text-left text-sm text-white/90 hover:bg-white/10"
          >
            {s}
          </button>
        ))}
      </div>
    </div>
  );
}

function UserMessage({ text }: { text: string }) {
  return (
    <div className="flex justify-end">
      <p className="max-w-[85%] rounded-2xl bg-white/12 px-4 py-2.5 text-base whitespace-pre-wrap">{text}</p>
    </div>
  );
}

function Thinking() {
  const c = useCopy().chat;
  return (
    <div className="flex items-center gap-3 text-white/70" role="status">
      <span className="flex gap-1" aria-hidden>
        {[0, 1, 2].map((i) => (
          <span key={i} className="size-1.5 animate-bounce rounded-full bg-white/70" style={{ animationDelay: `${i * 0.15}s` }} />
        ))}
      </span>
      {c.thinking}
    </div>
  );
}

/** The answer text: paragraphs, "- " bullets, **bold**, and [n] markers as clickable citation chips. */
/** Reveals a freshly written answer word by word (about 1.5 s for a full answer) so it feels live; old messages and reduced-motion users get the full text at once. */
function useTypewriter(text: string, enabled: boolean): string {
  const [shown, setShown] = useState(() => (enabled && !window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : text.length));
  useEffect(() => {
    if (shown >= text.length) return;
    const step = Math.max(6, Math.ceil(text.length / 90));
    const t = setTimeout(() => {
      const next = Math.min(text.length, shown + step);
      const space = text.indexOf(" ", next); // stop at a word end so a citation like [1] or a Telugu word is never cut in half
      setShown(space === -1 ? text.length : Math.min(text.length, space));
    }, 16);
    return () => clearTimeout(t);
  }, [shown, text]);
  return text.slice(0, shown);
}

function AnswerText({ text, count, onCite }: { text: string; count: number; onCite: (n: number) => void }) {
  const inline = (line: string): ReactNode[] =>
    line.split(/(\*\*[^*]+\*\*|\[\d+\])/g).map((part, i) => {
      const cite = /^\[(\d+)\]$/.exec(part);
      if (cite) {
        const n = Number(cite[1]);
        if (n >= 1 && n <= count) {
          return (
            <button
              key={i}
              type="button"
              onClick={() => onCite(n)}
              aria-label={`Source ${n}`}
              className="bg-white/15 hover:bg-white/30 mx-0.5 inline-grid size-[1.2em] -translate-y-[0.2em] place-items-center rounded-full align-baseline text-[0.7em] font-semibold"
            >
              {n}
            </button>
          );
        }
        return <Fragment key={i}>{part}</Fragment>;
      }
      return part.startsWith("**") ? <strong key={i}>{part.slice(2, -2)}</strong> : <Fragment key={i}>{part}</Fragment>;
    });

  const blocks: ReactNode[] = [];
  let bullets: string[] = [];
  const flush = () => {
    if (bullets.length) {
      blocks.push(
        <ul key={`ul${blocks.length}`} className="list-disc space-y-1 pl-5">
          {bullets.map((b, i) => (
            <li key={i}>{inline(b)}</li>
          ))}
        </ul>,
      );
      bullets = [];
    }
  };
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (/^[-•*]\s+/.test(line)) bullets.push(line.replace(/^[-•*]\s+/, ""));
    else {
      flush();
      if (line) blocks.push(<p key={`p${blocks.length}`}>{inline(line)}</p>);
    }
  }
  flush();
  return <div className="flex flex-col gap-3 text-base leading-7">{blocks}</div>;
}

const STATE_STYLE: Record<ChatResponse["recommendations"][number]["eligibility_state"], string> = {
  eligible: "bg-emerald-500/25 text-emerald-100",
  possibly_eligible: "bg-sky-500/25 text-sky-100",
  insufficient_information: "bg-amber-500/25 text-amber-100",
  not_eligible: "bg-red-500/25 text-red-100",
};

function AssistantMessage({ id, reply, live }: { id: number; reply: ChatResponse; live?: boolean }) {
  const c = useCopy().chat;
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [focus, setFocus] = useState<number | null>(null);
  const [copied, setCopied] = useState(false);
  const fieldName = (f: string) => (f in c.fields ? c.fields[f as ProfileField] : f);
  const written = reply.pipeline === "rag";

  function openSource(n: number) {
    setSourcesOpen(true);
    setFocus(n);
    requestAnimationFrame(() => document.getElementById(`src-${id}-${n}`)?.scrollIntoView({ block: "nearest", behavior: "smooth" }));
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(reply.answer);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable - ignore */
    }
  }

  return (
    <div className="flex gap-3">
      <span className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-full bg-white/10" aria-hidden>
        <ShieldCheck size={16} />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-4">
        <p className={`flex items-center gap-1.5 text-xs font-semibold ${reply.grounded ? "text-emerald-200" : "text-amber-200"}`}>
          <ShieldCheck size={14} aria-hidden />
          {written ? c.answerFrom : reply.grounded ? c.verified : c.notVerified}
        </p>

        <AnswerText text={useTypewriter(reply.answer, Boolean(live))} count={written ? reply.citations.length : 0} onCite={openSource} />

        {reply.recommendations.length > 0 && (
          <section aria-label={c.recommendations} className="flex flex-col gap-3">
            <h3 className="font-semibold">{c.recommendations}</h3>
            {reply.recommendations.map((r, i) => (
              <article key={r.scheme_id ?? i} className="rounded-xl border border-white/10 bg-black/20 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <h4 className="font-semibold">{r.scheme_name}</h4>
                  <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${STATE_STYLE[r.eligibility_state]}`}>{c.states[r.eligibility_state]}</span>
                </div>
                {r.summary && (
                  <p className="mt-2 text-sm">
                    <span className="font-semibold">{c.gives}: </span>
                    {r.summary}
                  </p>
                )}
                {r.reasons.length > 0 && (
                  <div className="mt-2 text-sm">
                    <p className="font-semibold">{c.reasons}</p>
                    <ul className="mt-1 flex flex-col gap-1">
                      {r.reasons.map((line, j) => {
                        const bad = line.startsWith("Not met:") || line.startsWith("Excluded:");
                        return (
                          <li key={j} className={bad ? "text-red-200" : "text-emerald-200"}>
                            <span aria-hidden>{bad ? "✗ " : "✓ "}</span>
                            <span className="sr-only">{bad ? `${c.notMet}: ` : ""}</span>
                            {line.replace(/^(Not met|Excluded): /, "")}
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                )}
                {r.missing_fields.length > 0 && (
                  <p className="mt-2 text-sm text-amber-200">
                    {c.clarifyBefore} <strong>{r.missing_fields.map(fieldName).join(", ")}</strong>
                  </p>
                )}
                {r.to_verify.length > 0 && (
                  <div className="mt-2 text-sm">
                    <p className="font-semibold text-amber-200">{c.toCheck}</p>
                    <ul className="mt-1 list-disc pl-5 text-white/85">
                      {r.to_verify.map((line, j) => (
                        <li key={j}>{line}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {r.next_step && (
                  <p className="mt-2 text-sm">
                    <span className="font-semibold">{c.nextStep}: </span>
                    {r.next_step}
                  </p>
                )}
                <PassageList citations={r.citations} />
              </article>
            ))}
          </section>
        )}

        {reply.clarification_fields.length > 0 && (
          <p className="text-sm text-white/80">
            {c.clarifyBefore} <strong>{reply.clarification_fields.map(fieldName).join(", ")}</strong>. {c.clarifyAfter}
          </p>
        )}

        {reply.citations.length > 0 && (
          <details open={sourcesOpen} onToggle={(e) => setSourcesOpen(e.currentTarget.open)} className="rounded-xl border border-white/10 bg-black/15">
            <summary className="cursor-pointer px-4 py-2.5 text-sm font-semibold">
              {c.sources} ({reply.citations.length})
            </summary>
            <div className="px-4 pb-3">
              <PassageList citations={reply.citations} idPrefix={`src-${id}`} focus={focus} bare />
            </div>
          </details>
        )}

        <div className="flex items-center gap-2 text-white/60">
          <button type="button" onClick={copy} className="flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs hover:bg-white/10 hover:text-white">
            {copied ? <Check size={14} aria-hidden /> : <Copy size={14} aria-hidden />}
            {copied ? c.copied : c.copy}
          </button>
          <p className="text-xs">{reply.disclaimer}</p>
        </div>
      </div>
    </div>
  );
}

/** Numbered source passages. With `idPrefix` each item gets an anchor so a [n] chip can open and highlight it. */
function PassageList({
  citations,
  idPrefix,
  focus,
  bare,
}: {
  citations: ChatResponse["citations"];
  idPrefix?: string;
  focus?: number | null;
  bare?: boolean;
}) {
  const c = useCopy().chat;
  const { lang } = useLanguage();
  if (citations.length === 0) return null;
  return (
    <div className="mt-2 text-sm">
      {!bare && <p className="font-semibold">{c.sources}</p>}
      <ol className="mt-1 flex flex-col gap-2">
        {citations.map((s, i) => (
          <li
            key={i}
            id={idPrefix ? `${idPrefix}-${i + 1}` : undefined}
            className={`rounded-lg bg-black/25 p-3 ${focus === i + 1 ? "ring-2 ring-white/60" : ""}`}
          >
            <p className="font-semibold">
              {i + 1}. {s.document_title}
            </p>
            <p className="text-xs text-white/70">
              {[s.version, s.section, s.page != null ? `${c.page} ${s.page}` : null].filter(Boolean).join(" · ")}
            </p>
            {s.excerpt && (
              <details className="mt-1">
                <summary className="cursor-pointer text-white/90">{c.showPassage}</summary>
                <blockquote className="mt-1 border-l-2 border-white/30 pl-3 text-white/85">{s.excerpt}</blockquote>
              </details>
            )}
            <p className="mt-1 flex flex-wrap gap-x-4 text-xs">
              {s.local_pdf && (
                <a href={s.local_pdf} target="_blank" rel="noopener noreferrer" className="underline">
                  {lang === "te" ? "స్థానిక PDF తెరవండి" : "Open local PDF"}
                </a>
              )}
              {s.source_url && (
                <a href={s.source_url} target="_blank" rel="noopener noreferrer" className="underline">
                  {c.openSource}
                </a>
              )}
              {s.last_verified && (
                <span className="text-white/60">
                  {c.verifiedOn} {s.last_verified}
                </span>
              )}
            </p>
          </li>
        ))}
      </ol>
    </div>
  );
}

function ProfileSelect({ label, value, options, onChange }: { label: string; value: string; options: Option[]; onChange: (v: string) => void }) {
  const { lang } = useLanguage();
  const c = useCopy().chat;
  return (
    <label className="flex flex-col gap-1.5 text-base">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)} className="bg-field text-ink rounded-md px-3 py-3 text-base">
        <option value="">{c.choose}</option>
        {options.map((o) => (
          <option key={o.code} value={o.code}>
            {o.label[lang]}
          </option>
        ))}
      </select>
    </label>
  );
}
