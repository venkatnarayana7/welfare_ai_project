import type { Metadata } from "next";
import localFont from "next/font/local";
import { LanguageProvider } from "@/components/layout/LanguageProvider";
import "./globals.css";

// Self-hosted (OFL) so the build never depends on Google Fonts at build time.
const openSans = localFont({
  src: "./fonts/open-sans-latin-wght-normal.woff2",
  variable: "--font-open-sans",
  weight: "300 800",
  display: "swap",
});

// Telugu glyphs for the language selector label.
const notoTelugu = localFont({
  src: "./fonts/noto-sans-telugu-telugu-wght-normal.woff2",
  variable: "--font-noto-telugu",
  weight: "100 900",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Welfare AI Framework — Personalized Welfare Scheme Recommendation",
  description:
    "A Retrieval-Augmented Multilingual Conversational AI Framework for Personalized Welfare Scheme Recommendation and Citizen-Centric Public Service Delivery.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${openSans.variable} ${notoTelugu.variable} antialiased`}
    >
      <body className="min-h-svh">
        <LanguageProvider>{children}</LanguageProvider>
      </body>
    </html>
  );
}
