"use client";

import { Fragment } from "react";
import { stats } from "@/lib/content";
import { useSchemes } from "@/lib/useSchemes";
import { useCopy, useLanguage } from "@/components/layout/LanguageProvider";

/**
 * Dark stats band, 178px tall on the 1920 canvas. Five centred figures
 * separated by thin red dividers; each item carries 60px side padding.
 * Figures are written from the citizen's point of view (see lib/content.ts).
 */
export function StatsBar() {
  const t = useCopy();
  const { lang } = useLanguage();
  const schemes = useSchemes(lang);
  const counts = schemes ? [schemes.length, new Set(schemes.map(s => s.sector)).size] : ["—", "—"];
  return (
    <section aria-label={t.statsLabel} className="bg-stats">
      <ul className="mx-auto grid max-w-md grid-cols-2 gap-y-8 px-4 py-10 sm:max-w-none sm:grid-cols-3 lg:flex lg:h-[11.125rem] lg:items-center lg:justify-center lg:gap-0 lg:px-0 lg:py-0">
        {stats.map((s, i) => (
          <Fragment key={s.label}>
            {i > 0 && (
              <li
                aria-hidden="true"
                className="hidden h-[2.8125rem] w-[1.5px] bg-divider lg:block"
              />
            )}
            <li className="text-center lg:px-[3.75rem]">
              <span className="block text-[2.25rem] font-light leading-none text-[#f2f2f4] lg:text-[3rem]">
                {counts[i] ?? s.value}
              </span>
              <span className="stat-label mt-[0.75rem] block text-[0.875rem] leading-6 text-stat-label lg:mt-[1.0625rem] lg:text-[1rem]">
                {t.statLabels[i]}
              </span>
            </li>
          </Fragment>
        ))}
      </ul>
    </section>
  );
}
