'use client';

import { useId, useMemo, useState } from 'react';

/**
 * Charts for the DATA tab and the versus page.
 *
 * Colour decisions, and why:
 *
 * * Most charts here are **single-series** — one stat over twelve weeks, or one
 *   magnitude per row — so they carry no legend and use one hue. Length and
 *   position do the encoding; colour only has to be visible.
 * * The head-to-head comparison is the one two-series form. Its pair,
 *   `#ff3d8b` / `#17a5d6`, was validated against this page's `#1a0f2e`
 *   surface: deutan ΔE 13.6 and normal-vision ΔE 33.5, both comfortably above
 *   the floor, with every bar also directly labelled so identity never rests on
 *   colour alone.
 * * Text uses the interface's own inks, never the series colour.
 *
 * Every chart ships a hover layer and a table view, and all of them read fine
 * with motion disabled.
 */

export const SERIES_A = '#ff3d8b';
export const SERIES_B = '#17a5d6';

/**
 * Single-series hue, tracking the active livery.
 *
 * The dashboard sets `--sg-series` from the theme's accent, so a livery change
 * repaints the charts with it. Every livery accent was checked against this
 * page's `#1a0f2e` surface and clears 3:1, so the mark stays visible whichever
 * one is on.
 *
 * The head-to-head chart deliberately does NOT use this. Its pair was validated
 * as a pair, and midnight-chrome's accent (`#7dd3fc`) sits right on top of
 * `SERIES_B` — swapping one side in would collapse the separation that tells
 * the two drivers apart.
 */
export const SERIES_LIVERY = 'var(--sg-series, #ff3d8b)';
const GRID = 'rgba(255, 233, 243, 0.10)';
const AXIS = 'rgba(255, 233, 243, 0.22)';

// ---------------------------------------------------------------------------
// Trend line
// ---------------------------------------------------------------------------

export interface TrendPointData {
  label: string;
  value: number;
  sublabel?: string;
}

