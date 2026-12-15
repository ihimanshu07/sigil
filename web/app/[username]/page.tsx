/**
 * The card page: /{username}
 *
 * Rendered on the server so the card, its data and its awards arrive in the
 * first response — READMEs and social cards link here, and a share target that
 * needs JavaScript before it shows anything is a bad share target. The tabs
 * themselves are a client island.
 */

import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';

import { CardDashboard } from '@/components/CardDashboard';
import { ScoutForm } from '@/components/ScoutForm';
import { SigilApiError, getAwards, getCard, getHistory, scout } from '@/lib/api';
import { DEFAULT_THEME_SLUG, loadThemes } from '@/lib/theme';
import type { AwardsResponse, Card, History } from '@/lib/types';

export const dynamic = 'force-dynamic';

const USERNAME_RE = /^[a-zA-Z0-9](?:[a-zA-Z0-9]|-(?=[a-zA-Z0-9])){0,38}$/;

type Params = { username: string };
type Search = { [key: string]: string | string[] | undefined };

function themeFrom(search: Search): string {
  const raw = search.livery ?? search.theme;
  const value = Array.isArray(raw) ? raw[0] : raw;
  return value ?? DEFAULT_THEME_SLUG;
}

/**
 * A card page is reachable in two ways: from a scout (the card exists) and from
 * someone typing a URL (it may not). Fetching the stored card first keeps the
 * common path off GitHub entirely; only a miss triggers a scout.
 */
async function fetchCard(login: string, theme: string): Promise<Card> {
  try {
    return await getCard(login, theme);
  } catch (error) {
    if (error instanceof SigilApiError && error.status === 404) {
      return await scout(login, { theme });
    }
    throw error;
  }
}

export async function generateMetadata({
  params,
}: {
  params: Promise<Params>;
}): Promise<Metadata> {
  const { username } = await params;
  if (!USERNAME_RE.test(username)) return { title: 'Unknown handle · Sigil' };

  let card: Card | null = null;
  try {
    card = await getCard(username);
  } catch {
    card = null;
  }

  if (!card) {
    return {
      title: `@${username} · Sigil`,
      description: `Rate @${username}'s GitHub profile out of 99 on Sigil.`,
    };
  }

  const title = `@${card.profile.login} — ${card.rating}/99 ${card.tier} · Sigil`;
  const description =
    `${card.profile.login} rates ${card.rating} out of 99 on Sigil: ` +
    `${card.tier} tier, ${card.archetype}. ` +
    `DRV ${card.stats.DRV} · GUN ${card.stats.GUN} · STL ${card.stats.STL} · ` +
    `HST ${card.stats.HST} · RPT ${card.stats.RPT} · CHA ${card.stats.CHA}.`;

  return {
    title,
    description,
    alternates: { canonical: `/${card.profile.login}` },
    openGraph: {
      title,
      description,
      url: `/${card.profile.login}`,
      type: 'profile',
    },
    twitter: { card: 'summary_large_image', title, description },
  };
}

export default async function CardPage({
  params,
  searchParams,
}: {
  params: Promise<Params>;
  searchParams: Promise<Search>;
}) {
  const { username } = await params;
  const search = await searchParams;

  if (!USERNAME_RE.test(username)) notFound();

  const themeSlug = themeFrom(search);

  let card: Card;
  try {
    card = await fetchCard(username, themeSlug);
  } catch (error) {
    return <ProfileProblem login={username} error={error} />;
  }

  // The card is what the page is for; the rest is decoration, so a failure in
  // either must not take the page down with it.
  const [history, awards, themes] = await Promise.all([
    getHistory(card.profile.login).catch((): History | null => null),
    getAwards(card.profile.login).catch((): AwardsResponse | null => null),
    loadThemes(),
  ]);

  const activeTheme =
    themes.find((t) => t.slug === themeSlug) ??
    themes.find((t) => t.slug === DEFAULT_THEME_SLUG) ??
    themes[0];

  return (
    <main className="sg-shell-wide py-8 sm:py-12">
      <nav aria-label="Breadcrumb" className="text-xs uppercase tracking-[0.18em] text-muted">
        <Link href="/" className="sg-link">
          <span aria-hidden="true">&larr;</span> Back to the grid
        </Link>
        <span aria-hidden="true" className="px-2">
          /
        </span>
        <span className="text-cream">@{card.profile.login}</span>
      </nav>

      <div className="mt-6">
        <CardDashboard
          card={card}
          history={history}
          awards={awards}
          themes={themes}
          initialTheme={activeTheme}
        />
      </div>
    </main>
  );
}

