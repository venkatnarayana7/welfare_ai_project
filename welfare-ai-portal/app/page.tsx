import { AccessibilityWidget } from "@/components/a11y/AccessibilityWidget";
import { Hero } from "@/components/home/Hero";
import { StatsBar } from "@/components/home/StatsBar";
import { TopBar } from "@/components/layout/TopBar";

/**
 * Home — three stacked bands that together fill one 1920 × 1000 view:
 *   utility bar 42px · hero (flex) · stats 178px
 */
export default function Home() {
  return (
    <div className="flex min-h-svh flex-col">
      <TopBar />
      <Hero />
      <StatsBar />
      <AccessibilityWidget />
    </div>
  );
}