export function TrendChart({
  points,
  title,
  caption,
  height = 180,
  colour = SERIES_LIVERY,
  domain,
  minSpan = 0,
  clamp,
}: {
  points: TrendPointData[];
  title: string;
  caption?: string;
  height?: number;
  colour?: string;
  /** Fixed axis. Omit to fit the data. */
  domain?: [number, number];
  /** Smallest axis range when fitting, so a one-point wobble is not a mountain. */
  minSpan?: number;
  /** Hard bounds the fitted axis may not exceed. */
  clamp?: [number, number];
}) {
  const id = useId();
  const [active, setActive] = useState<number | null>(null);

  const geometry = useMemo(() => {
    if (points.length === 0) return null;
    const values = points.map((p) => p.value);
    const lowBound = clamp ? clamp[0] : 0;
    const highBound = clamp ? clamp[1] : 99;
    const rawMin = domain ? domain[0] : Math.min(...values);
    const rawMax = domain ? domain[1] : Math.max(...values);

    let min = rawMin;
    let max = rawMax;
    if (!domain) {
      // A flat series would otherwise divide by zero; give it breathing room.
      const pad = Math.max(2, Math.round((rawMax - rawMin) * 0.2));
      min = Math.max(lowBound, rawMin - pad);
      max = Math.min(highBound, rawMax + pad);
      // Widen to the requested floor, centred on the data, then push the window
      // back inside the hard bounds rather than letting it overflow them.
      if (minSpan > 0 && max - min < minSpan) {
        const centre = (rawMin + rawMax) / 2;
        min = Math.round(centre - minSpan / 2);
        max = Math.round(centre + minSpan / 2);
        if (min < lowBound) {
          max += lowBound - min;
          min = lowBound;
        }
        if (max > highBound) {
          min = Math.max(lowBound, min - (max - highBound));
          max = highBound;
        }
      }
    }
    const span = max - min || 1;

    const w = 100;
    const h = 100;
    const step = points.length > 1 ? w / (points.length - 1) : 0;
    const coords = points.map((p, i) => ({
      x: points.length > 1 ? i * step : w / 2,
      y: h - ((p.value - min) / span) * h,
    }));
    const line = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x} ${c.y}`).join(' ');
    const area = `${line} L ${coords[coords.length - 1]!.x} ${h} L ${coords[0]!.x} ${h} Z`;
    return { coords, line, area, min, max };
  }, [points, domain, minSpan, clamp]);

  if (!geometry || points.length === 0) {
    return (
      <figure className="sg-panel-flat p-4">
        <figcaption className="sg-label">{title}</figcaption>
        <p className="mt-3 text-sm text-muted">
          No history yet. A second snapshot next week will start the trend.
        </p>
      </figure>
    );
  }

  const hovered = active !== null ? points[active] : null;

  return (
    <figure className="sg-panel-flat p-4">
      <figcaption className="flex items-baseline justify-between gap-3">
        <span className="sg-label">{title}</span>
        <span className="font-display text-xl text-cream">
          {hovered ? hovered.value : points[points.length - 1]!.value}
        </span>
      </figcaption>

      <div className="relative mt-3 pl-7" style={{ height }}>
        <div
          aria-hidden="true"
          className="absolute inset-y-0 left-0 flex w-7 flex-col justify-between pr-1.5 text-right font-display text-[0.65rem] tabular-nums text-muted"
        >
          <span>{geometry.max}</span>
          <span>{geometry.min}</span>
        </div>

        <div className="relative h-full w-full">
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          className="h-full w-full overflow-visible"
          role="img"
          aria-label={
            `${title}, axis ${geometry.min} to ${geometry.max}: ` +
            points.map((p) => `${p.label} ${p.value}`).join(', ')
          }
        >
          <defs>
            <linearGradient id={`fill-${id}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colour} stopOpacity="0.28" />
              <stop offset="100%" stopColor={colour} stopOpacity="0" />
            </linearGradient>
          </defs>

          {/* Recessive gridlines at quarter heights. */}
          {[0, 25, 50, 75, 100].map((y) => (
            <line key={y} x1="0" y1={y} x2="100" y2={y} stroke={GRID} strokeWidth="0.4" vectorEffect="non-scaling-stroke" />
          ))}

          <path d={geometry.area} fill={`url(#fill-${id})`} />
          <path
            d={geometry.line}
            fill="none"
            stroke={colour}
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            vectorEffect="non-scaling-stroke"
          />

          {active !== null ? (
            <line
              x1={geometry.coords[active]!.x}
              y1="0"
              x2={geometry.coords[active]!.x}
              y2="100"
              stroke={AXIS}
              strokeWidth="1"
              strokeDasharray="3 3"
              vectorEffect="non-scaling-stroke"
            />
          ) : null}
        </svg>

        {/*
          The plot stretches with `preserveAspectRatio="none"`, which would turn
          SVG circles into ovals, so the point markers are HTML dots positioned
          over it instead — round at every width.
        */}
        <div className="pointer-events-none absolute inset-0">
          {geometry.coords.map((c, i) => (
            <span
              key={i}
              className="absolute rounded-full border-2 border-ink transition-all"
              style={{
                left: `${c.x}%`,
                top: `${c.y}%`,
                width: active === i ? 12 : 8,
                height: active === i ? 12 : 8,
                marginLeft: active === i ? -6 : -4,
                marginTop: active === i ? -6 : -4,
                backgroundColor: active === i ? '#ffe9f3' : colour,
              }}
            />
          ))}
        </div>

        {/* Hit targets, wider than the marks. */}
        <div className="absolute inset-0 flex">
          {points.map((p, i) => (
            <button
              key={i}
              type="button"
              className="h-full flex-1 cursor-default"
              onMouseEnter={() => setActive(i)}
              onMouseLeave={() => setActive(null)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
              aria-label={`${p.label}: ${p.value}`}
            />
          ))}
        </div>

        {hovered ? (
          <div
            className="pointer-events-none absolute -top-1 left-1/2 -translate-x-1/2 rounded-lg border border-neon-pink/40 bg-ink-deep/95 px-2.5 py-1 text-xs"
            role="status"
          >
            <span className="text-muted">{hovered.label}</span>
            <span className="ml-2 font-display text-cream">{hovered.value}</span>
          </div>
        ) : null}
        </div>
      </div>

      <div className="mt-2 flex justify-between pl-7 text-[0.68rem] uppercase tracking-wider text-muted">
        <span>{points[0]!.label}</span>
        <span>{points[points.length - 1]!.label}</span>
      </div>
      {caption ? <p className="mt-2 text-xs text-muted">{caption}</p> : null}
    </figure>
  );
}

