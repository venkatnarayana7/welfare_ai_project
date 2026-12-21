"use client";

import { Globe, Monitor, PhoneCall, Smartphone } from "lucide-react";
import { channels, type ChannelId } from "@/lib/content";
import { useCopy } from "./LanguageProvider";
import { LanguageSwitcher } from "./LanguageSwitcher";

const channelIcon: Record<ChannelId, typeof Globe> = {
  web: Globe,
  mobile: Smartphone,
  voice: PhoneCall,
  kiosk: Monitor,
};

/**
 * Dark utility strip. Left: the four citizen access channels from the
 * architecture (occupying the reference's flag + social-icon slot).
 * Right: skip link + language selector.
 */
export function TopBar() {
  const t = useCopy();
  return (
    <div className="flex h-[2.625rem] items-center justify-between bg-bar px-4 text-[0.875rem] text-white lg:pl-[11.125rem] lg:pr-[11.8125rem]">
      <ul aria-label={t.ui.channelsLabel} className="hidden items-center gap-[1rem] sm:flex">
        {channels.map((c) => {
          const Icon = channelIcon[c.id];
          const label = t.channels[c.id];
          return (
            <li key={c.id} title={label} className="flex">
              <Icon className="size-[1.375rem]" strokeWidth={1.6} aria-hidden="true" />
              <span className="ml-2">{label}</span>
            </li>
          );
        })}
      </ul>

      <div className="ml-auto flex items-center gap-[1.8rem]">
        <a href="#main-content" className="text-[0.875rem] font-medium">
          {t.skipLink}
        </a>
        <LanguageSwitcher />
      </div>
    </div>
  );
}
