'use client';

/**
 * The garage.
 *
 * Fetched in the browser rather than on the server because the session is a
 * cookie on the API's origin; the browser already holds it and sends it with
 * `credentials: 'include'`. (Web and API must share a registrable domain in
 * production for the SameSite=Lax cookie to travel — see the README.)
 */

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';

import { GridTabs } from '@/components/GridTabs';
import { relativeTime, signed } from '@/lib/format';
import {
  getGarage,
  getMe,
  saveToGarage,
  refreshGarageItem,
  removeFromGarage,
  signInUrl,
  SigilApiError,
} from '@/lib/api';
import type { GarageItem } from '@/lib/types';

type Tab = 'card' | 'rival';

interface Viewer {
  login: string;
  name: string | null;
  avatar_url: string | null;
  include_private: boolean;
}

export function GarageView() {
  const pathname = usePathname();
  const [state, setState] = useState<'loading' | 'anon' | 'ready' | 'error'>('loading');
  const [viewer, setViewer] = useState<Viewer | null>(null);
  const [cards, setCards] = useState<GarageItem[]>([]);
  const [rivals, setRivals] = useState<GarageItem[]>([]);
  const [tab, setTab] = useState<Tab>('card');
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const me = await getMe();
      if (!me.authenticated || !me.user) {
        setState('anon');
        return;
      }
      setViewer(me.user);
      const garage = await getGarage();
      setCards(garage.cards);
      setRivals(garage.rivals);
      setState('ready');
    } catch (error) {
      if (error instanceof SigilApiError && error.status === 401) {
        setState('anon');
        return;
      }
      setMessage(
        error instanceof SigilApiError ? error.message : 'The garage could not be loaded.',
      );
      setState('error');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleRemove(item: GarageItem) {
    setBusy(item.id);
    try {
      await removeFromGarage(item.id);
      setCards((list) => list.filter((c) => c.id !== item.id));
      setRivals((list) => list.filter((c) => c.id !== item.id));
      setMessage(`Removed @${item.login}.`);
    } catch (error) {
      setMessage(error instanceof SigilApiError ? error.message : 'Could not remove that.');
    } finally {
      setBusy(null);
    }
  }

  async function handleRefresh(item: GarageItem) {
    setBusy(item.id);
    try {
      await refreshGarageItem(item.id);
      setMessage(`Queued a fresh scout for @${item.login}. Reload in a moment.`);
    } catch (error) {
      setMessage(error instanceof SigilApiError ? error.message : 'Could not queue a refresh.');
    } finally {
      setBusy(null);
    }
  }

  if (state === 'loading') {
    return (
      <main className="sg-shell py-12" aria-busy="true">
        <div className="sg-skeleton h-10 w-56 rounded-lg" />
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="sg-skeleton h-36 rounded-2xl" />
          ))}
        </div>
      </main>
    );
  }

  if (state === 'anon') {
    return (
      <main className="sg-shell py-10 sm:py-14">
        <GridTabs active="/garage" />
        <h1 className="sg-display mt-8">Garage</h1>
        <div className="mt-6 border-t border-neon-pink/15 pt-5">
          <a
            href={signInUrl(pathname || '/garage')}
            className="flex items-center gap-2 font-display text-lg text-neon-orange hover:text-neon-sun"
          >
            <span aria-hidden="true">&#9656;</span> Sign in with GitHub to keep your garage
          </a>
          <p className="mt-3 max-w-xl text-sm leading-relaxed text-muted">
            The garage keeps the cards you collect and the rivals you race, and records the
            rating each one had when you saved it. Sigil asks for{' '}
            <code className="rounded bg-ink-raised px-1.5 py-0.5 text-cream">read:user</code> only
            — enough to know who you are, and nothing else. You can{' '}
            <Link href="/privacy" className="sg-link">
              delete everything
            </Link>{' '}
            later in one click.
          </p>
        </div>
      </main>
    );
  }

  if (state === 'error') {
    return (
      <main className="sg-shell py-10 sm:py-14">
        <GridTabs active="/garage" />
        <h1 className="sg-display mt-8">Garage</h1>
        <p className="mt-4 text-muted">{message}</p>
        <button type="button" className="sg-btn sg-btn-primary mt-6" onClick={() => void load()}>
          Try again
        </button>
      </main>
    );
  }

  const items = tab === 'card' ? cards : rivals;

  return (
    <main className="sg-shell py-10 sm:py-14">
      <GridTabs active="/garage" />

      <h1 className="sg-display mt-8">Garage</h1>

      <p className="mt-5 max-w-xl text-sm leading-relaxed text-muted">
        Signed in as @{viewer?.login}. The garage records the rating a card had when you saved
        it, so the next look tells you which way it has moved.
      </p>

      <SaveForm
        onSaved={(login) => {
          setMessage(`Saved @${login}.`);
          void load();
        }}
        onError={setMessage}
      />

      <div
        role="tablist"
        aria-label="Garage sections"
        className="mt-8 flex gap-7 border-b border-neon-pink/15"
      >
        {(
          [
            ['card', `Cards (${cards.length})`],
            ['rival', `Rivals (${rivals.length})`],
          ] as [Tab, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={tab === key}
            className="sg-subtab"
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
      </div>

      <p aria-live="polite" className="mt-3 min-h-[1.25rem] text-sm text-neon-sun">
        {message}
      </p>

      {items.length === 0 ? (
        <div className="mt-6 border-t border-neon-pink/15 py-12 text-center">
          <p className="font-display text-xl text-cream">
            {tab === 'card' ? 'No cards saved yet.' : 'No rivals yet.'}
          </p>
          <p className="mx-auto mt-2 max-w-sm text-sm text-muted">
            {tab === 'card'
              ? 'Add a handle above, or press \u201CSave to garage\u201D on any card.'
              : 'Race somebody head to head, then save them as a rival to track the series.'}
          </p>
          <Link href="/" className="sg-btn sg-btn-primary mt-6">
            {tab === 'card' ? 'Scout a profile' : 'Start a race'}
          </Link>
        </div>
      ) : (
        <ul className="mt-2 flex flex-col">
          {items.map((item) => (
            <GarageRow
              key={item.id}
              item={item}
              viewerLogin={viewer?.login ?? null}
              busy={busy === item.id}
              onRefresh={() => void handleRefresh(item)}
              onRemove={() => void handleRemove(item)}
            />
          ))}
        </ul>
      )}
    </main>
  );
}

/** Add a handle straight to the garage without visiting its card first. */
function SaveForm({
  onSaved,
  onError,
}: {
  onSaved: (login: string) => void;
  onError: (message: string) => void;
}) {
  const [value, setValue] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const login = value.trim().replace(/^@/, '');
    if (!login) return;
    setBusy(true);
    try {
      await saveToGarage(login, 'card');
      setValue('');
      onSaved(login);
    } catch (error) {
      onError(error instanceof SigilApiError ? error.message : 'Could not save that handle.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="mt-6 flex max-w-md items-stretch gap-2">
      <label htmlFor="garage-add" className="sr-only">
        GitHub username
      </label>
      <input
        id="garage-add"
        className="sg-input flex-1 rounded-xl border border-neon-pink/25 bg-ink/60 px-4 py-2.5"
        placeholder="GitHub username"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        autoComplete="off"
        spellCheck={false}
      />
      <button type="submit" className="sg-btn sg-btn-ghost px-5" disabled={busy || !value.trim()}>
        {busy ? 'Saving\u2026' : 'Save card'}
      </button>
    </form>
  );
}

/**
 * One saved card: the card itself, its rating now, and the two points of
 * history the garage actually holds — what it was when you saved it, and what
 * it is today. No invented points in between.
 */
function GarageRow({
  item,
  viewerLogin,
  busy,
  onRefresh,
  onRemove,
}: {
  item: GarageItem;
  viewerLogin: string | null;
  busy: boolean;
  onRefresh: () => void;
  onRemove: () => void;
}) {
  const now = item.rating_now ?? item.rating_at_save;
  const history: [string, number][] = [];
  if (item.rating_at_save !== null) history.push([item.saved_at.slice(0, 10), item.rating_at_save]);
  if (item.rating_now !== null && item.rating_now !== item.rating_at_save) {
    history.push([new Date().toISOString().slice(0, 10), item.rating_now]);
  }

  return (
    <li className="grid gap-6 border-b border-neon-pink/15 py-8 sm:grid-cols-[minmax(0,180px)_minmax(0,1fr)]">
      <Link href={`/${item.login}`} className="mx-auto w-full max-w-[180px] sm:mx-0">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={item.card_image_url}
          alt={`@${item.login}'s Sigil card`}
          loading="lazy"
          className="w-full rounded-xl"
        />
      </Link>

      <div className="min-w-0">
        <Link
          href={`/${item.login}`}
          className="font-display text-xl text-neon-orange hover:text-neon-sun"
        >
          @{item.login} <span aria-hidden="true">&#8599;</span>
        </Link>

        <p className="mt-2 flex items-baseline gap-2">
          <span className="sg-display text-[3rem] leading-none">{now ?? '\u2014'}</span>
          <span className="sg-label text-[0.6rem]">RTG</span>
        </p>

        <p className="mt-3 inline-block border-b-2 border-neon-orange pb-1 font-display text-sm uppercase tracking-[0.1em] text-cream">
          {item.tier ?? 'Unrated'}
        </p>

        <p className="mt-3 max-w-prose text-sm text-muted">
          {item.rating_change !== null && item.rating_change !== 0
            ? `${signed(item.rating_change)} since you saved it on ${item.saved_at.slice(0, 10)}.`
            : `Saved ${relativeTime(item.saved_at)}. Nothing has moved yet.`}
        </p>

        <h3 className="mt-5 font-display text-base text-cream">Rating history</h3>
        {history.length ? (
          <ul className="mt-2 flex flex-col gap-2">
            {history.map(([date, rating]) => (
              <li key={date} className="flex items-center gap-4 text-sm">
                <span className="w-24 shrink-0 tabular-nums text-muted">{date}</span>
                <span className="h-[3px] flex-1 rounded-full bg-neon-pink/15">
                  <span
                    className="block h-full rounded-full bg-pink-orange"
                    style={{ width: `${Math.round((rating / 99) * 100)}%` }}
                  />
                </span>
                <span className="w-8 shrink-0 text-right font-display tabular-nums text-cream">
                  {rating}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-sm text-muted">No rating was recorded when you saved it.</p>
        )}
        {history.length === 1 ? (
          <p className="mt-2 text-xs text-muted">
            First snapshot saved. Refresh on another day to compare.
          </p>
        ) : null}

        <div className="mt-5 flex items-center justify-between gap-4 text-sm">
          <Link
            href={viewerLogin ? `/versus/${viewerLogin}/${item.login}` : `/versus/${item.login}`}
            className="text-cream hover:text-neon-sun"
          >
            Race this card <span aria-hidden="true">&#8599;</span>
          </Link>
          <span className="flex gap-5">
            <button
              type="button"
              className="text-muted hover:text-cream"
              disabled={busy}
              onClick={onRefresh}
            >
              {busy ? 'Working\u2026' : 'Refresh'}
            </button>
            <button
              type="button"
              className="text-muted hover:text-cream"
              disabled={busy}
              onClick={onRemove}
            >
              Remove
            </button>
          </span>
        </div>
      </div>
    </li>
  );
}
