/** Strings of the sign-in page, the header account menu and the admin console, in both site languages. */

export type AuthCopy = {
  signInTab: string;
  email: string;
  password: string;
  submitIn: string;
  working: string;
  back: string;
  signedInAs: string;
  signOut: string;
  openAdmin: string;
  errors: Record<string, string>;
  admin: {
    title: string;
    subtitle: string;
    noAccess: string;
    signInFirst: string;
    refresh: string;
    all: string;
    verified: string;
    pending: string;
    held: string;
    superseded: string;
    colDocument: string;
    colScheme: string;
    colStatus: string;
    colChecked: string;
    colActions: string;
    verify: string;
    verifyAnyway: string;
    reingest: string;
    official: string;
    notOfficial: string;
    uploadTitle: string;
    file: string;
    docTitle: string;
    publisher: string;
    sourceUrl: string;
    version: string;
    schemeName: string;
    sector: string;
    language: string;
    upload: string;
    uploaded: string;
    duplicate: string;
    failed: string;
    empty: string;
    pages: string;
  };
};

const en: AuthCopy = {
  signInTab: "Sign in",
  email: "Email",
  password: "Password",
  submitIn: "Sign in",
  working: "Please wait…",
  back: "Back to home",
  signedInAs: "Signed in as",
  signOut: "Sign out",
  openAdmin: "Admin console",
  errors: {
    network: "Cannot reach the service. Check your connection and try again.",
    "401": "Incorrect email or password.",
    "422": "Check your email and password.",
    "429": "Too many attempts. Please wait a minute and try again.",
    other: "Something went wrong. Please try again.",
  },
  admin: {
    title: "Administrator console",
    subtitle: "Source documents behind every answer: upload, check and verify them. Only verified documents are used to answer citizens.",
    noAccess: "This page is for administrators only.",
    signInFirst: "Please sign in with an administrator account.",
    refresh: "Refresh",
    all: "All",
    verified: "Verified",
    pending: "Awaiting verification",
    held: "Held for review",
    superseded: "Superseded",
    colDocument: "Document",
    colScheme: "Scheme",
    colStatus: "Status",
    colChecked: "Last verified",
    colActions: "Actions",
    verify: "Verify",
    verifyAnyway: "Verify anyway",
    reingest: "Re-read",
    official: "Official source",
    notOfficial: "Not an official domain",
    uploadTitle: "Upload a document",
    file: "PDF or text file",
    docTitle: "Title (include the publisher and date)",
    publisher: "Publisher",
    sourceUrl: "Source URL",
    version: "Version",
    schemeName: "Scheme name",
    sector: "Sector",
    language: "Language",
    upload: "Upload and read",
    uploaded: "Uploaded. It stays unverified until you verify it.",
    duplicate: "This exact file is already stored.",
    failed: "Upload failed",
    empty: "No documents yet.",
    pages: "pages",
  },
};

const te: AuthCopy = {
  signInTab: "సైన్ ఇన్",
  email: "ఈమెయిల్",
  password: "పాస్‌వర్డ్",
  submitIn: "సైన్ ఇన్",
  working: "దయచేసి వేచి ఉండండి…",
  back: "హోమ్‌కు వెళ్ళండి",
  signedInAs: "సైన్ ఇన్ అయినవారు",
  signOut: "సైన్ అవుట్",
  openAdmin: "అడ్మిన్ కన్సోల్",
  errors: {
    network: "సేవను చేరుకోలేకపోయాం. మీ కనెక్షన్ చూసి మళ్లీ ప్రయత్నించండి.",
    "401": "ఈమెయిల్ లేదా పాస్‌వర్డ్ తప్పు.",
    "422": "ఈమెయిల్, పాస్‌వర్డ్ సరిచూడండి.",
    "429": "చాలా ప్రయత్నాలు జరిగాయి. ఒక నిమిషం ఆగి మళ్లీ ప్రయత్నించండి.",
    other: "ఏదో తప్పు జరిగింది. దయచేసి మళ్లీ ప్రయత్నించండి.",
  },
  admin: {
    title: "అడ్మినిస్ట్రేటర్ కన్సోల్",
    subtitle: "ప్రతి సమాధానం వెనుక ఉన్న మూల పత్రాలు: వాటిని అప్‌లోడ్ చేసి, పరిశీలించి, ధృవీకరించండి. ధృవీకరించిన పత్రాలనే పౌరులకు సమాధానం ఇవ్వడానికి ఉపయోగిస్తారు.",
    noAccess: "ఈ పేజీ అడ్మినిస్ట్రేటర్లకు మాత్రమే.",
    signInFirst: "దయచేసి అడ్మినిస్ట్రేటర్ ఖాతాతో సైన్ ఇన్ చేయండి.",
    refresh: "రిఫ్రెష్",
    all: "అన్నీ",
    verified: "ధృవీకరించినవి",
    pending: "ధృవీకరణ కోసం వేచి ఉన్నవి",
    held: "సమీక్ష కోసం ఆపినవి",
    superseded: "పాతవి (భర్తీ అయినవి)",
    colDocument: "పత్రం",
    colScheme: "పథకం",
    colStatus: "స్థితి",
    colChecked: "చివరి ధృవీకరణ",
    colActions: "చర్యలు",
    verify: "ధృవీకరించు",
    verifyAnyway: "అయినా ధృవీకరించు",
    reingest: "మళ్లీ చదువు",
    official: "అధికారిక మూలం",
    notOfficial: "అధికారిక డొమైన్ కాదు",
    uploadTitle: "పత్రాన్ని అప్‌లోడ్ చేయండి",
    file: "PDF లేదా టెక్స్ట్ ఫైల్",
    docTitle: "శీర్షిక (ప్రచురణకర్త, తేదీ చేర్చండి)",
    publisher: "ప్రచురణకర్త",
    sourceUrl: "మూలం URL",
    version: "వెర్షన్",
    schemeName: "పథకం పేరు",
    sector: "రంగం",
    language: "భాష",
    upload: "అప్‌లోడ్ చేసి చదువు",
    uploaded: "అప్‌లోడ్ అయింది. మీరు ధృవీకరించే వరకు ఇది ధృవీకరించనిదిగానే ఉంటుంది.",
    duplicate: "ఇదే ఫైల్ ఇప్పటికే నిల్వ ఉంది.",
    failed: "అప్‌లోడ్ విఫలమైంది",
    empty: "ఇంకా పత్రాలు లేవు.",
    pages: "పేజీలు",
  },
};

export const authCopy = { en, te };
