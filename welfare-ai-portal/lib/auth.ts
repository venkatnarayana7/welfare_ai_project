"use client";

/** Admin session only. Citizen chat never attaches this token. */

import { useCallback, useEffect, useState } from "react";

export type Me = { user_id: string; email: string; role: "citizen" | "admin"; language: "en" | "te"; consent: boolean };

const TOKEN_KEY = "welfare-ai:token";
const CHANGED = "welfare-ai:auth-changed";

export class AuthError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

function setToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* storage unavailable: the session just won't persist */
  }
  window.dispatchEvent(new Event(CHANGED));
}

/** fetch with the signed-in user's token; throws AuthError on a non-2xx answer with the server's message. */
export async function authFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  let res: Response;
  try {
    res = await fetch(`/api/v1${path}`, { ...init, headers });
  } catch {
    throw new AuthError(0, "Cannot reach the service");
  }
  if (!res.ok) {
    let detail = `Service error (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail) && body.detail[0]?.msg) detail = String(body.detail[0].msg);
    } catch {
      /* keep the generic message */
    }
    throw new AuthError(res.status, detail);
  }
  return (await res.json()) as T;
}

export async function signIn(email: string, password: string): Promise<void> {
  const out = await authFetch<{ access_token: string }>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
  setToken(out.access_token);
}

export function signOut() {
  setToken(null);
}

/** The signed-in user (null = signed out, undefined = still checking). Stays in sync across tabs and components. */
export function useMe(): Me | null | undefined {
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  const refresh = useCallback(async () => {
    if (!getToken()) {
      setMe(null);
      return;
    }
    try {
      setMe(await authFetch<Me>("/auth/me"));
    } catch (e) {
      if (e instanceof AuthError && e.status === 401) setToken(null); // expired or invalid token
      setMe(null);
    }
  }, []);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- load the session after mount
    void refresh();
    window.addEventListener(CHANGED, refresh);
    window.addEventListener("storage", refresh);
    return () => {
      window.removeEventListener(CHANGED, refresh);
      window.removeEventListener("storage", refresh);
    };
  }, [refresh]);
  return me;
}
