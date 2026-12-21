/**
 * Client for the FastAPI backend (Stack §12). Types mirror backend/app/schemas.py.
 * Requests go to /api/v1/... on this site; next.config.ts forwards them to the backend.
 */

export type EligibilityState = "eligible" | "possibly_eligible" | "not_eligible" | "insufficient_information";

export type ProfileField = "age" | "occupation" | "income_band" | "location" | "social_category";
export const PROFILE_FIELDS: ProfileField[] = ["age", "occupation", "income_band", "location", "social_category"];
export type Profile = {
  age?: number;
  occupation?: string;
  income_band?: string;
  /** State / union territory. */
  location?: string;
  /** rural | urban */
  area_type?: string;
  social_category?: string;
};

export type Citation = {
  local_pdf?: string | null;
  document_title: string;
  version: string | null;
  page: number | null;
  section: string | null;
  /** The quoted passage from the official document. */
  excerpt: string | null;
  /** Where the citizen can check it themselves. */
  source_url: string | null;
  last_verified: string | null;
};

export type SchemeRecommendation = {
  scheme_id: string | null;
  scheme_name: string;
  /** What the scheme gives, in one plain sentence. */
  summary: string | null;
  eligibility_state: EligibilityState;
  /** Conditions met / not met ("Not met: …" and "Excluded: …" mean not met). */
  reasons: string[];
  missing_fields: string[];
  /** Conditions the profile cannot answer: "please check". */
  to_verify: string[];
  citations: Citation[];
  next_step: string | null;
};

export type ChatResponse = {
  request_id: string;
  conversation_id: string;
  message_id: string;
  language: "en" | "te";
  answer: string;
  status: "answered" | "clarification" | "no_evidence";
  grounded: boolean;
  recommendations: SchemeRecommendation[];
  citations: Citation[];
  clarification_fields: string[];
  disclaimer: string;
  pipeline: "stub" | "retrieval" | "rag";
};

export type ChatRequest = {
  message: string;
  language?: "en" | "te";
  category?: string;
  profile?: Profile;
  conversation_id?: string;
};

export class ApiError extends Error {
  constructor(
    public kind: "network" | "rate_limit" | "server",
    message: string,
  ) {
    super(message);
  }
}

export async function sendChat(body: ChatRequest): Promise<ChatResponse> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  let res: Response;
  try {
    res = await fetch("/api/v1/chat", { method: "POST", headers, body: JSON.stringify(body) });
  } catch {
    throw new ApiError("network", "Cannot reach the service");
  }
  if (res.status === 429) throw new ApiError("rate_limit", "Too many requests");
  if (!res.ok) throw new ApiError("server", `Service error (${res.status})`);
  return (await res.json()) as ChatResponse;
}
