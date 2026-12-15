/** /versus/{a} — one side chosen, pick the other. */

import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { PlayerCard } from '@/components/PlayerCard';
import { RivalPicker } from '@/components/RivalPicker';
import { SigilApiError, getCard, getSamples } from '@/lib/api';
import { DEFAULT_THEME_SLUG, loadThemes } from '@/lib/theme';
import type { Card } from '@/lib/types';

export const dynamic = 'force-dynamic';

const USERNAME_RE = /^[a-zA-Z0-9](?:[a-zA-Z0-9]|-(?=[a-zA-Z0-9])){0,38}$/;

export async function generateMetadata({
  params,
}: {
  params: Promise<{ a: string }>;
}): Promise<Metadata> {
  const { a } = await params;
  return {
    title: `Race @${a} · Sigil`,
    description: `Pick somebody to race against @${a} across six sectors of GitHub activity.`,
    alternates: { canonical: `/versus/${a}` },
  };
}

export default async function PickRivalPage({ params }: { params: Promise<{ a: string }> }) {
  const { a } = await params;
  if (!USERNAME_RE.test(a)) notFound();

  let card: Card | null = null;
  try {
    card = await getCard(a);
  } catch (error) {
    if (!(error instanceof SigilApiError)) throw error;
    card = null;
  }

  const [samples, themes] = await Promise.all([
    getSamples(7).catch(() => ({ samples: [] as Card[], count: 0 })),
    loadThemes(),
  ]);
  const theme = themes.find((t) => t.slug === DEFAULT_THEME_SLUG) ?? themes[0]!;

  const suggestions = samples.samples
    .filter((s) => s.profile.login.toLowerCase() !== a.toLowerCase())
    .slice(0, 6);

  return (
    <main className="sg-shell py-10 sm:py-14">
      <div className="grid gap-10 lg:grid-cols-[minmax(0,20rem)_1fr] lg:items-start">
        <div className="mx-auto w-full max-w-[300px] lg:mx-0">
          {card ? (
            <PlayerCard card={card} theme={theme} width={300} priority />
          ) : (
            <div className="sg-panel p-6 text-center">
              <p className="font-display text-xl text-cream">@{a}</p>
              <p className="mt-2 text-sm text-muted">
                No card yet — one will be scouted when the race starts.
              </p>
            </div>
          )}
        </div>

        <div>
          <h1 className="font-display text-4xl uppercase leading-none sm:text-5xl">
            Who races @{a}?
          </h1>
          <p className="mt-3 max-w-prose text-muted">
            Six sectors, one per stat. Win more sectors than your rival and the race is yours; if
            the sectors finish level, the higher overall rating takes it.
          </p>

          <div className="mt-7 max-w-md">
            <RivalPicker opponent={a} />
          </div>

          {suggestions.length ? (
            <div className="mt-9">
              <h2 className="sg-label">Or take on one of these</h2>
              <ul className="mt-3 flex flex-wrap gap-2">
                {suggestions.map((s) => (
                  <li key={s.profile.login}>
                    <Link
                      href={`/versus/${a}/${s.profile.login}`}
                      className="sg-chip hover:border-neon-pink/70"
                    >
                      @{s.profile.login}
                      <span className="ml-2 text-neon-sun">{s.rating}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      </div>
    </main>
  );
}
