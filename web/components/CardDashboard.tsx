'use client';

/**
 * The card page body: a three-column dashboard.
 *
 * The card itself is the one fixed object on the page, so it sits in a sticky
 * left rail and never scrolls away from the actions that act on it. The middle
 * column reads top to bottom as an argument — who this is, what the rating is,
 * what earned it, then the evidence behind each number. The right rail holds
 * the at-a-glance summaries (per-stat form, trophies, traits) that people scan
 * rather than read.
 */

import Link from 'next/link';
import type { CSSProperties } from 'react';
import { useState } from 'react';

import { AWARD_TIER_COLOUR, AwardIcon } from '@/components/AwardIcon';
import { CardActions } from '@/components/CardActions';
import { Cruiser } from '@/components/Cruiser';
import {
  DataTable,
  MagnitudeBars,
  StatRadar,
  StatSparkline,
  TrendChart,
} from '@/components/charts';
import { PlayerCard } from '@/components/PlayerCard';
import { compactNumber, ordinal, percentileLabel, relativeTime, signed } from '@/lib/format';
import { STAT_META, STAT_ORDER } from '@/lib/stats';
import type { AwardsResponse, Card, History, Theme } from '@/lib/types';

const TABS = ['RATINGS', 'TRENDS', 'BREAKDOWN', 'AWARDS'] as const;
type Tab = (typeof TABS)[number];

