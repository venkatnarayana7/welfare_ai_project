import type { SVGProps } from "react";

/** Original brand mark: shield (trust / official sources) holding a chat bubble (conversational AI). */
export function LogoMark(props: SVGProps<SVGSVGElement>) {
  return (
    <svg
      viewBox="0 0 32 42"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      <path d="M16 1.5 29.5 6.5v14c0 10-6 17-13.5 20-7.5-3-13.5-10-13.5-20v-14Z" />
      <rect x="8.5" y="11" width="15" height="11" rx="3" />
      <path d="M12.5 22v4.2l4.2-4.2" />
      <path d="M12 15.2h8M12 18.4h5" />
    </svg>
  );
}

/** Small solid caret used by the language switcher (matches the reference's ▾). */
export function SolidCaret(props: SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 10 6" fill="currentColor" aria-hidden="true" {...props}>
      <path d="M0 0h10L5 6z" />
    </svg>
  );
}

/** Person-in-circle accessibility glyph drawn for the floating blue button. */
export function AccessibilityGlyph(props: SVGProps<SVGSVGElement>) {
  return (
    <svg
      viewBox="0 0 72 72"
      fill="none"
      stroke="#fff"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      <circle cx="36" cy="36" r="25.5" />
      <circle cx="36" cy="24.5" r="4.2" />
      <path d="M24 31.5c7 2.6 17 2.6 24 0" />
      <path d="M36 34v10M36 44l-6.5 10M36 44l6.5 10" />
    </svg>
  );
}
