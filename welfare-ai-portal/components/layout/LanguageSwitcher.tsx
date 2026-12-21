"use client";

import { useCallback, useRef, useState } from "react";
import { Check } from "lucide-react";
import { languages } from "@/lib/content";
import { useDismiss } from "@/lib/useDismiss";
import { SolidCaret } from "@/components/ui/icons";
import { useCopy, useLanguage } from "./LanguageProvider";

/**
 * Top-right saffron language link + caret. Like the reference it shows the
 * language you can switch *to* (the page is currently in the other one).
 */
export function LanguageSwitcher() {
  const { lang, setLang } = useLanguage();
  const t = useCopy();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const close = useCallback(() => setOpen(false), []);
  useDismiss(ref, open, close);

  const other = languages.find((l) => l.code !== lang) ?? languages[0];

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-haspopup="true"
        aria-controls="language-menu"
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-[0.3rem] text-[0.875rem] font-medium text-saffron"
      >
        <span lang={other.code}>{other.native}</span>
        <SolidCaret className="h-[0.4rem] w-[0.6rem] text-white" />
        <span className="sr-only">{t.ui.changeLanguage}</span>
      </button>

      {open && (
        <ul
          id="language-menu"
          className="on-light absolute right-0 top-full z-50 mt-[0.5rem] min-w-[9rem] rounded-[0.5rem] bg-white py-[0.375rem] text-[0.875rem] text-ink shadow-xl"
        >
          {languages.map((l) => (
            <li key={l.code}>
              <button
                type="button"
                lang={l.code}
                onClick={() => {
                  setLang(l.code);
                  setOpen(false);
                }}
                className="flex w-full items-center justify-between gap-4 px-[1rem] py-[0.5rem] text-left hover:bg-black/5"
              >
                {l.native}
                {l.code === lang && <Check className="size-[1rem]" aria-label={t.ui.selected} />}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