export function CardDashboard({
  card,
  history,
  awards,
  themes,
  initialTheme,
}: {
  card: Card;
  history: History | null;
  awards: AwardsResponse | null;
  themes: Theme[];
  initialTheme: Theme;
}) {
  const [tab, setTab] = useState<Tab>('RATINGS');
  const [themeSlug, setThemeSlug] = useState(initialTheme.slug);
  const theme = themes.find((t) => t.slug === themeSlug) ?? initialTheme;

  return (
    // `--sg-series` is the single-series chart hue. Setting it here means
    // switching livery repaints every chart below without a prop threaded
    // through each one. The head-to-head chart keeps its own validated pair.
    <div
      className="grid gap-8 lg:grid-cols-[320px_minmax(0,1fr)] lg:items-start xl:grid-cols-[340px_minmax(0,1fr)_minmax(240px,300px)]"
      style={{ '--sg-series': theme.palette.accent } as CSSProperties}
    >
      <aside className="mx-auto w-full max-w-[380px] lg:sticky lg:top-6 lg:mx-0 lg:max-w-none">
        <PlayerCard card={card} theme={theme} width={320} priority className="animate-fade-up" />
        <div className="mt-5">
          <CardActions
            card={card}
            themes={themes}
            activeTheme={theme}
            onThemeChange={setThemeSlug}
          />
          <Link
            href={`/versus/${card.profile.login}`}
            className="sg-btn sg-btn-ghost mt-3 w-full justify-center border-neon-pink/40 py-3 font-display uppercase tracking-[0.12em]"
          >
            Race a rival <span aria-hidden="true" className="ml-2 text-muted">vs</span>
          </Link>
        </div>
        {/* The server and the browser can land on different sides of a minute
            boundary, which React reports as a hydration mismatch; the browser's
            answer is the right one, so let it win quietly. */}
        <p className="mt-4 text-[0.65rem] uppercase leading-relaxed tracking-[0.14em] text-muted/80">
          Scored from public GitHub activity ·{' '}
          <time dateTime={card.computed_at} suppressHydrationWarning>
            {relativeTime(card.computed_at)}
          </time>{' '}
          · engine {card.engine_version}
        </p>
      </aside>

      <div className="flex min-w-0 flex-col gap-9">
        <IdentityHeader card={card} theme={theme} />
        <WhyPanel card={card} />
        <ActivityPanel card={card} history={history} />

        <section>
          <div className="mb-3 flex items-baseline justify-between gap-3">
            <h2 className="sg-label flex items-center gap-2">
              <span aria-hidden="true" className="inline-block h-px w-4 bg-neon-orange" />
              Card data
            </h2>
            <a
              href={card.profile.github_url}
              className="text-[0.62rem] uppercase tracking-[0.14em] text-muted hover:text-cream"
              rel="noreferrer noopener"
              target="_blank"
            >
              GitHub
            </a>
          </div>
          <div role="tablist" aria-label="Card data" className="flex flex-wrap border-b border-neon-pink/20">
            {TABS.map((name) => (
              <button
                key={name}
                role="tab"
                type="button"
                id={`tab-${name}`}
                aria-selected={tab === name}
                aria-controls={`panel-${name}`}
                className="sg-tab"
                onClick={() => setTab(name)}
              >
                {name}
              </button>
            ))}
          </div>
          <div
            id={`panel-${tab}`}
            role="tabpanel"
            aria-labelledby={`tab-${tab}`}
            className="pt-7"
          >
            {tab === 'RATINGS' ? <RatingsPanel card={card} /> : null}
            {tab === 'TRENDS' ? <TrendsPanel card={card} history={history} /> : null}
            {tab === 'BREAKDOWN' ? <BreakdownPanel card={card} /> : null}
            {tab === 'AWARDS' ? <AwardsPanel awards={awards} login={card.profile.login} /> : null}
          </div>
        </section>
      </div>

      <aside className="flex min-w-0 flex-col gap-8">
        <FormTable card={card} />
        <TrophyCabinet awards={awards} onOpen={() => setTab('AWARDS')} />
        <ProfileFacts card={card} />
        <Traits card={card} />
      </aside>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Identity
// ---------------------------------------------------------------------------

function IdentityHeader({ card, theme }: { card: Card; theme: Theme }) {
  const rank = card.rank?.position ? `#${card.rank.position}` : 'Unranked';
  const crew = card.languages?.top ? `${card.languages.top} crew` : 'Mixed stack';

  return (
    <header className="relative overflow-hidden">
      <div className="relative flex flex-wrap items-start gap-5">
        <div className="shrink-0 rounded-2xl border border-neon-pink/30 bg-ink/70 px-5 py-3 text-center">
          <p className="font-mono text-[0.55rem] uppercase tracking-[0.18em] text-muted">RTG</p>
          <p className="font-mono text-[3.4rem] font-bold leading-none text-cream">{card.rating}</p>
          <p className="mt-1 font-mono text-[0.58rem] uppercase tracking-[0.16em] text-neon-sun">
            {card.tier}
          </p>
        </div>
        <div className="min-w-0 flex-1">
          <p className="font-mono text-[0.7rem] uppercase tracking-[0.14em] text-muted">
            {rank}
            <span aria-hidden="true" className="px-2">
              ·
            </span>
            {crew}
            <span aria-hidden="true" className="px-2">
              ·
            </span>
            <a
              href={card.profile.github_url}
              className="sg-link"
              rel="noreferrer noopener"
              target="_blank"
            >
              @{card.profile.login}
            </a>
          </p>
          <h1 className="mt-1.5 font-display text-[3.1rem] font-bold uppercase leading-[0.84] tracking-[0.01em] text-cream sm:text-[4.1rem]">
            {card.profile.name ?? card.profile.login}
          </h1>
          <p className="mt-3 flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm leading-relaxed">
            <span className="font-display text-base text-neon-orange">{card.archetype}</span>
            <span aria-hidden="true" className="h-3 w-px bg-neon-pink/30" />
            <span className="font-mono text-[0.68rem] uppercase tracking-[0.14em] text-cream/80">
              {card.tier}
            </span>
            <span className="text-muted">{card.archetype_blurb}</span>
          </p>
          {card.profile.bio ? (
            <p className="mt-2 max-w-prose text-sm text-cream/75">{card.profile.bio}</p>
          ) : null}
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {card.profile.location ? <span className="sg-chip">{card.profile.location}</span> : null}
            {card.profile.organization ? (
              <span className="sg-chip">{card.profile.organization}</span>
            ) : null}
          </div>
          {card.refreshing ? (
            <p className="mt-4 sg-panel-flat p-3 text-sm text-muted">
              Showing the cached card while a fresh scout runs in the background. Reload in a
              moment for the new numbers.
            </p>
          ) : null}
        </div>

        {/* The cruiser wears the active livery. Decoration, so it is the first
            thing to go when the column gets narrow. */}
        <Cruiser
          paint={theme.palette.accent}
          trim={theme.palette.accentWarm}
          glass={theme.palette.bg}
          className="hidden w-[13rem] shrink-0 self-start opacity-80 xl:block"
        />
      </div>
    </header>
  );
}

/** The one-line answer to "why that number?", open by default on no page. */
function WhyPanel({ card }: { card: Card }) {
  const ranked = STAT_ORDER.map((code) => ({
    code,
    name: STAT_META[code].name,
    score: card.stats[code] ?? 0,
    weight: card.weights?.[code] ?? 0,
  })).sort((a, b) => b.score * b.weight - a.score * a.weight);

  const penalties = (card.penalties as { reasons?: string[] } | undefined)?.reasons ?? [];

  return (
    <details className="group border-y border-neon-pink/15 py-3">
      <summary className="cursor-pointer list-none text-sm text-neon-orange hover:text-cream">
        <span aria-hidden="true" className="inline-block transition-transform group-open:rotate-90">
          ▸
        </span>{' '}
        What earned this rating?
      </summary>
      <div className="mt-4 grid gap-5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div>
          <p className="sg-label">Pulling the hardest</p>
          <ul className="mt-2 flex flex-col gap-2 text-sm">
            {ranked.slice(0, 3).map((s) => (
              <li key={s.code} className="flex items-baseline justify-between gap-3">
                <span className="text-cream">
                  <span className="font-display text-neon-orange">{s.code}</span> {s.name}
                </span>
                <span className="shrink-0 tabular-nums text-muted">
                  {s.score} × {Math.round(s.weight * 100)}%
                </span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="sg-label">Holding it back</p>
          {ranked.slice(-2).length ? (
            <ul className="mt-2 flex flex-col gap-2 text-sm">
              {ranked.slice(-2).map((s) => (
                <li key={s.code} className="flex items-baseline justify-between gap-3">
                  <span className="text-cream">
                    <span className="font-display text-neon-orange">{s.code}</span> {s.name}
                  </span>
                  <span className="shrink-0 tabular-nums text-muted">
                    {s.score} × {Math.round(s.weight * 100)}%
                  </span>
                </li>
              ))}
            </ul>
          ) : null}
          {penalties.length ? (
            <ul className="mt-3 list-disc pl-5 text-xs text-neon-orange/90">
              {penalties.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          ) : null}
        </div>
      </div>
      <p className="mt-4 text-xs text-muted">
        The rating is the weighted average of the six stats, each one ranked against everybody
        Sigil has scored.{' '}
        <Link href="/methodology" className="sg-link">
          Read the whole formula
        </Link>
        .
      </p>
    </details>
  );
}

// ---------------------------------------------------------------------------
// Activity
// ---------------------------------------------------------------------------

function num(card: Card, key: string): number {
  const value = card.raw_metrics?.[key];
  return typeof value === 'number' ? value : 0;
}

/** Counts are whole things, whatever the averaging upstream left behind. */
function count(card: Card, key: string): string {
  return compactNumber(Math.round(num(card, key)));
}

interface YearRow {
  year: number;
  total: number;
  commits: number;
  pull_requests: number;
  reviews: number;
  issues: number;
  private: number;
}

/** What the bars count. "All activity" is every contribution type together. */
const ACTIVITY: { key: keyof YearRow; label: string }[] = [
  { key: 'total', label: 'All activity' },
  { key: 'commits', label: 'Commits' },
  { key: 'pull_requests', label: 'Pull requests' },
  { key: 'reviews', label: 'Reviews' },
  { key: 'issues', label: 'Issues' },
  { key: 'private', label: 'Private' },
];

/**
 * Season history: contributions per calendar year.
 *
 * Bars rather than a line, because these are counts for discrete years, not a
 * continuous series. The plot sits in its own ruled field so a short bar still
 * has something to be short against, and every number here is set in the mono
 * face — these are readings, not prose.
 */
function ActivityPanel({ card, history }: { card: Card; history: History | null }) {
  const years = (card.raw_metrics?.contributions_by_year as YearRow[] | undefined) ?? [];
  const [selected, setSelected] = useState<number | null>(null);
  const [metric, setMetric] = useState<keyof YearRow>('total');

  const current = years.length
    ? (years.find((y) => y.year === selected) ?? years[years.length - 1])
    : null;
  const index = current ? years.findIndex((y) => y.year === current.year) : -1;
  const valueOf = (y: YearRow) => Number(y[metric] ?? 0);
  const peak = years.reduce<YearRow | null>(
    (best, y) => (!best || valueOf(y) > valueOf(best) ? y : best),
    null,
  );
  const max = Math.max(1, ...years.map(valueOf));
  const thisYear = new Date().getUTCFullYear();
  const metricLabel = ACTIVITY.find((a) => a.key === metric)?.label ?? 'All activity';

  const totals: [string, number][] = current
    ? [
        ['Commits', current.commits],
        ['Pull requests', current.pull_requests],
        ['Reviews', current.reviews],
        ['Issues', current.issues],
        ['Private', current.private],
      ]
    : [];

  if (!years.length) {
    return (
      <section className="sg-panel p-5">
        <h2 className="text-2xl font-bold text-cream">Season history</h2>
        <p className="mt-1 text-sm text-muted">
          {history && history.points.length > 1
            ? `${signed(history.rating_change)} over the last ${history.points.length} snapshots`
            : 'Year-by-year contributions appear after the next scout.'}
        </p>
        <div className="mt-4">
          <TrendChart
            points={(history?.points ?? []).map((pt) => ({
              label: `W${pt.iso_week}`,
              value: pt.rating,
            }))}
            title="Overall rating"
            minSpan={20}
            clamp={[0, 99]}
            caption="The axis fits the data with a 20-point floor, so a small move stays a small move. Values run 0–99."
          />
        </div>
      </section>
    );
  }

  return (
    <section className="sg-panel p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 className="text-2xl font-bold text-cream">Season history</h2>
        <label className="flex items-center gap-2">
          <span className="sr-only">Activity type</span>
          <select
            value={metric}
            onChange={(event) => setMetric(event.target.value as keyof YearRow)}
            className="rounded-lg border border-neon-pink/25 bg-ink/70 px-3 py-1.5 text-sm text-cream outline-none focus:border-neon-orange"
          >
            {ACTIVITY.map((a) => (
              <option key={a.key} value={a.key}>
                {a.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="mt-4 flex items-start justify-between gap-4">
        <div className="flex items-center gap-2">
          <button
            type="button"
            className="px-1 text-xl leading-none text-muted hover:text-cream disabled:opacity-30"
            disabled={index <= 0}
            aria-label="Previous year"
            onClick={() => setSelected(years[index - 1]?.year ?? null)}
          >
            <span aria-hidden="true">&#8249;</span>
          </button>
          <span className="font-mono text-2xl tabular-nums text-cream">{current?.year}</span>
          <button
            type="button"
            className="px-1 text-xl leading-none text-muted hover:text-cream disabled:opacity-30"
            disabled={index < 0 || index >= years.length - 1}
            aria-label="Next year"
            onClick={() => setSelected(years[index + 1]?.year ?? null)}
          >
            <span aria-hidden="true">&#8250;</span>
          </button>
        </div>
        <div className="text-right">
          <p className="font-mono text-xs text-muted">@{card.profile.login}</p>
          <p className="font-mono text-3xl leading-none text-neon-sun">
            {current ? compactNumber(valueOf(current)) : '0'}
          </p>
        </div>
      </div>

      {/* the plot: a ruled field, one column per year */}
      <div className="relative mt-4 h-44 border-b border-neon-pink/20">
        <div aria-hidden="true" className="absolute inset-0 flex flex-col justify-between">
          {[0, 1, 2, 3].map((i) => (
            <span key={i} className="block h-px w-full bg-neon-pink/10" />
          ))}
        </div>
        <ul className="relative flex h-full items-end gap-px">
          {years.map((y) => {
            const active = y.year === current?.year;
            const value = valueOf(y);
            return (
              <li key={y.year} className="h-full flex-1">
                <button
                  type="button"
                  onClick={() => setSelected(y.year)}
                  aria-pressed={active}
                  title={`${y.year}: ${value} ${metricLabel.toLowerCase()}`}
                  className={`flex h-full w-full flex-col justify-end px-[12%] transition-colors ${
                    active ? 'bg-neon-pink/[0.07]' : 'hover:bg-neon-pink/[0.04]'
                  }`}
                >
                  <span
                    className="block w-full transition-all"
                    style={{
                      height: `${value === 0 ? 0 : Math.max(2, (value / max) * 100)}%`,
                      backgroundColor: 'var(--sg-series, #ff3d8b)',
                      // Unselected years stay readable but recede, so the
                      // chosen year is the one the eye lands on.
                      opacity: active ? 1 : 0.32,
                    }}
                  />
                </button>
              </li>
            );
          })}
        </ul>
      </div>
      <ul className="flex gap-px" aria-hidden="true">
        {years.map((y) => (
          <li key={y.year} className="flex-1 pt-2 text-center">
            <span
              className={`font-mono text-xs tabular-nums ${
                y.year === current?.year
                  ? 'text-cream underline decoration-neon-sun underline-offset-4'
                  : 'text-muted'
              }`}
            >
              {String(y.year).slice(2)}
            </span>
          </li>
        ))}
      </ul>

      <DataTable
        caption="Contributions by year"
        columns={['Year', 'Total', 'Commits', 'Pull requests', 'Reviews', 'Issues', 'Private']}
        rows={years.map((y) => [
          y.year,
          y.total,
          y.commits,
          y.pull_requests,
          y.reviews,
          y.issues,
          y.private,
        ])}
      />

      <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-3 border-t border-neon-pink/15 pt-4 sm:grid-cols-5">
        {totals.map(([label, value]) => (
          <div key={label}>
            <dt className="text-[0.62rem] uppercase tracking-[0.14em] text-muted">{label}</dt>
            <dd className="mt-0.5 font-mono text-xl tabular-nums text-neon-sun">
              {compactNumber(value)}
            </dd>
          </div>
        ))}
      </dl>

      <p className="mt-3 text-xs text-muted">
        {peak
          ? `Highest ${metricLabel.toLowerCase()} count: ${compactNumber(valueOf(peak))} in ${peak.year}.`
          : ''}{' '}
        {current?.year === thisYear ? `${thisYear} is year to date.` : ''}{' '}
        {current && current.private > 0
          ? 'Private contributions are counted only as a total, never itemised.'
          : ''}
      </p>
    </section>
  );
}

// ---------------------------------------------------------------------------
// RATINGS
// ---------------------------------------------------------------------------

function RatingsPanel({ card }: { card: Card }) {
  const populationStats = card.population_percentiles?.stats ?? {};

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,260px)_minmax(0,1fr)] lg:items-start">
      <div>
        <StatRadar
          data={STAT_ORDER.map((code) => ({
            code,
            label: STAT_META[code].name,
            value: card.stats[code] ?? 0,
          }))}
          caption="The six stats, each out of 99"
        />
      </div>
      <ul className="flex flex-col gap-3.5">
        {STAT_ORDER.map((code) => {
          const value = card.stats[code] ?? 0;
          const pct = populationStats[code];
          return (
            <li key={code}>
              <div className="flex items-baseline justify-between gap-3">
                <span className="text-sm text-cream">
                  <span className="font-display text-neon-orange">{code}</span>{' '}
                  <span className="text-muted">·</span> {STAT_META[code].name}
                </span>
                <span className="shrink-0 font-display text-lg tabular-nums text-cream">
                  {value}
                </span>
              </div>
              <div className="sg-meter mt-1.5">
                <span style={{ width: `${Math.round((value / 99) * 100)}%` }} />
              </div>
              <p className="mt-1 text-xs text-muted">
                {STAT_META[code].tagline}
                {pct !== null && pct !== undefined ? ` · ${percentileLabel(pct)}` : ''}
              </p>
            </li>
          );
        })}
        <li className="border-t border-neon-pink/15 pt-3 text-xs text-muted">
          Overall {card.rating} is the weighted average:{' '}
          {STAT_ORDER.map(
            (code) => `${code} ${Math.round((card.weights?.[code] ?? 0) * 100)}%`,
          ).join(' · ')}
          .
        </li>
      </ul>
    </div>
  );
}

// ---------------------------------------------------------------------------
// TRENDS
// ---------------------------------------------------------------------------

function TrendsPanel({ card, history }: { card: Card; history: History | null }) {
  return (
    <div className="flex flex-col gap-8">
      <section>
        <h2 className="font-display text-2xl">Twelve-week trend per stat</h2>
        <p className="mt-1 text-sm text-muted">
          Each stat on its own axis. Separate charts rather than six lines on one, so a small
          change in one stat is still legible.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {STAT_ORDER.map((code) => (
            <StatSparkline
              key={code}
              code={code}
              label={STAT_META[code].name}
              values={(history?.points ?? []).map((p) => p.stats[code] ?? 0)}
              current={card.stats[code] ?? 0}
              change={history?.stat_changes?.[code] ?? 0}
            />
          ))}
        </div>
      </section>

      <section className="sg-panel p-5">
        <h2 className="font-display text-xl">Percentile by stat</h2>
        <p className="mt-1 text-xs text-muted">
          Against all {compactNumber(card.population_percentiles?.population ?? 0)} scored
          profiles.
        </p>
        <div className="mt-4">
          <MagnitudeBars
            data={STAT_ORDER.map((code) => ({
              label: code,
              value: Math.round((card.population_percentiles?.stats?.[code] ?? 0) * 100),
              display: `${Math.round((card.population_percentiles?.stats?.[code] ?? 0) * 100)}`,
            }))}
            max={100}
            unit="%"
          />
        </div>
        {card.population_percentiles?.note ? (
          <p className="mt-3 text-xs text-muted">{card.population_percentiles.note}</p>
        ) : null}
      </section>
    </div>
  );
}

// ---------------------------------------------------------------------------
// BREAKDOWN
// ---------------------------------------------------------------------------

function BreakdownPanel({ card }: { card: Card }) {
  const populationStats = card.population_percentiles?.stats ?? {};
  const languages = Object.entries(card.languages?.share ?? {})
    .slice(0, 8)
    .map(([label, value]) => ({ label, value, display: `${value.toFixed(1)}%` }));

  return (
    <div className="flex flex-col gap-8">
      <section>
        <h2 className="font-display text-2xl">How each stat was calculated</h2>
        <p className="mt-1 text-sm text-muted">
          Every sub-metric, its raw value, its weight within the stat, and where it places against
          everybody Sigil has scored.
        </p>
        <div className="mt-4 flex flex-col gap-4">
          {STAT_ORDER.map((code) => {
            const detail = card.stat_details?.[code];
            if (!detail) return null;
            return (
              <article key={code} className="sg-panel p-4">
                <header className="flex flex-wrap items-baseline justify-between gap-3">
                  <h3 className="font-display text-xl">
                    <span className="text-neon-orange">{code}</span>
                    <span className="ml-2 text-cream">{STAT_META[code].name}</span>
                    <span className="ml-3 text-cream">{detail.score}</span>
                    <span className="ml-1 text-sm text-muted">/ 99</span>
                  </h3>
                  <p className="text-xs text-muted">
                    Weight in rating: {Math.round((card.weights?.[code] ?? 0) * 100)}% ·{' '}
                    {populationStats[code] !== null && populationStats[code] !== undefined
                      ? percentileLabel(populationStats[code])
                      : 'percentile pending'}
                  </p>
                </header>

                <p className="mt-2 text-sm text-cream/90">{detail.explanation}</p>

                <div className="mt-4 overflow-x-auto">
                  <table className="w-full border-collapse text-left text-sm">
                    <caption className="sr-only">Sub-metrics for {code}</caption>
                    <thead>
                      <tr className="text-xs uppercase tracking-wider text-muted">
                        <th scope="col" className="border-b border-neon-pink/20 py-1.5 pr-3 font-semibold">
                          Sub-metric
                        </th>
                        <th scope="col" className="border-b border-neon-pink/20 py-1.5 pr-3 font-semibold">
                          Value
                        </th>
                        <th scope="col" className="border-b border-neon-pink/20 py-1.5 pr-3 font-semibold">
                          Percentile
                        </th>
                        <th scope="col" className="border-b border-neon-pink/20 py-1.5 font-semibold">
                          Weight
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {detail.sub_metrics.map((sub) => (
                        <tr key={sub.key}>
                          <th scope="row" className="border-b border-neon-pink/10 py-2 pr-3 font-normal">
                            <span className="text-cream">{sub.label}</span>
                            <span className="block text-xs text-muted">{sub.description}</span>
                          </th>
                          <td className="border-b border-neon-pink/10 py-2 pr-3 font-display tabular-nums text-cream">
                            {sub.display}
                          </td>
                          <td className="border-b border-neon-pink/10 py-2 pr-3 text-muted">
                            {sub.percentile_display}
                          </td>
                          <td className="border-b border-neon-pink/10 py-2 tabular-nums text-muted">
                            {Math.round(sub.weight * 100)}%
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {detail.penalty_reasons.length > 0 ? (
                  <div className="mt-3 rounded-xl border border-neon-orange/40 bg-neon-orange/5 p-3">
                    <p className="sg-label">Adjustments</p>
                    <ul className="mt-1 list-disc pl-5 text-sm text-cream/90">
                      {detail.penalty_reasons.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                {detail.notes.length > 0 ? (
                  <ul className="mt-3 list-disc pl-5 text-xs text-muted">
                    {detail.notes.map((note) => (
                      <li key={note}>{note}</li>
                    ))}
                  </ul>
                ) : null}
              </article>
            );
          })}
        </div>
      </section>

      <section className="sg-panel p-5">
        <h2 className="font-display text-xl">Top languages</h2>
        <p className="mt-1 text-xs text-muted">
          Share of the code in repositories this profile owns.
        </p>
        <div className="mt-4">
          {languages.length ? (
            <MagnitudeBars data={languages} max={100} />
          ) : (
            <p className="text-sm text-muted">No language data for this profile.</p>
          )}
        </div>
      </section>

      <section className="sg-panel p-5">
        <h2 className="font-display text-xl">Raw numbers</h2>
        <p className="mt-1 text-xs text-muted">
          Every figure the engine read, exactly as it was used. All of it is public on GitHub.
        </p>
        <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-3 xl:grid-cols-4">
          {Object.entries(card.raw_metrics ?? {})
            .filter(([, value]) => typeof value === 'number' || typeof value === 'string')
            .slice(0, 48)
            .map(([key, value]) => (
              <div
                key={key}
                className="flex items-baseline justify-between gap-2 border-b border-neon-pink/10 py-1"
              >
                <dt className="truncate text-xs text-muted" title={key}>
                  {key.replace(/_/g, ' ')}
                </dt>
                <dd className="shrink-0 font-display tabular-nums text-cream">
                  {typeof value === 'number' ? compactNumber(value) : String(value).slice(0, 24)}
                </dd>
              </div>
            ))}
        </dl>
      </section>
    </div>
  );
}

// ---------------------------------------------------------------------------
// AWARDS
// ---------------------------------------------------------------------------

function AwardsPanel({ awards, login }: { awards: AwardsResponse | null; login: string }) {
  if (!awards) {
    return <p className="text-sm text-muted">Awards are not available for @{login} right now.</p>;
  }

  const categories = Array.from(new Set(awards.awards.map((a) => a.category)));

  return (
    <div className="flex flex-col gap-8">
      <header className="sg-panel flex flex-wrap items-center justify-between gap-4 p-4">
        <div>
          <h2 className="font-display text-2xl">
            {awards.unlocked_count} of {awards.total_count} unlocked
          </h2>
          <p className="mt-1 text-sm text-muted">Once earned, an award is never taken away.</p>
        </div>
        <div className="w-full max-w-xs">
          <div className="sg-meter">
            <span
              style={{
                width: `${(awards.unlocked_count / Math.max(1, awards.total_count)) * 100}%`,
              }}
            />
          </div>
        </div>
      </header>

      {categories.map((category) => (
        <section key={category}>
          <h3 className="sg-label">{category}</h3>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2">
            {awards.awards
              .filter((a) => a.category === category)
              .map((award) => (
                <li
                  key={award.slug}
                  className={`sg-panel-flat p-4 ${award.unlocked ? '' : 'opacity-70'}`}
                >
                  <div className="flex items-start gap-3">
                    <span
                      className="mt-0.5 shrink-0 rounded-xl border p-2"
                      style={{
                        color: award.unlocked ? AWARD_TIER_COLOUR[award.tier] ?? '#ffd166' : '#6d5086',
                        borderColor: award.unlocked
                          ? `${AWARD_TIER_COLOUR[award.tier] ?? '#ffd166'}55`
                          : 'rgba(255, 61, 139, 0.18)',
                      }}
                    >
                      <AwardIcon name={award.icon} className="h-5 w-5" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-start justify-between gap-3">
                        <h4 className="font-display text-lg text-cream">{award.name}</h4>
                        <span
                          className={`sg-chip shrink-0 ${
                            award.unlocked ? 'border-neon-sun/60 text-neon-sun' : ''
                          }`}
                        >
                          {award.unlocked ? 'Unlocked' : 'Locked'}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[0.7rem] uppercase tracking-[0.16em] text-muted/80">
                        {award.tier}
                      </p>
                    </div>
                  </div>
                  <p className="mt-2.5 text-sm text-muted">{award.description}</p>
                  {!award.unlocked ? (
                    <>
                      <div className="sg-meter mt-3">
                        <span style={{ width: `${Math.round(award.progress_ratio * 100)}%` }} />
                      </div>
                      <p className="mt-1.5 text-xs text-muted">
                        {compactNumber(award.progress)} of {compactNumber(award.target)} ·{' '}
                        {award.hint}
                      </p>
                    </>
                  ) : (
                    <p className="mt-3 text-xs text-neon-sun">
                      {award.unlocked_at ? (
                        <time dateTime={award.unlocked_at} suppressHydrationWarning>
                          Earned {relativeTime(award.unlocked_at)}
                        </time>
                      ) : (
                        'Earned'
                      )}
                    </p>
                  )}
                </li>
              ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Right rail
// ---------------------------------------------------------------------------

function RailHeading({ children, aside }: { children: React.ReactNode; aside?: React.ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-neon-pink/15 pb-2">
      <h2 className="sg-label flex items-center gap-2">
        <span aria-hidden="true" className="inline-block h-px w-4 bg-neon-orange" />
        {children}
      </h2>
      {aside ? <span className="text-[0.62rem] uppercase tracking-[0.14em] text-muted">{aside}</span> : null}
    </div>
  );
}

/** Per-stat score against the percentile it sits at — the "form" read. */
function FormTable({ card }: { card: Card }) {
  const populationStats = card.population_percentiles?.stats ?? {};
  return (
    <section>
      <h2 className="font-display text-2xl">Stat form</h2>
      <p className="mt-1 text-sm text-muted">
        Each stat out of 99, beside the percentile it sits at against everybody Sigil has scored.
      </p>
      <table className="mt-4 w-full border-collapse text-left text-sm">
        <caption className="sr-only">Score and percentile for each stat</caption>
        <thead>
          <tr className="text-[0.6rem] uppercase tracking-[0.14em] text-muted">
            <th scope="col" className="pb-1 font-semibold">
              Sector
            </th>
            <th scope="col" className="pb-1 text-right font-semibold">
              Card
            </th>
            <th scope="col" className="pb-1 text-right font-semibold">
              Pctl
            </th>
          </tr>
        </thead>
        <tbody>
          {STAT_ORDER.map((code) => {
            const value = card.stats[code] ?? 0;
            const pct = populationStats[code];
            return (
              <tr key={code} className="align-middle">
                <th scope="row" className="py-1.5 pr-2 font-normal text-cream">
                  {STAT_META[code].name}
                  <span className="mt-1 block h-[3px] w-full rounded-full bg-neon-pink/15">
                    <span
                      className="block h-full rounded-full bg-pink-orange"
                      style={{ width: `${Math.round((value / 99) * 100)}%` }}
                    />
                  </span>
                </th>
                <td className="py-1.5 pr-2 text-right align-top font-mono tabular-nums text-cream">
                  {value}
                </td>
                <td className="py-1.5 text-right align-top font-mono tabular-nums text-neon-sun">
                  {pct !== null && pct !== undefined ? Math.round(pct * 100) : '—'}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}

function TrophyCabinet({
  awards,
  onOpen,
}: {
  awards: AwardsResponse | null;
  onOpen: () => void;
}) {
  if (!awards) return null;
  const held = awards.awards.filter((a) => a.unlocked).slice(0, 6);

  return (
    <section>
      <RailHeading aside={`${awards.unlocked_count} held`}>Trophy cabinet</RailHeading>
      {held.length ? (
        <ul className="mt-3 grid grid-cols-2 gap-2">
          {held.map((award) => (
            <li
              key={award.slug}
              className="sg-panel-flat flex flex-col items-center gap-2 px-2 py-3 text-center"
              title={award.description}
            >
              <span
                style={{ color: AWARD_TIER_COLOUR[award.tier] ?? '#ffd166' }}
                className="shrink-0"
              >
                <AwardIcon name={award.icon} className="h-6 w-6" />
              </span>
              <span className="text-[0.58rem] uppercase leading-tight tracking-[0.1em] text-cream">
                {award.name}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-xs leading-relaxed text-muted">
          Nothing unlocked yet. Awards are earned from the activity itself: a long streak, a
          first merged pull request outside your own repositories, a year with no quiet month,
          or a stat that clears the top of the field.
        </p>
      )}
      <button type="button" onClick={onOpen} className="mt-3 sg-link text-xs">
        See all {awards.total_count} awards
      </button>
    </section>
  );
}

function ProfileFacts({ card }: { card: Card }) {
  const facts: [string, string][] = [
    [
      'Rank',
      card.rank?.total
        ? `${ordinal(card.rank.position ?? 0)} of ${compactNumber(card.rank.total)}`
        : '—',
    ],
    ['Percentile', percentileLabel(card.population_percentiles?.rating ?? null)],
    ['Record', `${card.record?.wins ?? 0}W · ${card.record?.losses ?? 0}L`],
    ['Repositories', count(card, 'repo_count')],
    ['Followers', count(card, 'followers')],
    ['Account age', `${Math.round(num(card, 'account_age_years'))} yr`],
  ];

  return (
    <section>
      <RailHeading>Standing</RailHeading>
      <dl className="mt-3 flex flex-col gap-2 text-sm">
        {facts.map(([label, value]) => (
          <div key={label} className="flex items-baseline justify-between gap-3">
            <dt className="text-muted">{label}</dt>
            <dd className="shrink-0 font-mono text-sm tabular-nums text-cream">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function Traits({ card }: { card: Card }) {
  const langs = (card.languages?.significant ?? []).slice(0, 4);
  const traits = [card.archetype, `${card.tier} tier`, ...langs];

  return (
    <section>
      <RailHeading>Traits</RailHeading>
      <ul className="mt-3 flex flex-wrap gap-2">
        {traits.map((trait) => (
          <li key={trait} className="sg-chip">
            {trait}
          </li>
        ))}
      </ul>
    </section>
  );
}
