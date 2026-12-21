"use client";

import { useCallback, useRef, useState } from "react";
import Link from "next/link";
import { ChevronDown, Menu, X } from "lucide-react";
import { useDismiss } from "@/lib/useDismiss";
import { useCopy } from "./LanguageProvider";

/**
 * Desktop (lg+): frosted pill, exactly centred, 770 × 60 on the 1920 canvas.
 * Mobile: hamburger + accordion panel. Dropdowns are disclosure widgets
 * (button + aria-expanded), open on hover or click, close on Esc / outside.
 */
export function PrimaryNav() {
  const t = useCopy();
  const navItems = t.nav;
  const [openIdx, setOpenIdx] = useState<number | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);
  const closeAll = useCallback(() => {
    setOpenIdx(null);
    setMobileOpen(false);
  }, []);
  useDismiss(wrapRef, openIdx !== null || mobileOpen, closeAll);

  return (
    <div ref={wrapRef} className="contents">
      {/* ── Desktop pill ─────────────────────────────────────────────── */}
      <nav
        aria-label={t.ui.primaryNav}
        className="nav-pill on-light absolute left-1/2 top-0 hidden h-[3.75rem] w-[48.125rem] -translate-x-1/2 items-center justify-between rounded-full bg-white/70 px-[2.375rem] text-[0.875rem] font-semibold text-ink backdrop-blur-md lg:flex"
      >
        {navItems.map((item, i) => {
          if (!item.children) {
            return (
              <Link key={item.label} href={item.href ?? "/"} className="rounded-sm py-2">
                {item.label}
              </Link>
            );
          }
          const open = openIdx === i;
          return (
            <div
              key={item.label}
              className="relative"
              onMouseEnter={() => setOpenIdx(i)}
              onMouseLeave={() => setOpenIdx((cur) => (cur === i ? null : cur))}
            >
              <button
                type="button"
                aria-expanded={open}
                aria-controls={`nav-panel-${i}`}
                onClick={() => setOpenIdx(open ? null : i)}
                className="flex items-center gap-[0.375rem] rounded-sm py-2"
              >
                {item.label}
                <ChevronDown
                  className={`size-[0.8125rem] transition-transform ${open ? "rotate-180" : ""}`}
                  strokeWidth={2.4}
                  aria-hidden="true"
                />
              </button>
              {open && (
                <div className="absolute left-1/2 top-full z-50 -translate-x-1/2 pt-[0.75rem]">
                  <ul
                    id={`nav-panel-${i}`}
                    className="min-w-[14rem] whitespace-nowrap rounded-[0.75rem] bg-white py-[0.5rem] shadow-xl"
                  >
                    {item.children.map((c) => (
                      <li key={c.label}>
                        <Link
                          href={c.href}
                          onClick={closeAll}
                          className="block px-[1.25rem] py-[0.5rem] font-medium hover:bg-black/5"
                        >
                          {c.label}
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          );
        })}
      </nav>

      {/* ── Mobile / tablet ─────────────────────────────────────────── */}
      <div className="order-last lg:hidden">
        <button
          type="button"
          aria-expanded={mobileOpen}
          aria-controls="mobile-nav"
          aria-label={mobileOpen ? t.ui.closeMenu : t.ui.openMenu}
          onClick={() => setMobileOpen((v) => !v)}
          className="flex size-10 items-center justify-center rounded-full bg-white/70 text-ink backdrop-blur-md"
        >
          {mobileOpen ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
        {mobileOpen && (
          <nav
            id="mobile-nav"
            aria-label={t.ui.primaryNav}
            className="on-light absolute inset-x-4 top-full z-50 mt-3 max-h-[75svh] overflow-y-auto rounded-2xl bg-white p-3 text-[0.95rem] text-ink shadow-xl"
          >
            <ul>
              {navItems.map((item) => (
                <li key={item.label} className="border-b border-black/5 last:border-0">
                  {item.children ? (
                    <details>
                      <summary className="flex cursor-pointer list-none items-center justify-between px-3 py-3 font-medium">
                        {item.label}
                        <ChevronDown className="size-4" aria-hidden="true" />
                      </summary>
                      <ul className="pb-2">
                        {item.children.map((c) => (
                          <li key={c.label}>
                            <Link href={c.href} onClick={closeAll} className="block px-6 py-2">
                              {c.label}
                            </Link>
                          </li>
                        ))}
                      </ul>
                    </details>
                  ) : (
                    <Link href={item.href ?? "/"} onClick={closeAll} className="block px-3 py-3 font-medium">
                      {item.label}
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          </nav>
        )}
      </div>
    </div>
  );
}
