import { HeaderActions } from "./HeaderActions";
import { Logo } from "./Logo";
import { PrimaryNav } from "./PrimaryNav";

/**
 * Floats over the hero, 24px (1920 canvas) below the utility bar.
 * lg+: logo @ x=84, pill centred, actions ending 102px from the right edge.
 */
export function SiteHeader() {
  return (
    <header className="absolute inset-x-0 top-0 z-30 flex items-center justify-between gap-2 px-4 pt-4 lg:top-[1.5rem] lg:block lg:h-[3.75rem] lg:px-0 lg:pt-0">
      <Logo className="lg:absolute lg:left-[5.25rem] lg:top-1/2 lg:-translate-y-1/2" />
      <PrimaryNav />
      <HeaderActions className="ml-auto lg:absolute lg:right-[5.875rem] lg:top-1/2 lg:ml-0 lg:-translate-y-1/2" />
    </header>
  );
}
