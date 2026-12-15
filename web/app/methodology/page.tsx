/**
 * /methodology — the whole formula, in public.
 *
 * Everything here is read from the API rather than restated in the frontend,
 * so the page cannot drift from the engine that produced the numbers. If a
 * weight changes in config, this page changes with it.
 */

import type { Metadata } from 'next';
import Link from 'next/link';

import { MagnitudeBars } from '@/components/charts';
import { PUBLIC_API_URL, getMethodology, getStats } from '@/lib/api';
import { STAT_META } from '@/lib/stats';
import type { Methodology, SiteStats, StatCode } from '@/lib/types';

// Rendered per request, then cached. Prerendering at image-build time
// would bake in whatever the API said when the image was built — which, in
// a Docker build, is nothing at all.
export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  title: 'How the rating works · Sigil',
  description:
    'The full Sigil formula: six stats, their sub-metrics and weights, how percentiles are computed, ' +
    'the anti-gaming rules, and what the rating cannot see.',
  alternates: { canonical: '/methodology' },
};

export default async function MethodologyPage() {
  let method: Methodology;
  try {
    method = await getMethodology();
  } catch {
    return (
      <main className="sg-shell py-16">
        <h1 className="font-display text-4xl uppercase">How the rating works</h1>
        <p className="mt-4 max-w-prose text-muted">
          The API is not reachable right now, so this page cannot show you the live weights — and
          a methodology page with stale numbers would be worse than none. Try again shortly.
        </p>
      </main>
    );
  }

  const stats: SiteStats | null = await getStats().catch(() => null);

  return (
    <main className="sg-shell py-10 sm:py-14">
      <header className="max-w-3xl">
        <p className="sg-label">Engine {method.engine_version}</p>
        <h1 className="mt-3 font-display text-4xl uppercase leading-none sm:text-5xl">
          How the rating works
        </h1>
        <p className="mt-4 text-lg text-cream/90">
          Every number on a Sigil card comes from public GitHub activity run through the formula
          below. Nothing is hand-tuned per person, nothing is hidden, and the weights live in
          config rather than in code — so this page is generated from the same values the engine
          uses.
        </p>
      </header>

      <nav aria-label="On this page" className="mt-8 flex flex-wrap gap-2">
        {[
          ['the-rating', 'The rating'],
          ['the-six-stats', 'The six stats'],
          ['normalisation', 'Percentiles'],
          ['tiers', 'Tiers'],
          ['anti-gaming', 'Anti-gaming'],
          ['sources', 'Data sources'],
          ['limits', 'What it misses'],
          ['faq', 'FAQ'],
        ].map(([id, label]) => (
          <a key={id} href={`#${id}`} className="sg-chip hover:border-neon-pink/70">
            {label}
          </a>
        ))}
      </nav>

      {/* ------------------------------------------------------------------ */}
      <section id="the-rating" className="mt-14 scroll-mt-24">
        <h2 className="font-display text-3xl uppercase">The rating</h2>
        <p className="mt-3 max-w-prose text-muted">{method.overall.formula}</p>

        <div className="mt-5 grid gap-5 lg:grid-cols-2">
          <div className="sg-panel p-4">
            <h3 className="sg-label">Weight of each stat</h3>
            <div className="mt-4">
              <MagnitudeBars
                data={Object.entries(method.overall.weights).map(([code, weight]) => ({
                  label: code,
                  value: Math.round(weight * 1000) / 10,
                  display: `${Math.round(weight * 1000) / 10}%`,
                }))}
                max={Math.max(...Object.values(method.overall.weights)) * 100}
                unit="%"
              />
            </div>
            <p className="mt-4 text-xs text-muted">{method.overall.note}</p>
          </div>

          <div className="sg-panel p-4">
            <h3 className="sg-label">In plain arithmetic</h3>
            <pre className="mt-3 overflow-x-auto rounded-xl bg-ink-deep p-3 text-xs leading-relaxed text-cream/90">
{`rating = round(
${Object.entries(method.overall.weights)
  .map(([code, weight]) => `    ${code} × ${weight.toFixed(2)}`)
  .join('  +\n')}
)`}
            </pre>
            <p className="mt-3 text-xs text-muted">
              Each stat is itself {method.scale.min}–{method.scale.max}, so the rating is too.
              Weights are {method.overall.configurable ? 'read from config' : 'fixed'} and sum to 1.
            </p>
            {stats ? (
              <p className="mt-3 text-xs text-muted">
                Right now the mean rating across {stats.cards_rated.toLocaleString()} scored
                profiles is {Math.round(stats.mean_rating)}.
              </p>
            ) : null}
          </div>
        </div>
      </section>

      {/* ------------------------------------------------------------------ */}
      <section id="the-six-stats" className="mt-14 scroll-mt-24">
        <h2 className="font-display text-3xl uppercase">The six stats</h2>
        <p className="mt-3 max-w-prose text-muted">
          One module per stat. Each reads its own sub-metrics, converts every one to a percentile
          against the scored population, and combines them with the weights shown.
        </p>

        <div className="mt-6 flex flex-col gap-5">
          {method.stats.map((stat) => (
            <article key={stat.code} className="sg-panel p-5">
              <header className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
                <h3 className="font-display text-2xl">
                  <span className="text-neon-orange">{stat.code}</span>
                  <span className="ml-3 text-cream">{stat.name}</span>
                </h3>
                <p className="text-sm text-muted">{stat.tagline}</p>
                <p className="ml-auto text-xs text-muted">
                  {Math.round(stat.stat_weight * 100)}% of the rating
                </p>
              </header>

              <p className="mt-3 max-w-prose text-sm text-cream/90">{stat.description}</p>

              <div className="mt-4 grid gap-5 md:grid-cols-2">
                <div>
                  <h4 className="sg-label">What it reads</h4>
                  <ul className="mt-2 list-disc pl-5 text-sm text-muted">
                    {stat.measures.map((m) => (
                      <li key={m}>{m}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h4 className="sg-label">Weights inside the stat</h4>
                  <div className="mt-2">
                    <MagnitudeBars
                      data={Object.entries(stat.sub_metric_weights).map(([key, weight]) => ({
                        label: key.replace(/_/g, ' '),
                        value: Math.round(weight * 100),
                        display: `${Math.round(weight * 100)}%`,
                      }))}
                      max={100}
                      unit="%"
                    />
                  </div>
                </div>
              </div>
            </article>
          ))}
        </div>
      </section>

      {/* ------------------------------------------------------------------ */}
      <section id="normalisation" className="mt-14 scroll-mt-24">
        <h2 className="font-display text-3xl uppercase">Turning raw numbers into 0–99</h2>
        <dl className="mt-5 grid gap-4 md:grid-cols-2">
          {Object.entries(method.normalisation).map(([key, value]) => (
            <div key={key} className="sg-panel-flat p-4">
              <dt className="sg-label">{key.replace(/_/g, ' ')}</dt>
              <dd className="mt-2 text-sm text-cream/90">{value}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-4 max-w-prose text-sm text-muted">
          The short version: your raw number is compared against everybody Sigil has already
          scored, not against an absolute target. A percentile of 0.9 means nine in ten scored
          profiles are below you on that sub-metric. Heavy-tailed numbers — stars, followers,
          forks — are log-compressed first, so one famous repository cannot swamp the rest.
        </p>
      </section>

      {/* ------------------------------------------------------------------ */}
      <section id="tiers" className="mt-14 scroll-mt-24">
        <h2 className="font-display text-3xl uppercase">Tiers</h2>
        <div className="mt-5 overflow-x-auto">
          <table className="w-full min-w-[32rem] border-collapse text-left text-sm">
            <caption className="sr-only">Rating ranges for each tier</caption>
            <thead>
              <tr className="text-xs uppercase tracking-wider text-muted">
                <th scope="col" className="border-b border-neon-pink/20 py-2 pr-4 font-semibold">Stars</th>
                <th scope="col" className="border-b border-neon-pink/20 py-2 pr-4 font-semibold">Tier</th>
                <th scope="col" className="border-b border-neon-pink/20 py-2 pr-4 font-semibold">Rating</th>
                <th scope="col" className="border-b border-neon-pink/20 py-2 font-semibold">Meaning</th>
              </tr>
            </thead>
            <tbody>
              {method.tiers.map((tier) => (
                <tr key={tier.name}>
                  <td className="whitespace-nowrap border-b border-neon-pink/10 py-2.5 pr-4 text-neon-sun">
                    {'★'.repeat(tier.stars)}
                    <span className="text-muted">{'☆'.repeat(5 - tier.stars)}</span>
                    <span className="sr-only">{tier.stars} of 5</span>
                  </td>
                  <td className="border-b border-neon-pink/10 py-2.5 pr-4 font-display text-cream">
                    {tier.name}
                  </td>
                  <td className="whitespace-nowrap border-b border-neon-pink/10 py-2.5 pr-4 tabular-nums text-cream">
                    {tier.min_rating}–{tier.max_rating}
                  </td>
                  <td className="border-b border-neon-pink/10 py-2.5 text-muted">{tier.blurb}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* ------------------------------------------------------------------ */}
      <section id="anti-gaming" className="mt-14 scroll-mt-24">
        <h2 className="font-display text-3xl uppercase">What the engine refuses to count</h2>
        <p className="mt-3 max-w-prose text-muted">
          A rating you can inflate with a shell script is not a rating. These rules apply to every
          profile, including yours.
        </p>
        <ul className="mt-5 grid gap-3 md:grid-cols-2">
          {method.anti_gaming.map((rule) => (
            <li key={rule.rule} className="sg-panel-flat p-4">
              <p className="font-display text-base text-cream">{rule.rule}</p>
              <p className="mt-1.5 text-sm text-muted">{rule.detail}</p>
            </li>
          ))}
        </ul>
      </section>

      {/* ------------------------------------------------------------------ */}
      <section id="sources" className="mt-14 scroll-mt-24">
        <h2 className="font-display text-3xl uppercase">Where the data comes from</h2>
        <dl className="mt-5 flex flex-col gap-2">
          {method.data_sources.map((source) => (
            <div
              key={source.source}
              className="sg-panel-flat grid gap-1 p-3 sm:grid-cols-[14rem_1fr] sm:gap-4"
            >
              <dt className="font-display text-sm text-neon-orange">{source.source}</dt>
              <dd className="text-sm text-muted">{source.used_for}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-4 max-w-prose text-sm text-muted">
          Only public data is read by default. Signing in adds nothing to your score unless you
          explicitly grant the extra scope for private contribution counts, and you can revoke it
          or{' '}
          <Link href="/privacy" className="sg-link">
            delete your data
          </Link>{' '}
          at any time.
        </p>
      </section>

      {/* ------------------------------------------------------------------ */}
      <section id="limits" className="mt-14 scroll-mt-24">
        <h2 className="font-display text-3xl uppercase">What a rating cannot see</h2>
        <ul className="mt-5 max-w-prose list-disc space-y-2 pl-5 text-muted">
          {method.limits.map((limit) => (
            <li key={limit}>{limit}</li>
          ))}
        </ul>
      </section>

      {/* ------------------------------------------------------------------ */}
      <section id="faq" className="mt-14 scroll-mt-24">
        <h2 className="font-display text-3xl uppercase">Questions</h2>
        <div className="mt-5 flex flex-col gap-2">
          {method.faq.map((item) => (
            <details key={item.question} className="sg-panel-flat p-4">
              <summary className="cursor-pointer font-display text-base text-cream">
                {item.question}
              </summary>
              <p className="mt-2 max-w-prose text-sm text-muted">{item.answer}</p>
            </details>
          ))}
        </div>
      </section>

      <footer className="mt-14 border-t border-neon-pink/20 pt-6">
        <p className="max-w-prose text-sm text-muted">
          Want the numbers rather than the prose?{' '}
          <a href={`${PUBLIC_API_URL}/api/v1/methodology`} className="sg-link">
            The same content as JSON
          </a>
          , or read{' '}
          <Link href="/api-docs" className="sg-link">
            the API
          </Link>
          . Six stats:{' '}
          {(Object.keys(STAT_META) as StatCode[])
            .map((code) => `${code} ${STAT_META[code].name}`)
            .join(', ')}
          .
        </p>
      </footer>
    </main>
  );
}
