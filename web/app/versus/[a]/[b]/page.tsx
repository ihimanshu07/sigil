/**
 * /versus/{a}/{b} — the head-to-head race.
 *
 * The result is computed on the server (so the page is shareable and indexable
 * and the outcome cannot be faked in the client), then handed to a client
 * island that reveals the six sectors one at a time.
 */

import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { VersusBoard } from '@/components/VersusBoard';
import { SigilApiError, getVersus } from '@/lib/api';
import { DEFAULT_THEME_SLUG, loadThemes } from '@/lib/theme';
import type { VersusResult } from '@/lib/types';

export const dynamic = 'force-dynamic';

const USERNAME_RE = /^[a-zA-Z0-9](?:[a-zA-Z0-9]|-(?=[a-zA-Z0-9])){0,38}$/;

type Params = { a: string; b: string };

export async function generateMetadata({
  params,
}: {
  params: Promise<Params>;
}): Promise<Metadata> {
  const { a, b } = await params;
  if (!USERNAME_RE.test(a) || !USERNAME_RE.test(b)) return { title: 'Head to head · Sigil' };

  let result: VersusResult | null = null;
  try {
    result = await getVersus(a, b);
  } catch {
    result = null;
  }

  const title = result
    ? `@${result.a.profile.login} ${result.sectors_a}–${result.sectors_b} @${result.b.profile.login} · Sigil`
    : `@${a} vs @${b} · Sigil`;
  const description = result
    ? `${result.winner ? `@${result.winner} takes it` : 'Dead heat'} across six sectors — ` +
      `${result.a.rating} against ${result.b.rating} overall.`
    : `Race @${a} against @${b} across six sectors of GitHub activity.`;

  return {
    title,
    description,
    alternates: { canonical: `/versus/${a}/${b}` },
    openGraph: {
      title,
      description,
      url: `/versus/${a}/${b}`,
      images: [{ url: `/versus/${a}/${b}/og`, width: 1200, height: 630 }],
    },
    twitter: { card: 'summary_large_image', title, description },
  };
}

export default async function VersusPage({
  params,
  searchParams,
}: {
  params: Promise<Params>;
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const { a, b } = await params;
  const search = await searchParams;

  if (!USERNAME_RE.test(a) || !USERNAME_RE.test(b)) notFound();
  if (a.toLowerCase() === b.toLowerCase()) {
    return (
      <main className="sg-shell py-20 text-center">
        <h1 className="font-display text-4xl uppercase">A profile cannot race itself</h1>
        <p className="mt-3 text-muted">Pick a different rival.</p>
        <Link href={`/versus/${a}`} className="sg-btn sg-btn-primary mt-7">
          Choose a rival
        </Link>
      </main>
    );
  }

  let result: VersusResult;
  try {
    result = await getVersus(a, b);
  } catch (error) {
    const api = error instanceof SigilApiError ? error : null;
    return (
      <main className="sg-shell py-20 text-center">
        <h1 className="font-display text-4xl uppercase">The race could not start</h1>
        <p className="mx-auto mt-3 max-w-md text-muted">
          {api?.message ?? 'Sigil could not build this race. Try again in a moment.'}
        </p>
        <div className="mt-7 flex flex-wrap justify-center gap-3">
          <Link href={`/versus/${a}/${b}`} className="sg-btn sg-btn-primary">
            Try again
          </Link>
          <Link href={`/${a}`} className="sg-btn sg-btn-ghost">
            @{a}’s card
          </Link>
          <Link href={`/${b}`} className="sg-btn sg-btn-ghost">
            @{b}’s card
          </Link>
        </div>
      </main>
    );
  }

  const themes = await loadThemes();
  const theme =
    themes.find((t) => t.slug === DEFAULT_THEME_SLUG) ?? themes[0]!;

  const roomParam = Array.isArray(search.room) ? search.room[0] : search.room;
  const room = roomParam && /^[A-Za-z0-9_-]{4,12}$/.test(roomParam) ? roomParam.toUpperCase() : null;

  return <VersusBoard result={result} theme={theme} initialRoom={room} />;
}
