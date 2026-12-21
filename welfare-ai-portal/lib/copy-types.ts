import type { ChannelId, NavItem } from "./content";

/**
 * Every piece of translatable text on the site. `lib/copy.ts` builds the
 * English copy from `lib/content.ts`; `lib/copy.te.ts` holds the Telugu copy.
 * Arrays that mirror a list in content.ts (categories, quick searches, stats,
 * nav items) must keep the same order and length as the English list.
 */
export type Copy = {
  skipLink: string;
  channels: Record<ChannelId, string>;
  nav: NavItem[];
  notifications: { title: string; body: string }[];
  hero: {
    title: string;
    subtitle: string;
    placeholder: string;
    searchLabel: string;
    categories: string[];
    quickSearchesLabel: string;
    quickSearches: string[];
  };
  statsLabel: string;
  statLabels: string[];
  a11y: { buttonLabel: string; title: string; textSize: string; contrast: string; reset: string };
  ui: {
    channelsLabel: string;
    primaryNav: string;
    openMenu: string;
    closeMenu: string;
    homeLink: string;
    notificationsLabel: string;
    /** "{n}" is replaced with the unread count. */
    notificationsNew: string;
    changeLanguage: string;
    selected: string;
    searchField: string;
    categoryField: string;
    decreaseText: string;
    increaseText: string;
  };
  stubs: {
    back: string;
  };
  chat: {
    title: string;
    backHome: string;
    placeholder: string;
    send: string;
    thinking: string;
    you: string;
    assistant: string;
    emptyTitle: string;
    emptyBody: string;
    verified: string;
    notVerified: string;
    clarifyBefore: string;
    clarifyAfter: string;
    detailsTitle: string;
    detailsHint: string;
    fields: Record<"age" | "occupation" | "income_band" | "location" | "social_category", string>;
    recommendations: string;
    reasons: string;
    nextStep: string;
    sources: string;
    page: string;
    showPassage: string;
    gives: string;
    toCheck: string;
    stateLabel: string;
    areaLabel: string;
    choose: string;
    notMet: string;
    suggestions: string[];
    copy: string;
    copied: string;
    hint: string;
    answerFrom: string;
    openSource: string;
    verifiedOn: string;
    states: Record<"eligible" | "possibly_eligible" | "not_eligible" | "insufficient_information", string>;
    errorNetwork: string;
    errorRate: string;
    errorServer: string;
    newChat: string;
    switchTo: string;
  };
};
