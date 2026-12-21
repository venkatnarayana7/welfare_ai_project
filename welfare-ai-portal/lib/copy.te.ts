import type { Copy } from "./copy-types";

/**
 * Telugu copy (తెలుగు). Same structure and order as the English copy.
 * Translated from the English text in lib/content.ts; have a native Telugu
 * speaker review wording before public release.
 * Product/technical names (RAG, NLP, AI, IVR, FAQ, FastAPI) are kept as is.
 */
export const te: Copy = {
  skipLink: "ప్రధాన కంటెంట్‌కు వెళ్లండి",
  channels: {
    web: "వెబ్ పోర్టల్",
    mobile: "మొబైల్ యాప్",
    voice: "వాయిస్ / IVR",
    kiosk: "కామన్ సర్వీస్ సెంటర్ కియోస్క్",
  },
  nav: [
    {
      label: "హోమ్"
    },
    {
      label: "పౌర సేవలు",
      children: [
        {
          label: "అర్హత తనిఖీ",
          href: "/chat?details=1"
        },
        {
          label: "పత్రాల మార్గదర్శకం",
          href: "/schemes?topic=documents"
        },
        {
          label: "దరఖాస్తు విధానాలు",
          href: "/schemes?topic=apply"
        }
      ]
    },
    {
      label: "పథకాలు",
      href: "/schemes"
    },
    {
      label: "రంగాలు",
      children: [
        {
          label: "ఆర్థిక సహాయం",
          href: "/schemes?sector=Financial%20Assistance"
        },
        {
          label: "ఆరోగ్య సంరక్షణ",
          href: "/schemes?sector=Healthcare"
        },
        {
          label: "విద్య",
          href: "/schemes?sector=Education"
        },
        {
          label: "ఉపాధి",
          href: "/schemes?sector=Employment"
        },
        {
          label: "గృహ నిర్మాణం",
          href: "/schemes?sector=Housing"
        },
        {
          label: "సామాజిక భద్రత",
          href: "/schemes?sector=Social%20Security"
        }
      ]
    },
    {
      label: "సహాయకుడు",
      href: "/chat"
    }
  ],
  notifications: [
    {
      title: "వ్యక్తిగత సూచనలు",
      body: "చాట్‌లో మీ వివరాలను ఐచ్ఛికంగా నమోదు చేయవచ్చు.",
    },
    {
      title: "మూలాన్ని పరిశీలించండి",
      body: "అధికారిక పత్రంలోని భాగాన్ని చదవడానికి సమాధానంలోని సూచనను ఎంచుకోండి.",
    },
  ],
  hero: {
    title: "వ్యక్తిగతీకరించిన సంక్షేమ పథకాల సిఫార్సు",
    subtitle:
      "మీకు అర్హత ఉన్న సంక్షేమ పథకాలు, పత్రాల మార్గదర్శకం, దరఖాస్తు విధానాలు మరియు తదుపరి సహాయాన్ని మీ భాషలోనే — అన్నీ ఒకే వేదికపై పొందండి.",
    placeholder: "సంక్షేమ పథకం గురించి శోధించండి లేదా అడగండి",
    searchLabel: "శోధించండి",
    // same order as hero.categories in content.ts
    categories: [
      "అన్ని వర్గాలు",
      "ఆర్థిక సహాయం",
      "ఆరోగ్య సంరక్షణ",
      "విద్య",
      "ఉపాధి",
      "గృహ నిర్మాణం",
      "సామాజిక భద్రత",
    ],
    quickSearchesLabel: "త్వరిత శోధనలు:",
    // same order as hero.quickSearches in content.ts
    quickSearches: ["అర్హత", "పత్రాలు", "ఎలా దరఖాస్తు చేయాలి", "పథకాలు", "తదుపరి ప్రశ్నలు"],
  },
  statsLabel: "సేవల సంక్షిప్త పరిచయం",
  // same order as stats in content.ts
  statLabels: ["ప్రభుత్వ పథకాలు", "కవర్ అయిన రంగాలు", "అర్హత అంశాలు", "భాషలు", "వెబ్ పోర్టల్"],
  a11y: {
    buttonLabel: "ప్రాప్యత ఎంపికలు",
    title: "ప్రాప్యత",
    textSize: "అక్షర పరిమాణం",
    contrast: "అధిక కాంట్రాస్ట్",
    reset: "రీసెట్",
  },
  ui: {
    channelsLabel: "సేవలు పొందే మార్గాలు",
    primaryNav: "ప్రధాన మెనూ",
    openMenu: "మెనూ తెరవండి",
    closeMenu: "మెనూ మూసివేయండి",
    homeLink: "హోమ్",
    notificationsLabel: "నోటిఫికేషన్లు",
    notificationsNew: "{n} కొత్తవి",
    changeLanguage: "సంభాషణ భాషను మార్చండి",
    selected: "ఎంచుకున్నది",
    searchField: "సంక్షేమ పథకాలను శోధించండి",
    categoryField: "వర్గం",
    decreaseText: "అక్షర పరిమాణం తగ్గించండి",
    increaseText: "అక్షర పరిమాణం పెంచండి",
  },
  stubs: {
    back: "హోమ్‌కు తిరిగి వెళ్లండి",
  },
  chat: {
    title: "సంక్షేమ పథకాల సహాయకుడు",
    backHome: "హోమ్",
    placeholder: "సంక్షేమ పథకం గురించి అడగండి",
    send: "పంపండి",
    thinking: "అధికారిక మూలాలను పరిశీలిస్తోంది…",
    you: "మీరు",
    assistant: "సహాయకుడు",
    emptyTitle: "సంక్షేమ పథకం గురించి అడగండి",
    emptyBody:
      "అర్హత, పత్రాలు లేదా ఎలా దరఖాస్తు చేయాలి అనే దాని గురించి అడగండి. సమాధానాలు అధికారిక విధాన పత్రాల నుండే రావాలి; ధృవీకరించలేకపోతే సహాయకుడు ఆ విషయం చెబుతుంది.",
    verified: "అధికారిక మూలాల ఆధారంగా",
    notVerified: "అధికారిక మూలాల నుండి ధృవీకరించబడలేదు",
    clarifyBefore: "మీ అర్హతను పరిశీలించడానికి నాకు ఇవి అవసరం:",
    clarifyAfter: "వాటిని క్రింద “మీ వివరాలు” లో చేర్చవచ్చు.",
    detailsTitle: "మీ వివరాలు (ఐచ్ఛికం)",
    detailsHint: "ఈ సంభాషణలో అర్హతను పరిశీలించడానికి మాత్రమే ఉపయోగిస్తాం. సేవ్ చేయబడదు.",
    fields: {
      age: "వయస్సు",
      occupation: "వృత్తి",
      income_band: "ఆదాయ శ్రేణి",
      location: "ప్రాంతం",
      social_category: "సామాజిక వర్గం",
    },
    recommendations: "పరిశీలించదగిన పథకాలు",
    reasons: "కారణం",
    nextStep: "తదుపరి దశ",
    sources: "మూలాలు",
    page: "పేజీ",
    showPassage: "భాగాన్ని చూడండి",
    gives: "ఇది ఏమి ఇస్తుంది",
    toCheck: "దయచేసి సరిచూడండి",
    stateLabel: "రాష్ట్రం / కేంద్రపాలిత ప్రాంతం",
    areaLabel: "ప్రాంతం",
    choose: "ఎంచుకోండి…",
    notMet: "సరిపోలేదు",
    suggestions: [
      "నాకు ఏ పథకాలు లభిస్తాయి?",
      "పీఎం-కిసాన్ కింద ఎంత ఇస్తారు?",
      "పట్టణ గృహ పథకానికి ఎవరు అర్హులు?",
      "ఆయుష్మాన్ భారత్ కార్డు ఎలా పొందాలి?",
    ],
    copy: "కాపీ",
    copied: "కాపీ అయింది",
    hint: "పంపడానికి Enter · కొత్త లైన్‌కు Shift+Enter",
    answerFrom: "దిగువ అధికారిక మూలాల ఆధారంగా Groq సమాధానం",
    openSource: "అధికారిక మూలాన్ని తెరవండి",
    verifiedOn: "ధృవీకరించిన తేదీ",
    states: {
      eligible: "అర్హత ఉంది",
      possibly_eligible: "అర్హత ఉండవచ్చు",
      not_eligible: "అర్హత లేదు",
      insufficient_information: "తగినంత సమాచారం లేదు",
    },
    errorNetwork: "సేవను చేరుకోలేకపోయాం. బ్యాకెండ్ నడుస్తోందో లేదో చూసి మళ్లీ ప్రయత్నించండి.",
    errorRate: "చాలా ఎక్కువ అభ్యర్థనలు. ఒక నిమిషం ఆగి మళ్లీ ప్రయత్నించండి.",
    errorServer: "సర్వర్‌లో ఏదో సమస్య వచ్చింది. దయచేసి మళ్లీ ప్రయత్నించండి.",
    newChat: "కొత్త చాట్",
    switchTo: "భాషను మార్చండి:",
  },
};
