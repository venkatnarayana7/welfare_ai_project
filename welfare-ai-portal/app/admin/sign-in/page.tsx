"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useLanguage } from "@/components/layout/LanguageProvider";
import { AuthError, signIn, signOut, useMe } from "@/lib/auth";
import { authCopy } from "@/lib/auth-copy";
import { useReadablePage } from "@/lib/useReadablePage";

export default function LoginPage() {
  useReadablePage();
  const { lang } = useLanguage();
  const c = authCopy[lang];
  const router = useRouter();
  const me = useMe();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(email.trim(), password);
      router.replace("/admin");
    } catch (err) {
      const status = err instanceof AuthError ? err.status : -1;
      setError(status === 0 ? c.errors.network : (c.errors[String(status)] ?? c.errors.other));
    } finally {
      setBusy(false);
    }
  }

  const input =
    "w-full rounded-lg border border-white/30 bg-white/10 px-4 py-3.5 text-[1.125rem] text-white placeholder:text-white/50 outline-none focus:border-white/70";

  return (
    <main className="mx-auto flex min-h-svh w-full max-w-lg flex-col justify-center gap-5 px-6 py-12 text-base">
      <div>
        <h1 className="text-2xl font-bold">{c.admin.title}</h1>
        <p className="mt-2 text-white/75">{c.admin.signInFirst}</p>
      </div>

      {me ? (
        <div className="flex flex-col gap-3 rounded-xl border border-white/15 bg-white/5 p-5">
          <p>
            {c.signedInAs} <strong>{me.email}</strong>
          </p>
          <div className="flex flex-wrap gap-3">
            {me.role === "admin" && (
              <Link href="/admin" className="rounded-md border border-white/40 px-4 py-2 font-medium hover:bg-white/10">
                {c.openAdmin}
              </Link>
            )}
            <button type="button" onClick={signOut} className="rounded-md border border-white/40 px-4 py-2 font-medium hover:bg-white/10">
              {c.signOut}
            </button>
          </div>
        </div>
      ) : (
        <form onSubmit={submit} className="flex flex-col gap-4 rounded-xl border border-white/15 bg-white/5 p-5" noValidate>
          <label className="flex flex-col gap-1.5 text-base">
            {c.email}
            <input className={input} type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <label className="flex flex-col gap-1.5 text-base">
            {c.password}
            <input
              className={input}
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          {error && (
            <p role="alert" className="rounded-md border border-red-400/50 bg-red-500/15 px-3 py-2 text-base text-red-100">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={busy || !email || !password}
            className="rounded-md bg-brand px-4 py-2.5 font-semibold hover:bg-brand-hover disabled:cursor-not-allowed disabled:opacity-50"
          >
            {busy ? c.working : c.submitIn}
          </button>
        </form>
      )}

      <Link href="/" className="w-fit text-base text-white/70 underline underline-offset-4 hover:text-white">
        {c.back}
      </Link>
    </main>
  );
}
