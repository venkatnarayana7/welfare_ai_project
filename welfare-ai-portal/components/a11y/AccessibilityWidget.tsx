"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Minus, Plus } from "lucide-react";
import { useDismiss } from "@/lib/useDismiss";
import { useCopy } from "@/components/layout/LanguageProvider";
import { AccessibilityGlyph } from "@/components/ui/icons";

const SCALES = [0.9, 1, 1.15, 1.3] as const;
const KEY = "welfare-ai:a11y";

function apply(step: number, contrast: boolean) {
  const root = document.documentElement;
  root.style.setProperty("--text-scale", String(SCALES[step]));
  root.classList.toggle("hc", contrast);
  try {
    localStorage.setItem(KEY, JSON.stringify({ step, contrast }));
  } catch {
    /* storage unavailable */
  }
}

/** Floating blue accessibility button (72px, bottom-right) with a small settings panel. */
export function AccessibilityWidget() {
  const t = useCopy();
  const a11y = t.a11y;
  const [open, setOpen] = useState(false);
  const [step, setStep] = useState(1);
  const [contrast, setContrast] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const firstRef = useRef<HTMLButtonElement>(null);

  const close = useCallback(() => setOpen(false), []);
  useDismiss(wrapRef, open, close);

  // Restore saved preferences once after mount.
  useEffect(() => {
    try {
      const raw = localStorage.getItem(KEY);
      if (!raw) return;
      const saved = JSON.parse(raw) as { step?: number; contrast?: boolean };
      const s = typeof saved.step === "number" && saved.step in SCALES ? saved.step : 1;
      const c = Boolean(saved.contrast);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- hydrate from storage after mount
      setStep(s);
      setContrast(c);
      apply(s, c);
    } catch {
      /* ignore corrupt storage */
    }
  }, []);

  useEffect(() => {
    if (open) firstRef.current?.focus();
  }, [open]);

  const update = (s: number, c: boolean) => {
    setStep(s);
    setContrast(c);
    apply(s, c);
  };

  return (
    <div
      ref={wrapRef}
      className="fixed bottom-4 right-4 z-40 lg:bottom-[4.0625rem] lg:right-[5.75rem]"
      onKeyDown={(e) => {
        if (e.key === "Escape" && open) {
          setOpen(false);
          triggerRef.current?.focus();
        }
      }}
    >
      {open && (
        <div
          role="dialog"
          aria-label={a11y.title}
          className="on-light absolute bottom-full right-0 mb-[1rem] w-[17rem] rounded-[1rem] bg-white p-[1.25rem] text-ink shadow-2xl"
        >
          <p className="text-[1rem] font-semibold">{a11y.title}</p>

          <div className="mt-[1rem] flex items-center justify-between">
            <span className="text-[0.875rem]">{a11y.textSize}</span>
            <div className="flex items-center gap-[0.5rem]">
              <button
                ref={firstRef}
                type="button"
                aria-label={t.ui.decreaseText}
                disabled={step === 0}
                onClick={() => update(step - 1, contrast)}
                className="flex size-[2.25rem] items-center justify-center rounded-full border border-black/20 disabled:opacity-40"
              >
                <Minus className="size-[1rem]" aria-hidden="true" />
              </button>
              <span className="w-[3rem] text-center text-[0.875rem] tabular-nums" aria-live="polite">
                {Math.round(SCALES[step] * 100)}%
              </span>
              <button
                type="button"
                aria-label={t.ui.increaseText}
                disabled={step === SCALES.length - 1}
                onClick={() => update(step + 1, contrast)}
                className="flex size-[2.25rem] items-center justify-center rounded-full border border-black/20 disabled:opacity-40"
              >
                <Plus className="size-[1rem]" aria-hidden="true" />
              </button>
            </div>
          </div>

          <div className="mt-[1rem] flex items-center justify-between">
            <span id="hc-label" className="text-[0.875rem]">
              {a11y.contrast}
            </span>
            <button
              type="button"
              role="switch"
              aria-checked={contrast}
              aria-labelledby="hc-label"
              onClick={() => update(step, !contrast)}
              className={`relative h-[1.5rem] w-[2.75rem] rounded-full transition-colors ${
                contrast ? "bg-a11y" : "bg-black/25"
              }`}
            >
              <span
                className={`absolute top-[0.1875rem] size-[1.125rem] rounded-full bg-white transition-all ${
                  contrast ? "left-[1.4375rem]" : "left-[0.1875rem]"
                }`}
              />
            </button>
          </div>

          <button
            type="button"
            onClick={() => update(1, false)}
            className="mt-[1.25rem] w-full rounded-[0.5rem] border border-black/20 py-[0.5rem] text-[0.875rem] font-medium hover:bg-black/5"
          >
            {a11y.reset}
          </button>
        </div>
      )}

      <button
        ref={triggerRef}
        type="button"
        aria-label={a11y.buttonLabel}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="block size-14 rounded-full bg-a11y shadow-lg transition-transform hover:scale-105 lg:size-[4.5rem]"
      >
        <AccessibilityGlyph className="size-full" />
      </button>
    </div>
  );
}
