import { CoastBackdrop } from '@/components/CoastBackdrop';
import { SampleShowcase } from '@/components/SampleShowcase';
import { ScoutForm } from '@/components/ScoutForm';
import { getSamples } from '@/lib/api';
import { loadTheme } from '@/lib/theme';
import type { Card } from '@/lib/types';

// Same reason as the methodology page: the API is not reachable during a
// Docker image build, so this must not be prerendered.
export const dynamic = 'force-dynamic';

export default async function HomePage() {
  // The page must render even with the API down, so both reads degrade quietly.
  const [samples, theme] = await Promise.all([
    getSamples(10)
      .then((data) => data.samples)
      .catch(() => [] as Card[]),
    loadTheme(null),
  ]);

  return (
    <>
      {/* ----------------------------------------------------------------- */}
      {/* The whole page: the pitch and the input on the left, the deck on   */}
      {/* the right. One screen, nothing below it — anything else to say has */}
      {/* its own page, and the links to those are in the footer.            */}
      {/* ----------------------------------------------------------------- */}
      <section className="relative isolate flex flex-col justify-center pb-10 pt-10 sm:pt-14 lg:min-h-[calc(100svh-13rem)] lg:py-6">
        <CoastBackdrop />
        <div className="sg-shell relative">
        <div className="grid items-center gap-14 lg:grid-cols-[1fr_1fr] lg:gap-10">
          <div className="flex flex-col">
            <p className="sg-eyebrow">Player cards / Neon coast</p>

            <h1 className="mt-6 font-display text-[3.4rem] uppercase leading-[0.86] tracking-[-0.01em] sm:text-7xl lg:text-[5.4rem]">
              <span className="block text-cream">Race your</span>
              <span className="block bg-pink-orange bg-clip-text italic text-transparent sg-text-glow">
                GitHub
              </span>
            </h1>

            <p className="mt-6 max-w-md text-lg leading-snug text-muted">
              Get your rating out of 99, or
              <br className="hidden sm:inline" /> race a rival across six sectors.
            </p>

            <div className="mt-9 max-w-xl">
              <ScoutForm />
            </div>
          </div>

          <div className="flex justify-center lg:justify-end">
            <SampleShowcase samples={samples} theme={theme} />
          </div>
        </div>
        </div>
      </section>

    </>
  );
}
