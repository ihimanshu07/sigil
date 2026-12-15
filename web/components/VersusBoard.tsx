'use client';

/**
 * The head-to-head board.
 *
 * The outcome arrives already decided from the server; this component only
 * controls the pacing of the reveal. That matters for trust (nobody can change
 * the result by poking at the client) and for sharing (the page is correct
 * before a single frame of animation has run).
 */

import Link from 'next/link';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { SectorComparison } from '@/components/charts';
import { PlayerCard } from '@/components/PlayerCard';
import { SigilApiError, startVersus } from '@/lib/api';
import { STAT_META } from '@/lib/stats';
import { useLiveRoom } from '@/lib/useLiveRoom';
import { useReducedMotion } from '@/lib/useReducedMotion';
import type { StatCode, Theme, VersusResult } from '@/lib/types';

const SECTOR_MS = 850;

export function VersusBoard({
  result,
  theme,
  initialRoom,
}: {
  result: VersusResult;
  theme: Theme;
  /** Room code from the URL. Present means watch-together mode. */
  initialRoom: string | null;
}) {
  const reduced = useReducedMotion();
  const total = result.sectors.length;
  const [localRevealed, setLocalRevealed] = useState(reduced ? total : 0);
  const [copied, setCopied] = useState(false);
  const [room, setRoom] = useState<string | null>(initialRoom);
  const [opening, setOpening] = useState(false);
  const [roomError, setRoomError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const liveRoom = useLiveRoom(room, total);
  const isLive = room !== null;
  // In a room the server owns the clock; otherwise the local timer does.
  const revealed = isLive ? liveRoom.revealed : localRevealed;
  const setRevealed = setLocalRevealed;

  const loginA = result.a.profile.login;
  const loginB = result.b.profile.login;

  const start = useCallback(() => {
    if (timer.current) clearInterval(timer.current);
    setLocalRevealed(0);
    timer.current = setInterval(() => {
      setLocalRevealed((n) => {
        if (n >= total) {
          if (timer.current) clearInterval(timer.current);
          return n;
        }
        return n + 1;
      });
    }, SECTOR_MS);
  }, [total]);

  useEffect(() => {
    // In a room, nothing local runs: the server's ticks are the reveal.
    if (isLive) {
      if (timer.current) clearInterval(timer.current);
      return;
    }
    // Reduced motion means no staged reveal at all: the result is simply there.
    if (reduced) {
      setLocalRevealed(total);
      return;
    }
    start();
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [isLive, reduced, start, total]);

  // Once connected, ask the server to begin — once. The server hands the
  // director role to exactly one caller, so every watcher may safely ask.
  const askedToStart = useRef(false);
  const { status: liveStatus, start: liveStart } = liveRoom;
  useEffect(() => {
    if (isLive && liveStatus === 'open' && !askedToStart.current) {
      askedToStart.current = true;
      liveStart();
    }
    if (!isLive) askedToStart.current = false;
  }, [isLive, liveStatus, liveStart]);

  async function openRoom() {
    setOpening(true);
    setRoomError(null);
    try {
      const live = await startVersus(loginA, loginB, true);
      if (!live.room_code) throw new Error('no room');
      setRoom(live.room_code);
      const url = new URL(window.location.href);
      url.searchParams.set('room', live.room_code);
      window.history.replaceState(null, '', url.toString());
    } catch (error) {
      setRoomError(
        error instanceof SigilApiError
          ? error.message
          : 'A live room could not be opened. The race above still stands.',
      );
    } finally {
      setOpening(false);
    }
  }

  const finished = revealed >= total;

  const running = useMemo(() => {
    let a = 0;
    let b = 0;
    result.sectors.slice(0, revealed).forEach((sector) => {
      if (sector.winner === 'a') a += 1;
      else if (sector.winner === 'b') b += 1;
    });
    return { a, b };
  }, [result.sectors, revealed]);

  async function share() {
    const url = typeof window === 'undefined' ? result.share_url : window.location.href;
    const text = finished
      ? `@${loginA} ${result.sectors_a}–${result.sectors_b} @${loginB} on Sigil`
      : `@${loginA} races @${loginB} on Sigil`;
    if (navigator.share) {
      try {
        await navigator.share({ title: 'Sigil head to head', text, url });
        return;
      } catch {
        /* the sheet was dismissed; fall through to the clipboard */
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2200);
    } catch {
      /* clipboard refused; the URL is in the address bar anyway */
    }
  }

  return (
    <main className="sg-shell py-8 sm:py-12">
      <nav aria-label="Breadcrumb" className="text-xs uppercase tracking-[0.18em] text-muted">
        <Link href="/" className="sg-link">
          Sigil
        </Link>
        <span aria-hidden="true" className="px-2">/</span>
        <span className="text-cream">Head to head</span>
      </nav>

      <header className="mt-5 text-center">
        <h1 className="font-display text-3xl uppercase leading-none sm:text-5xl">
          <Link href={`/${loginA}`} className="hover:text-neon-soft">@{loginA}</Link>
          <span className="mx-3 text-neon-orange sm:mx-5">vs</span>
          <Link href={`/${loginB}`} className="hover:text-neon-soft">@{loginB}</Link>
        </h1>

        <p
          className="mt-4 font-display text-5xl tabular-nums sm:text-6xl"
          aria-live="polite"
          aria-atomic="true"
        >
          <span style={{ color: '#ff3d8b' }}>{running.a}</span>
          <span className="mx-3 text-muted">–</span>
          <span style={{ color: '#17a5d6' }}>{running.b}</span>
          <span className="sr-only">
            {` sectors won, ${revealed} of ${total} revealed`}
          </span>
        </p>

        {finished ? (
          <div className="animate-fade-up">
            <p className="mt-3 font-display text-2xl uppercase text-cream">
              {result.winner ? (
                <>
                  @{result.winner} takes it
                  {result.clean_sweep ? ' — a clean sweep' : ''}
                </>
              ) : (
                'Dead heat'
              )}
            </p>
            <p className="mt-1.5 text-sm text-muted">
              {result.decided_by === 'sectors'
                ? `Decided on sectors, ${result.sectors_a}–${result.sectors_b}.`
                : result.decided_by === 'rating'
                  ? `Sectors were level, so the overall rating decided it by ${result.margin}.`
                  : `Decided by ${result.decided_by}.`}{' '}
              {result.sectors_drawn > 0
                ? `${result.sectors_drawn} sector${result.sectors_drawn === 1 ? '' : 's'} drawn.`
                : null}
            </p>
          </div>
        ) : (
          <p className="mt-3 text-sm text-muted">
            Sector {Math.min(revealed + 1, total)} of {total}…
          </p>
        )}

        <div className="mt-6 flex flex-wrap justify-center gap-2">
          {!reduced && !isLive ? (
            <button
              type="button"
              className="sg-btn sg-btn-ghost"
              onClick={finished ? start : () => setRevealed(total)}
            >
              {finished ? 'Replay' : 'Skip to result'}
            </button>
          ) : null}
          <button type="button" className="sg-btn sg-btn-primary" onClick={() => void share()}>
            {copied ? 'Link copied' : 'Share this race'}
          </button>
          <a
            href={`/versus/${loginA}/${loginB}/og`}
            download={`${loginA}-vs-${loginB}-sigil.png`}
            className="sg-btn sg-btn-ghost"
          >
            Download result
          </a>
          <Link href={`/versus/${loginB}`} className="sg-btn sg-btn-quiet">
            Race somebody else
          </Link>
        </div>

        {isLive ? (
          <div className="mt-5" aria-live="polite">
            <p className="text-sm text-muted">
              Live room{' '}
              <span className="font-display tracking-[0.2em] text-cream">{room}</span>
              {' · '}
              {liveRoom.status === 'open'
                ? `${liveRoom.viewers} watching`
                : liveRoom.status === 'connecting'
                  ? 'connecting…'
                  : liveRoom.status === 'closed'
                    ? 'disconnected'
                    : 'connection problem'}
            </p>
            <p className="mt-1 text-xs text-muted">
              Send this page’s link and you both see the same sector at the same moment.
            </p>
            {liveRoom.error ? (
              <p className="mt-1 text-xs text-neon-orange">{liveRoom.error}</p>
            ) : null}
          </div>
        ) : (
          <div className="mt-5">
            <button
              type="button"
              className="sg-btn sg-btn-quiet text-xs"
              onClick={() => void openRoom()}
              disabled={opening}
            >
              {opening ? 'Opening a room…' : 'Watch together'}
            </button>
            {roomError ? <p className="mt-2 text-xs text-neon-orange">{roomError}</p> : null}
          </div>
        )}
      </header>

      <div className="mt-10 grid gap-8 lg:grid-cols-[1fr_minmax(0,24rem)_1fr] lg:items-start">
        <div className="order-2 mx-auto w-full max-w-[320px] lg:order-1 lg:mx-0 lg:ml-auto">
          <PlayerCard card={result.a} theme={theme} width={320} priority />
        </div>

        <section className="order-1 lg:order-2" aria-label="Sector by sector">
          <SectorComparison
            sectors={result.sectors}
            loginA={loginA}
            loginB={loginB}
            revealed={revealed}
          />

          <details className="mt-5 text-sm">
            <summary className="cursor-pointer text-xs uppercase tracking-[0.16em] text-muted hover:text-cream">
              View as table
            </summary>
            <div className="mt-2 overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <caption className="sr-only">
                  Every sector: the stat, both scores and the winner
                </caption>
                <thead>
                  <tr className="uppercase tracking-wider text-muted">
                    <th scope="col" className="border-b border-neon-pink/20 py-1.5 pr-3">Sector</th>
                    <th scope="col" className="border-b border-neon-pink/20 py-1.5 pr-3">@{loginA}</th>
                    <th scope="col" className="border-b border-neon-pink/20 py-1.5 pr-3">@{loginB}</th>
                    <th scope="col" className="border-b border-neon-pink/20 py-1.5">Won by</th>
                  </tr>
                </thead>
                <tbody>
                  {result.sectors.map((sector) => (
                    <tr key={sector.stat}>
                      <th scope="row" className="border-b border-neon-pink/10 py-2 pr-3 font-normal text-cream">
                        {sector.stat} {STAT_META[sector.stat as StatCode]?.name ?? sector.name}
                      </th>
                      <td className="border-b border-neon-pink/10 py-2 pr-3 tabular-nums text-cream">{sector.a}</td>
                      <td className="border-b border-neon-pink/10 py-2 pr-3 tabular-nums text-cream">{sector.b}</td>
                      <td className="border-b border-neon-pink/10 py-2 text-muted">
                        {sector.winner === 'tie'
                          ? 'Drawn'
                          : `@${sector.winner === 'a' ? loginA : loginB} by ${sector.delta}`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>

          <p className="mt-5 text-xs text-muted">
            Six sectors, one per stat. Winning a sector needs a clear lead; an exact tie is drawn
            and counts for neither side. If the sectors finish level the higher overall rating
            takes the race.{' '}
            <Link href="/methodology" className="sg-link">
              The full formula
            </Link>
            .
          </p>
        </section>

        <div className="order-3 mx-auto w-full max-w-[320px] lg:mx-0 lg:mr-auto">
          <PlayerCard card={result.b} theme={theme} width={320} />
        </div>
      </div>
    </main>
  );
}
