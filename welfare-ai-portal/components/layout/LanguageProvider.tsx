"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { LanguageCode } from "@/lib/content";
import { copy, type Copy } from "@/lib/copy";

type LanguageContextValue = { lang: LanguageCode; setLang: (l: LanguageCode) => void };

const LanguageContext = createContext<LanguageContextValue>({
  lang: "en",
  setLang: () => {},
});

const STORAGE_KEY = "welfare-ai:lang";

/**
 * Holds the citizen's preferred language (Stack §7: manual language selector).
 * It switches every text on the site (see lib/copy.ts + lib/copy.te.ts), sets
 * the html `lang` attribute, is remembered in the browser and is forwarded to
 * the chat route as `lang`.
 */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<LanguageCode>("en");

  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- hydrate from storage after mount
      if (saved === "en" || saved === "te") setLangState(saved);
    } catch {
      /* storage unavailable — keep default */
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((next: LanguageCode) => {
    setLangState(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* ignore */
    }
  }, []);

  const value = useMemo(() => ({ lang, setLang }), [lang, setLang]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export const useLanguage = () => useContext(LanguageContext);

/** The text of the whole site in the language the citizen picked. */
export function useCopy(): Copy {
  return copy[useLanguage().lang];
}
