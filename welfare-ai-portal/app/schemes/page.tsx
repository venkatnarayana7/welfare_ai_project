"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useCopy, useLanguage } from "@/components/layout/LanguageProvider";
import { LanguageSwitcher } from "@/components/layout/LanguageSwitcher";
import { hero } from "@/lib/content";
import { useSchemes } from "@/lib/useSchemes";
import { useReadablePage } from "@/lib/useReadablePage";

export default function SchemesPage() {
  return <Suspense fallback={null}><Directory /></Suspense>;
}

function Directory() {
  useReadablePage();
  const params = useSearchParams();
  const { lang } = useLanguage();
  const t = useCopy();
  const te = lang === "te";
  const schemes = useSchemes(lang);
  const topic = params.get("topic");
  const [sector, setSector] = useState(params.get("sector") ?? "");
  const [query, setQuery] = useState("");
  const matches = schemes?.filter(s => (!sector || s.sector === sector) &&
    (s.name + " " + s.summary).toLowerCase().includes(query.trim().toLowerCase()));
  const title = topic === "documents" ? t.hero.quickSearches[1] : topic === "apply" ? t.hero.quickSearches[2] : t.hero.quickSearches[3];

  function question(name: string) {
    if (topic === "documents") return te ? name + " కోసం ఏ పత్రాలు కావాలి?" : "What documents do I need for " + name + "?";
    if (topic === "apply") return te ? name + " కోసం ఎలా దరఖాస్తు చేయాలి?" : "How do I apply for " + name + "?";
    return te ? name + " ప్రయోజనాలు ఏమిటి?" : "What benefits does " + name + " provide?";
  }

  return (
    <main className="mx-auto min-h-svh max-w-5xl px-5 py-8">
      <header className="flex items-center justify-between">
        <Link href="/" className="underline">← {t.chat.backHome}</Link>
        <LanguageSwitcher />
      </header>
      <h1 className="mt-12 text-3xl font-semibold">{title}</h1>
      <div className="my-6 flex flex-col gap-3 sm:flex-row">
        <input type="search" value={query} onChange={e => setQuery(e.target.value)}
          className="min-w-0 flex-1 rounded-lg bg-white p-3 text-ink" placeholder={t.hero.searchLabel} aria-label={t.hero.searchLabel} />
        <select className="rounded-lg bg-white p-3 text-ink" value={sector} onChange={e => setSector(e.target.value)} aria-label={t.ui.categoryField}>
          {hero.categories.map((name, i) => <option key={name} value={i ? name : ""}>{t.hero.categories[i]}</option>)}
        </select>
      </div>
      <p role="status">
        {schemes === undefined ? (te ? "లోడ్ అవుతోంది…" : "Loading schemes…") :
          schemes === null ? t.chat.errorNetwork :
          !schemes.length ? (te ? "ప్రస్తుతం ధృవీకరించిన పథకాలు లేవు." : "No verified schemes are available yet.") :
          !matches?.length ? (te ? "ఫలితాలు లేవు." : "No matches. Try another sector or search term.") : null}
      </p>
      <ul className="grid gap-4 md:grid-cols-2">
        {matches?.map(s => (
          <li key={s.name} className="flex flex-col gap-3 rounded-xl border border-white/20 bg-white/5 p-5">
            <p className="text-sm text-saffron">{t.hero.categories[hero.categories.findIndex(name => name === s.sector)] ?? s.sector}</p>
            <h2 className="text-xl font-semibold">{s.name}</h2>
            <p className="mb-2 leading-7 text-white/85">{s.summary}</p>
            <Link className="mt-auto underline underline-offset-4" href={{pathname: "/chat", query: { q: question(s.name), lang }}}>
              {question(s.name)} →
            </Link>
          </li>
        ))}
      </ul>
    </main>
  );
}
