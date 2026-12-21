"use client";

import { useEffect, useState } from "react";
import type { LanguageCode } from "./content";

type Scheme = { name: string; summary: string; sector: string };

export function useSchemes(language: LanguageCode) {
  const [result, setResult] = useState<{ language: LanguageCode; items: Scheme[] | null }>();
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/schemes?language=" + language, { signal: controller.signal, cache: "no-store" })
      .then(async response => {
        if (!response.ok) throw new Error("Directory unavailable");
        const items = await response.json();
        if (!Array.isArray(items)) throw new Error("Invalid directory");
        if (!controller.signal.aborted) setResult({ language, items });
      })
      .catch(() => {
        if (!controller.signal.aborted) setResult({ language, items: null });
      });
    return () => controller.abort();
  }, [language]);
  return result?.language === language ? result.items : undefined;
}