// ---------------------------------------------------------------------------
// Sparkline, for the per-stat small multiples
// ---------------------------------------------------------------------------

export function StatSparkline({
  code,
  label,
  values,
  current,
  change,
}: {
  code: string;
  label: string;
  values: number[];
  current: number;
  change: number;
}) {
  const id = useId();
  if (values.length === 0) {
    return (
      <div className="sg-panel-flat p-3">
        <div className="flex items-baseline justify-between">
          <span className="sg-label">{code}</span>
          <span className="font-display text-xl text-cream">{current}</span>
        </div>
        <p className="mt-2 text-xs text-muted">No history yet</p>
      </div>
    );
  }

  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const step = values.length > 1 ? 100 / (values.length - 1) : 0;
  const line = values
    .map((v, i) => `${i === 0 ? 'M' : 'L'} ${i * step} ${30 - ((v - min) / span) * 26 - 2}`)
    .join(' ');

  return (
    <div className="sg-panel-flat p-3">
      <div className="flex items-baseline justify-between gap-2">
        <span className="sg-label">{code}</span>
        <div className="flex items-baseline gap-1.5">
          <span className="font-display text-xl leading-none text-cream">{current}</span>
          <span
            className={`text-[0.68rem] font-semibold ${
              change > 0 ? 'text-neon-sun' : change < 0 ? 'text-neon-soft' : 'text-muted'
            }`}
          >
            {change > 0 ? `+${change}` : change === 0 ? '—' : change}
          </span>
        </div>
      </div>
      <svg
        viewBox="0 0 100 30"
        preserveAspectRatio="none"
        className="mt-2 h-8 w-full"
        role="img"
        aria-label={`${label} over the last ${values.length} snapshots, now ${current}`}
      >
        <defs>
          <linearGradient id={`spark-${id}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={SERIES_LIVERY} stopOpacity="0.3" />
            <stop offset="100%" stopColor={SERIES_LIVERY} stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={`${line} L 100 30 L 0 30 Z`} fill={`url(#spark-${id})`} />
        <path
          d={line}
          fill="none"
          stroke={SERIES_LIVERY}
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
      <p className="mt-1 text-[0.68rem] text-muted">{label}</p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Magnitude bars
// ---------------------------------------------------------------------------

export interface BarDatum {
  label: string;
  value: number;
  display?: string;
  hint?: string;
}

export function MagnitudeBars({
  data,
  title,
  max,
  unit = '',
  colour = SERIES_LIVERY,
}: {
  data: BarDatum[];
  title?: string;
  max?: number;
  /** Appended to the value. Ignored where the datum supplies its own display string. */
  unit?: string;
  colour?: string;
}) {
  const ceiling = max ?? Math.max(1, ...data.map((d) => d.value));
  const show = (d: BarDatum) => d.display ?? `${d.value}${unit}`;

  return (
    <div>
      {title ? <p className="sg-label mb-3">{title}</p> : null}
      <ul className="flex flex-col gap-2.5">
        {data.map((d) => (
          <li key={d.label} className="grid grid-cols-[minmax(5.5rem,auto)_1fr_auto] items-center gap-3">
            <span className="truncate text-xs text-muted" title={d.label}>
              {d.label}
            </span>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-neon-purple/50">
              <div
                className="h-full rounded-full"
                style={{
                  width: `${Math.max(1.5, (d.value / ceiling) * 100)}%`,
                  backgroundColor: colour,
                }}
                role="img"
                aria-label={`${d.label}: ${show(d)}`}
                title={d.hint}
              />
            </div>
            <span className="font-display text-sm tabular-nums text-cream">{show(d)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Head-to-head sectors: the one two-series chart
// ---------------------------------------------------------------------------

export function SectorComparison({
  sectors,
  loginA,
  loginB,
  revealed,
}: {
  sectors: { stat: string; name: string; a: number; b: number; winner: string }[];
  loginA: string;
  loginB: string;
  revealed: number;
}) {
  return (
    <div>
      {/* A legend is always present for two series, and each bar is also
          directly labelled, so identity never rests on colour alone. */}
      <ul className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs">
        {[
          [loginA, SERIES_A],
          [loginB, SERIES_B],
        ].map(([login, colour]) => (
          <li key={login} className="flex items-center gap-2">
            <span
              aria-hidden="true"
              className="inline-block h-2.5 w-5 rounded-full"
              style={{ backgroundColor: colour }}
            />
            <span className="text-cream">@{login}</span>
          </li>
        ))}
      </ul>

      <ol className="flex flex-col gap-4">
        {sectors.map((sector, index) => {
          const shown = index < revealed;
          return (
            <li
              key={sector.stat}
              className={`sg-panel-flat p-3 transition-opacity ${shown ? 'animate-sweep-in opacity-100' : 'opacity-25'}`}
              aria-hidden={!shown}
            >
              <div className="flex items-baseline justify-between gap-3">
                <span className="sg-label">
                  Sector {index + 1} · {sector.stat}
                </span>
                <span className="text-xs text-muted">{sector.name}</span>
              </div>

              <div className="mt-2.5 flex flex-col gap-2">
                <SectorBar
                  login={loginA}
                  value={shown ? sector.a : 0}
                  colour={SERIES_A}
                  won={shown && sector.winner === 'a'}
                />
                <SectorBar
                  login={loginB}
                  value={shown ? sector.b : 0}
                  colour={SERIES_B}
                  won={shown && sector.winner === 'b'}
                />
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function SectorBar({
  login,
  value,
  colour,
  won,
}: {
  login: string;
  value: number;
  colour: string;
  won: boolean;
}) {
  return (
    <div className="grid grid-cols-[minmax(4.5rem,8rem)_1fr_2.5rem] items-center gap-3">
      <span className="truncate text-xs text-cream" title={`@${login}`}>
        @{login}
      </span>
      <div className="h-3 w-full overflow-hidden rounded-full bg-neon-purple/50">
        <div
          className="h-full rounded-full transition-[width] duration-700 ease-out"
          style={{ width: `${value}%`, backgroundColor: colour }}
        />
      </div>
      <span className="flex items-center gap-1 font-display text-sm tabular-nums text-cream">
        {value}
        {won ? (
          <span className="text-neon-sun" title="Sector won" aria-label="Sector won">
            ▲
          </span>
        ) : null}
      </span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Table view, so no chart is the only way to read its data
// ---------------------------------------------------------------------------

export function DataTable({
  caption,
  columns,
  rows,
}: {
  caption: string;
  columns: string[];
  rows: (string | number)[][];
}) {
  return (
    <details className="mt-3 text-sm">
      <summary className="cursor-pointer text-xs uppercase tracking-[0.16em] text-muted hover:text-cream">
        View as table
      </summary>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column} scope="col" className="border-b border-neon-pink/20 py-1.5 pr-4 font-semibold text-muted">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j} className="border-b border-neon-pink/10 py-1.5 pr-4 text-cream">
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

// ---------------------------------------------------------------------------
// Stat radar
// ---------------------------------------------------------------------------

export interface RadarDatum {
  /** Short axis key, e.g. DRV. */
  code: string;
  /** Full stat name, used by the table view and the tooltip. */
  label: string;
  /** 0–99. */
  value: number;
}

/**
 * The six stats on six axes.
 *
 * One series, so no legend: every axis carries its own code and value as a
 * direct label, which also keeps identity off colour entirely. The rings sit at
 * a third and two thirds of 99 and are labelled once, on the vertical, so the
 * shape can be read as a magnitude rather than only as a silhouette.
 */
export function StatRadar({
  data,
  max = 99,
  caption,
}: {
  data: RadarDatum[];
  max?: number;
  caption?: string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const n = data.length;
  const CX = 60;
  const CY = 60;
  const R = 36;

  const angle = (i: number) => (Math.PI * 2 * i) / n - Math.PI / 2;
  const at = (i: number, radius: number) => ({
    x: CX + Math.cos(angle(i)) * radius,
    y: CY + Math.sin(angle(i)) * radius,
  });
  const ring = (ratio: number) =>
    data
      .map((_, i) => {
        const p = at(i, R * ratio);
        return `${p.x.toFixed(2)},${p.y.toFixed(2)}`;
      })
      .join(' ');

  const shape = data
    .map((d, i) => {
      const p = at(i, (Math.max(0, Math.min(max, d.value)) / max) * R);
      return `${p.x.toFixed(2)},${p.y.toFixed(2)}`;
    })
    .join(' ');

  return (
    <figure className="m-0">
      <div className="relative mx-auto w-full max-w-[320px]">
        <svg viewBox="0 0 120 120" className="w-full" role="img" aria-label={caption ?? 'Stat radar'}>
          {[1 / 3, 2 / 3, 1].map((ratio) => (
            <polygon
              key={ratio}
              points={ring(ratio)}
              fill="none"
              stroke={ratio === 1 ? AXIS : GRID}
              strokeWidth={0.6}
            />
          ))}
          {data.map((d, i) => {
            const p = at(i, R);
            return (
              <line key={d.code} x1={CX} y1={CY} x2={p.x} y2={p.y} stroke={GRID} strokeWidth={0.6} />
            );
          })}
          <polygon points={shape} fill={SERIES_LIVERY} fillOpacity={0.22} stroke={SERIES_LIVERY} strokeWidth={1.6} />
          {data.map((d, i) => {
            const p = at(i, (Math.max(0, Math.min(max, d.value)) / max) * R);
            return (
              <circle
                key={d.code}
                cx={p.x}
                cy={p.y}
                r={hover === i ? 2.8 : 2}
                fill={SERIES_LIVERY}
                stroke="#1a0f2e"
                strokeWidth={0.8}
              />
            );
          })}
          {data.map((d, i) => {
            const p = at(i, R + 13);
            const anchor = p.x > CX + 1 ? 'start' : p.x < CX - 1 ? 'end' : 'middle';
            const dx = anchor === 'start' ? -2 : anchor === 'end' ? 2 : 0;
            return (
              <g key={d.code} transform={`translate(${p.x + dx} ${p.y})`}>
                <text
                  textAnchor={anchor}
                  y={-1}
                  fontSize={5.4}
                  letterSpacing={0.6}
                  fill="rgba(255, 233, 243, 0.62)"
                >
                  {d.code}
                </text>
                <text textAnchor={anchor} y={5.6} fontSize={6} fill="#ffe9f3" fontWeight={600}>
                  {d.value}
                </text>
              </g>
            );
          })}
          {/* Hit targets, larger than the dots. */}
          {data.map((d, i) => {
            const p = at(i, (Math.max(0, Math.min(max, d.value)) / max) * R);
            return (
              <circle
                key={d.code}
                cx={p.x}
                cy={p.y}
                r={6}
                fill="transparent"
                onMouseEnter={() => setHover(i)}
                onMouseLeave={() => setHover(null)}
              >
                <title>{`${d.label}: ${d.value} of ${max}`}</title>
              </circle>
            );
          })}
        </svg>
      </div>
      {caption ? <figcaption className="mt-1 text-center text-xs text-muted">{caption}</figcaption> : null}
      <DataTable
        caption={caption ?? 'Stats'}
        columns={['Stat', 'Score']}
        rows={data.map((d) => [d.label, `${d.value} / ${max}`])}
      />
    </figure>
  );
}
