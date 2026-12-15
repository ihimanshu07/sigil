'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';

import { PlayerCard } from '@/components/PlayerCard';
import { STAT_META, STAT_ORDER } from '@/lib/stats';
import type { Card, Theme } from '@/lib/types';

/**
 * Rotating showcase of demo cards, fanned so the deck reads as a deck.
 *
 * The API only ever serves seeded ``demo-*`` profiles here: a real person who
 * was scouted once did not agree to be the front page.
 *
 * The two flanking cards are decoration: they are `aria-hidden` and not
 * focusable, so a screen reader hears one card, which is what is actually on
 * offer. Rotation pauses on hover or focus and is off entirely for anyone who
 * has asked for reduced motion, who gets the arrows instead.
 */
const ROTATE_MS = 6500;

export function SampleShowcase({ samples, theme }: { samples: Card[]; theme: Theme }) {
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (samples.length < 2 || paused) return;
    const reduced =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced) return;

    const timer = window.setInterval(
      () => setIndex((i) => (i + 1) % samples.length),
      ROTATE_MS,
    );
    return () => window.clearInterval(timer);
  }, [samples.length, paused]);

  const count = samples.length;
  const card = count ? samples[Math.min(index, count - 1)]! : null;

  const { left, right } = useMemo(() => {
    if (count < 2) return { left: null, right: null };
    return {
      left: samples[(index - 1 + count) % count]!,
      right: samples[(index + 1) % count]!,
    };
  }, [samples, index, count]);

  if (!card) {
    return (
      <div className="sg-panel-flat flex min-h-[420px] w-full flex-col items-center justify-center gap-3 p-8 text-center">
        <p className="font-display text-xl">No cards rated yet</p>
        <p className="max-w-sm text-sm text-muted">
          Be the first. Scout a profile and its card appears here.
        </p>
      </div>
    );
  }

  return (
    <div
      data-tour="showcase"
      className="flex w-full flex-col items-center gap-6"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocusCapture={() => setPaused(true)}
      onBlurCapture={() => setPaused(false)}
    >
      {/* The fan. Flanking cards sit behind, rotated and dimmed. */}
      <div className="relative flex h-[440px] w-full items-center justify-center sm:h-[500px]">
        {/* Offsets are centre-relative, so the fan stays symmetrical and
            inside the column at every width. */}
        {left ? (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute left-1/2 top-1/2 hidden opacity-40 blur-[1.5px] transition-all duration-500 sm:block"
            style={{ transform: 'translate(-50%, -50%) translateX(-116px) rotate(-8deg)' }}
          >
            <PlayerCard card={left} theme={theme} width={236} compact />
          </div>
        ) : null}

        {right ? (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute left-1/2 top-1/2 hidden opacity-40 blur-[1.5px] transition-all duration-500 sm:block"
            style={{ transform: 'translate(-50%, -50%) translateX(116px) rotate(8deg)' }}
          >
            <PlayerCard card={right} theme={theme} width={236} compact />
          </div>
        ) : null}

        <Link
          href={`/${card.profile.login}`}
          className="relative z-10 rounded-3xl transition duration-300 hover:scale-[1.02] focus-visible:scale-[1.02]"
          aria-label={`Open the card for @${card.profile.login}`}
        >
          <PlayerCard
            key={card.profile.login}
            card={card}
            theme={theme}
            width={312}
            className="animate-fade-up drop-shadow-[0_28px_60px_rgba(0,0,0,0.75)]"
            compact
            priority
          />
        </Link>
      </div>

      {/* Caption, flanked by the arrows. */}
      <div className="flex items-center gap-5">
        <button
          type="button"
          className="sg-round-btn"
          onClick={() => setIndex((i) => (i - 1 + count) % count)}
          aria-label="Previous demo card"
          disabled={count < 2}
        >
          <span aria-hidden="true">←</span>
        </button>

        <div className="min-w-[11rem] text-center" aria-live="polite">
          <p className="font-display text-lg text-cream">@{card.profile.login}</p>
          <p className="mt-0.5 text-[0.65rem] uppercase tracking-[0.2em] text-muted">
            Demo {index + 1} / {count} · {card.tier}
          </p>
        </div>

        <button
          type="button"
          className="sg-round-btn"
          onClick={() => setIndex((i) => (i + 1) % count)}
          aria-label="Next demo card"
          disabled={count < 2}
        >
          <span aria-hidden="true">→</span>
        </button>
      </div>

      {/* The six stats as a strip, each with a bar for its share of 99. */}
      <ul className="grid w-full max-w-xl grid-cols-3 gap-x-4 gap-y-3 sm:grid-cols-6 sm:gap-x-2.5">
        {STAT_ORDER.map((code) => {
          const value = card.stats[code] ?? 0;
          return (
            <li key={code} title={STAT_META[code].name}>
              <div className="flex items-baseline justify-between gap-1.5 sm:justify-start">
                <span className="text-[0.62rem] uppercase tracking-[0.18em] text-muted">
                  {code}
                </span>
                <span className="font-display text-base leading-none text-cream">{value}</span>
              </div>
              <span className="mt-1.5 block h-[3px] w-full overflow-hidden rounded-full bg-neon-purple/60">
                <span
                  className="block h-full rounded-full bg-pink-orange transition-[width] duration-500"
                  style={{ width: `${Math.max(4, (value / 99) * 100)}%` }}
                />
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
