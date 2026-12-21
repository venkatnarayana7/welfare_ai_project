"""Controlled vocabularies for the five eligibility factors (Arch s1 / DRD s5: age, income, occupation, location,
social category). Using fixed codes instead of free text is what makes rule matching exact and explainable.

Codes are stable identifiers; the human labels (English here, Telugu in lib/profile-options.ts on the web side) can change.
"""

# occupation code -> English label
OCCUPATIONS: dict[str, str] = {
    "farmer": "Farmer / cultivator",
    "agricultural_labourer": "Agricultural labourer",
    "daily_wage_labourer": "Daily-wage labourer",
    "street_vendor": "Street vendor",
    "artisan": "Traditional artisan / craftsperson",
    "weaver": "Weaver",
    "fisherman": "Fisherman",
    "toddy_tapper": "Toddy tapper",
    "cobbler": "Cobbler / leather worker",
    "self_employed": "Self-employed / small business",
    "private_employee": "Private-sector employee",
    "government_employee": "Government employee",
    "retired_pensioner": "Retired / pensioner",
    "professional": "Professional (doctor, engineer, lawyer, CA, architect)",
    "student": "Student",
    "unemployed": "Unemployed",
    "homemaker": "Homemaker",
    "other": "Other",
}

# income band code -> (exclusive lower bound, inclusive upper bound) of ANNUAL household income in rupees.
# The cut-offs follow the thresholds the verified documents use (PMAY-U 2.0: EWS up to 3 lakh, LIG 3-6, MIG 6-9).
INCOME_BANDS: dict[str, tuple[int, int | None]] = {
    "up_to_3_lakh": (0, 300_000),
    "3_to_6_lakh": (300_000, 600_000),
    "6_to_9_lakh": (600_000, 900_000),
    "above_9_lakh": (900_000, None),
}
INCOME_LABELS = {
    "up_to_3_lakh": "Up to ₹3 lakh a year",
    "3_to_6_lakh": "Above ₹3 lakh, up to ₹6 lakh",
    "6_to_9_lakh": "Above ₹6 lakh, up to ₹9 lakh",
    "above_9_lakh": "Above ₹9 lakh",
}

SOCIAL_CATEGORIES: dict[str, str] = {
    "general": "General",
    "obc": "OBC / BC",
    "sc": "Scheduled Caste (SC)",
    "st": "Scheduled Tribe (ST)",
}

AREA_TYPES: dict[str, str] = {"rural": "Rural area", "urban": "Urban area"}

STATES: list[str] = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
    "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi",
    "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
]

# which stored profile field a rule attribute needs (used to ask a targeted question when it is missing, FR-12)
ATTRIBUTE_TO_FIELD = {
    "age": "age",
    "income": "income_band",
    "occupation": "occupation",
    "state": "location",
    "area_type": "location",
    "social_category": "social_category",
}
