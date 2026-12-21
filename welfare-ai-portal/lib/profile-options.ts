/**
 * Controlled choices for the five eligibility factors (Arch §1, Stack §5). The codes are identical to the backend's
 * (backend/app/vocab.py) - the engine matches on codes, so a dropdown instead of free text keeps matching exact.
 * Telugu labels should be reviewed by a native speaker, like the rest of the Telugu text.
 */
import type { LanguageCode } from "./content";

export type Option = { code: string; label: Record<LanguageCode, string> };

const o = (code: string, en: string, te: string): Option => ({ code, label: { en, te } });

export const occupations: Option[] = [
  o("farmer", "Farmer / cultivator", "రైతు / సాగుదారు"),
  o("agricultural_labourer", "Agricultural labourer", "వ్యవసాయ కూలీ"),
  o("daily_wage_labourer", "Daily-wage labourer", "రోజువారీ కూలీ"),
  o("street_vendor", "Street vendor", "వీధి వ్యాపారి"),
  o("artisan", "Traditional artisan / craftsperson", "సంప్రదాయ చేతివృత్తిదారు"),
  o("weaver", "Weaver", "నేత కార్మికుడు"),
  o("fisherman", "Fisherman", "మత్స్యకారుడు"),
  o("toddy_tapper", "Toddy tapper", "కల్లుగీత కార్మికుడు"),
  o("cobbler", "Cobbler / leather worker", "చర్మకారుడు"),
  o("self_employed", "Self-employed / small business", "స్వయం ఉపాధి / చిన్న వ్యాపారం"),
  o("private_employee", "Private-sector employee", "ప్రైవేట్ ఉద్యోగి"),
  o("government_employee", "Government employee", "ప్రభుత్వ ఉద్యోగి"),
  o("retired_pensioner", "Retired / pensioner", "పదవీ విరమణ పొందినవారు / పింఛనుదారు"),
  o("professional", "Professional (doctor, engineer, lawyer, CA, architect)", "వృత్తి నిపుణుడు (డాక్టర్, ఇంజనీర్, న్యాయవాది, సీఏ, ఆర్కిటెక్ట్)"),
  o("student", "Student", "విద్యార్థి"),
  o("unemployed", "Unemployed", "నిరుద్యోగి"),
  o("homemaker", "Homemaker", "గృహిణి"),
  o("other", "Other", "ఇతర"),
];

export const incomeBands: Option[] = [
  o("up_to_3_lakh", "Up to ₹3 lakh a year", "ఏడాదికి ₹3 లక్షల వరకు"),
  o("3_to_6_lakh", "Above ₹3 lakh, up to ₹6 lakh", "₹3 లక్షల పైన, ₹6 లక్షల వరకు"),
  o("6_to_9_lakh", "Above ₹6 lakh, up to ₹9 lakh", "₹6 లక్షల పైన, ₹9 లక్షల వరకు"),
  o("above_9_lakh", "Above ₹9 lakh", "₹9 లక్షల పైన"),
];

export const socialCategories: Option[] = [
  o("general", "General", "సాధారణ"),
  o("obc", "OBC / BC", "బీసీ / ఓబీసీ"),
  o("sc", "Scheduled Caste (SC)", "షెడ్యూల్డ్ కులం (ఎస్సీ)"),
  o("st", "Scheduled Tribe (ST)", "షెడ్యూల్డ్ తెగ (ఎస్టీ)"),
];

export const areaTypes: Option[] = [
  o("rural", "Rural area", "గ్రామీణ ప్రాంతం"),
  o("urban", "Urban area", "పట్టణ ప్రాంతం"),
];

/** States and union territories (names are proper nouns and are shown in English in both languages). */
export const states: string[] = [
  "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
  "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
  "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
  "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
  "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
];
