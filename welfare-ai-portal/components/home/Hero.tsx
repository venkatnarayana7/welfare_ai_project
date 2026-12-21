"use client";

import { useCopy } from "@/components/layout/LanguageProvider";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { SearchBox } from "./SearchBox";

/**
 * Full-bleed hero. The headline cluster (h1 → sub → search → quick searches)
 * is vertically centred in the hero, which is how the reference is composed.
 */
export function Hero() {
  const t = useCopy();
  return (
    <div className="hero-bg relative flex flex-1 flex-col bg-hero lg:min-h-[48.75rem]">
      <SiteHeader />

      <main
        id="main-content"
        tabIndex={-1}
        className="relative z-10 flex flex-1 flex-col items-center justify-center px-4 pb-12 pt-28 text-center outline-none lg:px-0 lg:pb-[0.5rem] lg:pt-0"
      >
        <h1 className="text-[1.75rem] font-bold leading-tight text-white sm:text-[2rem] lg:text-[2.3rem] lg:leading-[2.75rem]">
          {t.hero.title}
        </h1>
        <p className="mt-[1.22rem] max-w-[41rem] text-balance text-[1rem] leading-[1.5rem] text-white">
          {t.hero.subtitle}
        </p>
        <SearchBox />
      </main>
    </div>
  );
}
