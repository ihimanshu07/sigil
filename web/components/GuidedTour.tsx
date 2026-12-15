'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * First-visit guided tour.
 *
 * Eleven steps, skippable at any point, and remembered in localStorage so it
 * never appears twice. The version is part of the storage key, so a future tour
 * can be shown again to people who have already seen this one without clearing
 * anybody's browser storage.
 */

const STORAGE_KEY = 'sigil.tour.v1';

export interface TourStep {
  title: string;
  body: string;
  /** Optional `[data-tour]` value to highlight while the step is open. */
  target?: string;
}

export const HOME_TOUR: TourStep[] = [
  {
    title: "What's new",
    body:
      'Sigil rates any GitHub profile out of 99 across six stats, and shows its working. ' +
      'This tour takes about forty seconds — skip it any time.',
  },
  {
    title: 'Scouting',
    body:
      'Type a GitHub handle and press Scout. The first look at a profile takes a few seconds ' +
      'while we read it from GitHub; after that the card is cached and loads instantly.',
    target: 'scout',
  },
  {
    title: 'The card',
    body:
      'You get a rating, a tier from Rookie to Kingpin, a player number and six stats: Drive, ' +
      'Gunplay, Stealth, Heist, Reputation and Charisma.',
    target: 'showcase',
  },
  {
    title: 'The data tabs',
    body:
      'RATINGS is the six stats at a glance. TRENDS is twelve weeks and your percentile. ' +
      'BREAKDOWN opens every stat down to its sub-metrics. AWARDS tracks what you have unlocked.',
  },
  {
    title: 'Livery',
    body:
      'Switch the card’s look with Livery. Neon Sunset is unlocked for everyone; Dark Gold needs ' +
      'a rating of 75 and Tactical needs five head-to-head wins.',
  },
  {
    title: 'Garage',
    body:
      'Sign in with GitHub to save cards and rivals to your garage. We ask for read:user only — ' +
      'enough to know who you are, and nothing more.',
  },
  {
    title: 'Embed it',
    body:
      'Every card has a PNG and an SVG badge you can paste into a README. Both are cached at the ' +
      'edge, so they load fast and refresh when your score changes.',
  },
  {
    title: 'Share it',
    body:
      'Download the card at three sizes — social, portrait or card only — or share a link straight ' +
      'from your phone.',
  },
  {
    title: 'Head to head',
    body:
      'Race any two profiles across six sectors, one per stat. Sectors are won individually, so the ' +
      'higher rating does not always win.',
  },
  {
    title: 'Weekly points',
    body:
      'Every week is a season. You earn a point per rating point gained and three per head-to-head ' +
      'win, on global, country, organization and language leaderboards.',
  },
  {
    title: 'How it works',
    body:
      'The entire scoring formula is public, including every weight and every anti-gaming rule. ' +
      'Read it on the How it works page whenever you want to know why a number is what it is.',
  },
];

export function GuidedTour({ steps = HOME_TOUR }: { steps?: TourStep[] }) {
  const [open, setOpen] = useState(false);
  const [index, setIndex] = useState(0);
  const dialogRef = useRef<HTMLDivElement>(null);
  const previousFocus = useRef<Element | null>(null);

  useEffect(() => {
    try {
      if (!window.localStorage.getItem(STORAGE_KEY)) {
        previousFocus.current = document.activeElement;
        setOpen(true);
      }
    } catch {
      // Private browsing with storage disabled: just skip the tour.
    }
  }, []);

  const finish = useCallback(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, new Date().toISOString());
    } catch {
      /* ignore */
    }
    setOpen(false);
    document.querySelectorAll('[data-tour-active]').forEach((node) => {
      node.removeAttribute('data-tour-active');
    });
    if (previousFocus.current instanceof HTMLElement) previousFocus.current.focus();
  }, []);

  // Highlight the element this step points at.
  useEffect(() => {
    if (!open) return;
    document.querySelectorAll('[data-tour-active]').forEach((node) => {
      node.removeAttribute('data-tour-active');
    });
    const target = steps[index]?.target;
    if (!target) return;
    const node = document.querySelector(`[data-tour="${target}"]`);
    if (node) {
      node.setAttribute('data-tour-active', 'true');
      node.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
  }, [open, index, steps]);

  useEffect(() => {
    if (!open) return;
    dialogRef.current?.focus();

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') finish();
      if (event.key === 'ArrowRight') setIndex((i) => Math.min(i + 1, steps.length - 1));
      if (event.key === 'ArrowLeft') setIndex((i) => Math.max(i - 1, 0));
    }
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, steps.length, finish]);

  if (!open) return null;
  const step = steps[index];
  const isLast = index === steps.length - 1;

  return (
    <>
      <style>{`
        [data-tour-active] {
          position: relative;
          z-index: 55;
          outline: 2px solid var(--orange);
          outline-offset: 10px;
          border-radius: 20px;
        }
      `}</style>
      <div className="fixed inset-0 z-50 bg-ink-deep/80 backdrop-blur-sm" onClick={finish} aria-hidden="true" />
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="tour-title"
        aria-describedby="tour-body"
        tabIndex={-1}
        className="sg-panel fixed inset-x-4 bottom-4 z-[60] mx-auto max-w-lg p-6 shadow-card sm:inset-x-auto sm:left-1/2 sm:bottom-10 sm:-translate-x-1/2"
      >
        <div className="flex items-center justify-between gap-4">
          <span className="sg-label">
            Step {index + 1} of {steps.length}
          </span>
          <button type="button" className="sg-btn sg-btn-quiet px-2 py-1 text-xs" onClick={finish}>
            Skip tour
          </button>
        </div>

        <h2 id="tour-title" className="mt-3 text-2xl">
          {step?.title}
        </h2>
        <p id="tour-body" className="mt-2 text-sm leading-relaxed text-muted">
          {step?.body}
        </p>

        <div className="mt-5 flex items-center gap-3">
          <div className="sg-meter flex-1" role="presentation">
            <span style={{ width: `${((index + 1) / steps.length) * 100}%` }} />
          </div>
          <button
            type="button"
            className="sg-btn sg-btn-ghost px-4 py-2 text-xs"
            onClick={() => setIndex((i) => Math.max(0, i - 1))}
            disabled={index === 0}
          >
            Back
          </button>
          <button
            type="button"
            className="sg-btn sg-btn-primary px-5 py-2 text-xs"
            onClick={() => (isLast ? finish() : setIndex((i) => i + 1))}
          >
            {isLast ? 'Start scouting' : 'Next'}
          </button>
        </div>
      </div>
    </>
  );
}
