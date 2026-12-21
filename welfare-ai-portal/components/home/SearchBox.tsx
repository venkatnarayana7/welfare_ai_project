"use client";

import { AnswerMode } from "@/components/chat/AnswerMode";

import { useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { ChevronDown } from "lucide-react";
import { hero } from "@/lib/content";
import { useCopy, useLanguage } from "@/components/layout/LanguageProvider";

const ALL = hero.categories[0];

/**
 * Search field + category select + red CTA, and the quick-search pills.
 * 765 px wide on the 1920 canvas: 584 field · 16 gap · 165 button.
 * Submitting hands the question to the chat route (Stack §12: POST /api/v1/chat).
 */
export function SearchBox() {
  const router = useRouter();
  const { lang } = useLanguage();
  const t = useCopy();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<string>(ALL);
  const inputRef = useRef<HTMLInputElement>(null);

  const go = (q: string, cat: string = category) => {
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (cat !== ALL) params.set("category", cat);
    params.set("lang", lang);
    router.push(`/chat?${params.toString()}`);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!query.trim() && category === ALL) {
      inputRef.current?.focus();
      return;
    }
    if (!query.trim()) router.push("/schemes?sector=" + encodeURIComponent(category));
    else go(query);
  };

  return (
    <>
      <form
        role="search"
        onSubmit={onSubmit}
        className="mt-[2.3125rem] flex w-full max-w-[min(62rem,92vw)] flex-col gap-3 sm:flex-row sm:gap-[1rem]"
      >
        <div className="on-light flex min-w-0 flex-1 flex-wrap items-center rounded-[0.5rem] bg-field px-5 py-2 focus-within:ring-2 focus-within:ring-white sm:h-[max(3.75rem,4.5rem)] sm:flex-nowrap sm:py-0 sm:pl-[1.75rem] sm:pr-[1.875rem]">
          <label htmlFor="scheme-search" className="sr-only">
            {t.ui.searchField}
          </label>
          <input
            ref={inputRef}
            id="scheme-search"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t.hero.placeholder}
            autoComplete="off"
            className="h-12 w-full min-w-0 bg-transparent text-[max(1.0625rem,1.3rem)] text-ink outline-none placeholder:text-placeholder sm:h-auto sm:w-auto sm:flex-1"
          />

          <div className="relative w-full shrink-0 border-t border-black/10 py-2 sm:ml-3 sm:w-auto sm:border-0 sm:py-0">
            <label htmlFor="scheme-category" className="sr-only">
              {t.ui.categoryField}
            </label>
            <select
              id="scheme-category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="cursor-pointer appearance-none bg-transparent pr-[1.5rem] text-right text-[max(0.9375rem,1.05rem)] font-medium text-ink outline-none [text-align-last:right]"
            >
              {hero.categories.map((c, i) => (
                <option key={c} value={c}>
                  {t.hero.categories[i]}
                </option>
              ))}
            </select>
            <ChevronDown
              className="pointer-events-none absolute right-0 top-1/2 size-[0.875rem] -translate-y-1/2 text-ink max-sm:top-1/2"
              strokeWidth={2.2}
              aria-hidden="true"
            />
          </div>
        </div>

        <button
          type="submit"
          className="h-[max(3.75rem,4.5rem)] w-full rounded-[0.5rem] bg-brand text-[max(1.125rem,1.35rem)] text-white transition-colors hover:bg-brand-hover sm:w-[10.3125rem]"
        >
          {t.hero.searchLabel}
        </button>
      </form>
      <AnswerMode />

      <div className="mt-[1.5625rem] flex flex-wrap items-center justify-center gap-x-[0.9375rem] gap-y-[0.625rem] text-[max(0.9375rem,1rem)]">
        <span className="-mr-[0.1875rem]">{t.hero.quickSearchesLabel}</span>
        {t.hero.quickSearches.map((label, index) => (
          <button
            key={label}
            type="button"
            onClick={() => {
              const url = ["/chat?details=1", "/schemes?topic=documents", "/schemes?topic=apply", "/schemes", "/chat"][index];
              const params = new URL(url, window.location.origin);
              if (category !== ALL) params.searchParams.set(url.startsWith("/chat") ? "category" : "sector", category);
              router.push(params.pathname + params.search);
            }}
            className="quick-pill h-[max(2.5rem,2.6rem)] rounded-full border-[1.5px] border-white/70 px-[1.0625rem] font-medium transition-colors hover:bg-white/10"
          >
            {label}
          </button>
        ))}
      </div>
    </>
  );
}
