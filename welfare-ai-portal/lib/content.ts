/**
 * Single source of truth for every piece of copy on the home page.
 *
 * RULE: nothing here may come from outside the project papers. Each block
 * names the document it is drawn from:
 *   [Paper]  A_Retrieval-Augmented_Multilingual.docx  (Project Report, Phase I)
 *   [PPT]    A_Retrieval-Augmented_ppt.pptx           (Phase-I review deck)
 *   [Stack]  Welfare_AI_Capstone_Tech_Stack_DRD_Virtualized_Results.pdf
 *   [Arch]   Welfare_AI_System_Architecture.pdf
 */

/* ── Brand ─────────────────────────────────────────────────────────────── */
// [Stack] cover + footer: "Welfare AI Framework"
export const brand = { line1: "Welfare AI", line2: "Framework" } as const;

/* ── Top utility bar ───────────────────────────────────────────────────── */
// [Arch §3 L1] Citizen Access Layer: web portal, mobile app, voice/IVR, CSC kiosk
export type ChannelId = "web" | "mobile" | "voice" | "kiosk";
export const channels: { id: ChannelId; label: string }[] = [
  { id: "web", label: "Web Portal" },
];

// [Stack §7] automatic detection + manual language selector; Telugu is the
// documented second language ("Same question in Telugu").
export type LanguageCode = "en" | "te";
export const languages: { code: LanguageCode; name: string; native: string }[] = [
  { code: "en", name: "English", native: "English" },
  { code: "te", name: "Telugu", native: "తెలుగు" },
];

// [Stack §2.2] Accessibility: mobile-first, readable UI, keyboard support
export const skipLinkLabel = "Skip to main content";

/* ── Primary navigation ────────────────────────────────────────────────── */
export type NavItem = { label: string; href?: string; children?: { label: string; href: string }[] };
export const navItems: NavItem[] = [
  {
    label: "Home"
  },
  {
    label: "Citizen Services",
    children: [
      {
        label: "Check eligibility",
        href: "/chat?details=1"
      },
      {
        label: "Document guidance",
        href: "/schemes?topic=documents"
      },
      {
        label: "How to apply",
        href: "/schemes?topic=apply"
      }
    ]
  },
  {
    label: "Browse schemes",
    href: "/schemes"
  },
  {
    label: "Sectors",
    children: [
      {
        label: "Financial Assistance",
        href: "/schemes?sector=Financial%20Assistance"
      },
      {
        label: "Healthcare",
        href: "/schemes?sector=Healthcare"
      },
      {
        label: "Education",
        href: "/schemes?sector=Education"
      },
      {
        label: "Employment",
        href: "/schemes?sector=Employment"
      },
      {
        label: "Housing",
        href: "/schemes?sector=Housing"
      },
      {
        label: "Social Security",
        href: "/schemes?sector=Social%20Security"
      }
    ]
  },
  {
    label: "Ask a question",
    href: "/chat"
  }
];

/* ── Header actions ────────────────────────────────────────────────────── */

export const notifications: { title: string; body: string }[] = [
  {
    title: "Personalized suggestions",
    body: "Open Your details in chat to add optional information.",
  },
  {
    title: "Check the source",
    body: "Select a citation in an answer to read the official passage.",
  },
];

/* ── Hero ──────────────────────────────────────────────────────────────── */
export const hero = {
  // [Paper] title: "…Personalized Welfare Scheme Recommendation and
  // Citizen-Centric Public Service Delivery"
  title: "Personalized Welfare Scheme Recommendation",
  // [Paper abstract] document guidance, application procedures, follow-up
  // queries, preferred language; [PPT slide 12] "unified citizen assistance platform"
  subtitle:
    "Find eligible welfare schemes, document guidance, application procedures, and follow-up support in your language — all in one unified platform.",
  placeholder: "Search or ask about a welfare scheme",
  searchLabel: "Search",
  // [Paper §1.1] financial assistance, healthcare, education, employment,
  // housing, and social security benefits
  categories: [
    "All Categories",
    "Financial Assistance",
    "Healthcare",
    "Education",
    "Employment",
    "Housing",
    "Social Security",
  ],
  quickSearchesLabel: "Quick Searches:",
  // [Paper abstract] eligibility, documents, application procedures, follow-up queries
  quickSearches: ["Eligibility", "Documents", "How to Apply", "Schemes", "Follow-ups"],
} as const;

/* ── Stats bar (the citizen's point of view) ──────────────────────────── */
// Figures a citizen cares about: how many schemes, which sectors, what is
// checked, which languages, how to reach the service.
//
export const statsLabel = "Services at a glance";

export const stats: { value: number; label: string; source: string }[] = [
  {
    value: 0,
    label: "Government Schemes",
    source: "GET /api/v1/schemes",
  },
  {
    value: hero.categories.length - 1, // minus the "All Categories" option
    label: "Sectors Covered",
    source: "Paper abstract: financial assistance, healthcare, education, employment, housing, social security",
  },
  {
    value: 5,
    label: "Eligibility Factors",
    source: "Arch §1 + Stack §5 CitizenProfile (age, income, occupation, location, social category)",
  },
  {
    value: languages.length,
    label: "Languages",
    source: "Stack §7 (English + Telugu)",
  },
  {
    value: 1,
    label: "Web Portal",
    source: "Responsive web portal",
  },
];

/* ── Accessibility widget ──────────────────────────────────────────────── */
export const a11y = {
  buttonLabel: "Accessibility options",
  title: "Accessibility",
  textSize: "Text size",
  contrast: "High contrast",
  reset: "Reset",
};
