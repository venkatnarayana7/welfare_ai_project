"use client";

import { useEffect } from "react";

/** The home page scales every size with the window width; ordinary pages (chat, sign-in, admin) need plain 16px text. */
export function useReadablePage() {
  useEffect(() => {
    document.documentElement.classList.add("chat-page");
    return () => document.documentElement.classList.remove("chat-page");
  }, []);
}
