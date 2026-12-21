"use client";

import Link from "next/link";
import { brand } from "@/lib/content";
import { LogoMark } from "@/components/ui/icons";
import { useCopy } from "./LanguageProvider";

/** Mark + two-line wordmark, the same slot and proportions as the reference's emblem + "Government of / Assam". */
export function Logo({ className = "" }: { className?: string }) {
  const t = useCopy();
  return (
    <Link
      href="/"
      aria-label={`${brand.line1} ${brand.line2} — ${t.ui.homeLink}`}
      className={`flex items-center gap-[0.4rem] text-white ${className}`}
    >
      <LogoMark className="h-[2.625rem] w-[2rem] text-white/90" />
      <span className="text-[1.0625rem] leading-[1.5rem]">
        {brand.line1}
        <br />
        {brand.line2}
      </span>
    </Link>
  );
}
