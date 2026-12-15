import type { Metadata } from 'next';
import Link from 'next/link';

import { DeleteMyData } from '@/components/DeleteMyData';

export const metadata: Metadata = {
  title: 'Privacy & your data · Sigil',
  description:
    'What Sigil reads, what it stores, how long it keeps it, and how to delete all of it.',
  alternates: { canonical: '/privacy' },
};

export default function PrivacyPage() {
  return (
    <main className="sg-shell py-10 sm:py-14">
      <header className="max-w-3xl">
        <h1 className="font-display text-4xl uppercase leading-none sm:text-5xl">
          Privacy &amp; your data
        </h1>
        <p className="mt-4 text-lg text-cream/90">
          Sigil reads public GitHub activity and turns it into a score. This page says exactly
          what that means in terms of data: what is read, what is stored, for how long, and how
          to make all of it go away.
        </p>
      </header>

      <div className="mt-12 grid gap-10 lg:grid-cols-[1fr_20rem] lg:items-start">
        <div className="flex flex-col gap-10">
          <section>
            <h2 className="font-display text-2xl uppercase">What Sigil reads</h2>
            <ul className="mt-3 max-w-prose list-disc space-y-2 pl-5 text-muted">
              <li>
                Your public GitHub profile: handle, display name, bio, avatar, company, location,
                follower and repository counts, and when the account was created.
              </li>
              <li>
                Your public activity: the contribution calendar, public repositories you own,
                pull requests, reviews, issues, discussions, stars, forks and sponsors.
              </li>
              <li>
                Nothing private. Sigil never reads the contents of your code, your private
                repositories, your email address or your notifications.
              </li>
              <li>
                If you sign in and explicitly grant the optional extra scope, Sigil additionally
                reads the <em>count</em> of your private contributions — a number, never the
                repositories or what is in them. You can decline, and the rest of the rating
                works unchanged.
              </li>
            </ul>
          </section>

          <section>
            <h2 className="font-display text-2xl uppercase">What Sigil stores</h2>
            <dl className="mt-3 flex flex-col gap-3">
              {[
                [
                  'Your profile',
                  'The public fields above, so a card can be drawn without hitting GitHub on every view.',
                ],
                [
                  'Score snapshots',
                  'One row each time your card is computed: the six stats, the rating, and the raw metrics behind them. These make the twelve-week trend possible.',
                ],
                [
                  'Match results',
                  'Who raced whom, when, and who won each sector.',
                ],
                [
                  'Points per weekly season, derived from the snapshots and matches above.',
                ],
                [
                  'If you sign in',
                  'Your GitHub user id and handle, a signed session cookie, your garage, and your API keys (hashed — the key itself is shown once and never stored).',
                ],
                [
                  'Request logs',
                  'Structured logs with the path, status and timing. IP addresses are used for rate limiting and are not kept in the database.',
                ],
              ].map(([term, detail]) => (
                <div key={term} className="sg-panel-flat p-4">
                  <dt className="font-display text-base text-cream">{term}</dt>
                  <dd className="mt-1 text-sm text-muted">{detail}</dd>
                </div>
              ))}
            </dl>
          </section>

          <section>
            <h2 className="font-display text-2xl uppercase">Cookies</h2>
            <p className="mt-3 max-w-prose text-muted">
              One cookie, and only after you sign in: a signed session token. There is no
              advertising, no analytics cookie and no third-party tracker on this site. The tour
              you can skip on the home page remembers itself in your browser’s local storage,
              which never leaves your device.
            </p>
          </section>

          <section>
            <h2 className="font-display text-2xl uppercase">Who else sees it</h2>
            <p className="mt-3 max-w-prose text-muted">
              Cards and ratings are public — that is the point of a
              leaderboard. Your garage and your API keys are private to your account. Sigil does
              not sell data and has no third-party data processors beyond its own hosting,
              database and cache.
            </p>
          </section>

          <section>
            <h2 className="font-display text-2xl uppercase">Removing a card you did not ask for</h2>
            <p className="mt-3 max-w-prose text-muted">
              Anyone can scout any public GitHub profile, so a card may exist for you before you
              have ever visited. If you want it gone, sign in with that GitHub account and use
              the button on this page; the profile, every snapshot and every match
              goes with it. If you cannot sign in, open an issue on the repository and it will
              be removed by hand.
            </p>
          </section>
        </div>

        <aside className="lg:sticky lg:top-24">
          <DeleteMyData />
          <p className="mt-4 text-xs text-muted">
            See also:{' '}
            <Link href="/methodology" className="sg-link">
              how the rating is computed
            </Link>{' '}
            and{' '}
            <Link href="/api-docs" className="sg-link">
              the public API
            </Link>
            .
          </p>
        </aside>
      </div>
    </main>
  );
}