/**
 * Every failure mode the spec calls out, each with something the reader can
 * actually do next rather than a stack trace.
 */
function ProfileProblem({ login, error }: { login: string; error: unknown }) {
  const api = error instanceof SigilApiError ? error : null;
  const code = api?.code ?? 'unknown';

  const copy: Record<string, { title: string; body: string; action?: 'retry' | 'scout' }> = {
    profile_not_found: {
      title: 'No such handle on GitHub',
      body: `GitHub has no account called @${login}. Check the spelling — handles are exact, but not case-sensitive.`,
      action: 'scout',
    },
    profile_is_organization: {
      title: 'That is an organization',
      body: `@${login} is an organization, not a person. Sigil rates individual profiles; try a member's handle instead.`,
      action: 'scout',
    },
    profile_too_new: {
      title: 'Too new to rate',
      body: `@${login} joined GitHub very recently and has almost no public history yet. Sigil needs a little more to go on — come back in a few weeks.`,
    },
    bot_account: {
      title: 'That is a bot',
      body: `@${login} looks like an automated account. Sigil skips bots so they cannot flood the leaderboard.`,
      action: 'scout',
    },
    github_rate_limited: {
      title: 'GitHub is rate-limiting us',
      body: 'Sigil has hit its GitHub quota for the moment. Cards already scouted still work; this one will go through shortly.',
      action: 'retry',
    },
    github_unavailable: {
      title: 'GitHub is not answering',
      body: 'GitHub’s API is unreachable or erroring right now. Nothing is wrong with your handle — try again in a minute.',
      action: 'retry',
    },
    rate_limited: {
      title: 'Slow down a moment',
      body: 'You have made a lot of requests in a short time. Wait a few seconds and try again.',
      action: 'retry',
    },
    network_error: {
      title: 'Cannot reach Sigil',
      body: 'The API did not answer. If you are running Sigil locally, check that the api container is up.',
      action: 'retry',
    },
    invalid_username: {
      title: 'Not a GitHub handle',
      body: `"${login}" is not a valid GitHub username. Letters, numbers and single hyphens only.`,
      action: 'scout',
    },
  };

  const chosen = copy[code] ?? {
    title: 'Something went wrong',
    body: api?.message ?? 'Sigil could not build this card. Try again in a moment.',
    action: 'retry' as const,
  };

  return (
    <main className="sg-shell py-16">
      <div className="mx-auto max-w-xl text-center">
        <p className="sg-label">@{login}</p>
        <h1 className="mt-3 font-display text-4xl uppercase">{chosen.title}</h1>
        <p className="mt-3 text-muted">{chosen.body}</p>

        {chosen.action === 'scout' ? (
          <div className="mt-8 text-left">
            <ScoutForm />
          </div>
        ) : null}

        <div className="mt-8 flex flex-wrap justify-center gap-3">
          {chosen.action === 'retry' ? (
            <Link href={`/${login}`} className="sg-btn sg-btn-primary">
              Try again
            </Link>
          ) : null}
          <Link href="/" className="sg-btn sg-btn-ghost">
            Back to the start
          </Link>
          <Link href="/methodology" className="sg-btn sg-btn-quiet">
            How rating works
          </Link>
        </div>
      </div>
    </main>
  );
}
