"use client";

import { useEffect, useState } from "react";
import { useLanguage } from "@/components/layout/LanguageProvider";

type Mode = "groq" | "search" | "rules";

const labels = {
  en: {
    groq: "Groq uses your question, source passages and eligibility results to write an answer. Leave out personal identifiers.",
    search: "Offline search shows matching passages and eligibility checks.",
    rules: "Offline demo shows eligibility checks for the bundled schemes.",
    unknown: "Leave out names, phone numbers and identity numbers.",
  },
  te: {
    groq: "సమాధానం కోసం మీ ప్రశ్న, పత్రాల్లోని భాగాలు, అర్హత ఫలితాలు Groqకు పంపుతాం. వ్యక్తిగత గుర్తింపు వివరాలు ఇవ్వవద్దు.",
    search: "ఆఫ్‌లైన్ శోధనలో సంబంధిత పత్రాల భాగాలు, అర్హత వివరాలు కనిపిస్తాయి.",
    rules: "ఆఫ్‌లైన్ డెమోలో అందుబాటులో ఉన్న పథకాల అర్హతను పరిశీలించవచ్చు.",
    unknown: "పేర్లు, ఫోన్ నంబర్లు, గుర్తింపు సంఖ్యలు ఇవ్వవద్దు.",
  },
};

export function AnswerMode() {
  const { lang } = useLanguage();
  const [mode, setMode] = useState<Mode | "unknown">("unknown");
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/answer-mode", { cache: "no-store", signal: controller.signal })
      .then(response => response.json())
      .then(({ mode }) => {
        if (mode === "groq" || mode === "rules" || mode === "search") setMode(mode);
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);
  return <p className="mx-auto mt-2 max-w-2xl text-center text-sm text-white/80">{labels[lang][mode]}</p>;
}
