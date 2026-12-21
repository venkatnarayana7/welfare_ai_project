"use client";

import { useCallback, useRef, useState } from "react";
import { Bell } from "lucide-react";
import { useDismiss } from "@/lib/useDismiss";
import { useCopy } from "./LanguageProvider";

export function HeaderActions({ className = "" }: { className?: string }) {
  const t = useCopy();
  const notifications = t.notifications;
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const close = useCallback(() => setOpen(false), []);
  useDismiss(ref, open, close);

  return (
    <div className={`flex items-center ${className}`}>
      <div ref={ref} className="relative">
        <button
          type="button"
          aria-expanded={open}
          aria-controls="notifications-panel"
          aria-label={`${t.ui.notificationsLabel}, ${t.ui.notificationsNew.replace("{n}", String(notifications.length))}`}
          onClick={() => setOpen((v) => !v)}
          className="relative block text-white"
        >
          <Bell className="size-8 lg:size-[2.4rem]" strokeWidth={1.3} aria-hidden="true" />
          <span
            aria-hidden="true"
            className="absolute -right-[0.15rem] -top-[0.125rem] flex size-[1.3125rem] items-center justify-center rounded-full bg-[#e8101b] text-[0.75rem] font-bold leading-none text-white"
          >
            {notifications.length}
          </span>
        </button>

        {open && (
          <div
            id="notifications-panel"
            role="dialog"
            aria-label={t.ui.notificationsLabel}
            className="on-light absolute right-0 top-full z-50 mt-[1rem] w-[20rem] rounded-[0.75rem] bg-white p-[0.5rem] text-ink shadow-xl"
          >
            <ul>
              {notifications.map((n) => (
                <li key={n.title} className="rounded-[0.5rem] px-[0.75rem] py-[0.625rem] hover:bg-black/5">
                  <p className="text-[0.875rem] font-semibold">{n.title}</p>
                  <p className="text-[0.8125rem] text-black/70">{n.body}</p>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
