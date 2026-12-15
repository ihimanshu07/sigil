'use client';

import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';

import { CARD_SIZES, type CardSizeKey } from '@/lib/card-art';
import { getMe, PUBLIC_API_URL, saveToGarage, signInUrl } from '@/lib/api';
import type { Card, Theme } from '@/lib/types';

/**
 * The row of actions under the card: livery, garage, embed, share, download.
 *
 * Everything degrades: Web Share falls back to copying the link, the download
 * falls back to opening the image in a tab, and saving prompts a sign-in rather
 * than failing silently.
 */

const SITE_URL =
  process.env.NEXT_PUBLIC_SITE_URL?.replace(/\/$/, '') ?? 'http://localhost:3000';

export function CardActions({
  card,
  themes,
  activeTheme,
  onThemeChange,
}: {
  card: Card;
  themes: Theme[];
  activeTheme: Theme;
  onThemeChange: (slug: string) => void;
}) {
  const login = card.profile.login;
  const [panel, setPanel] = useState<'livery' | 'embed' | 'download' | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const toastTimer = useRef<number | null>(null);

  const shareUrl = `${SITE_URL}/${login}`;
  const imageUrl = `${SITE_URL}/card/${login}.png?theme=${activeTheme.slug}`;
  const badgeUrl = `${SITE_URL}/badge/${login}.svg?theme=${activeTheme.slug}`;

  function announce(message: string) {
    setToast(message);
    if (toastTimer.current) window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(null), 2600);
  }

  useEffect(
    () => () => {
      if (toastTimer.current) window.clearTimeout(toastTimer.current);
    },
    [],
  );

  async function copy(text: string, what: string) {
    try {
      await navigator.clipboard.writeText(text);
      announce(`${what} copied.`);
    } catch {
      announce('Copying was blocked — select the text and copy it manually.');
    }
  }

  async function share() {
    const data = {
      title: `${login} on Sigil`,
      text: `@${login} is rated ${card.rating}/99 — ${card.tier}. See the card:`,
      url: shareUrl,
    };
    if (typeof navigator !== 'undefined' && navigator.share) {
      try {
        await navigator.share(data);
        return;
      } catch (error) {
        // A user cancelling the sheet is not a failure worth reporting.
        if ((error as Error)?.name === 'AbortError') return;
      }
    }
    await copy(shareUrl, 'Link');
  }

  async function download(size: CardSizeKey) {
    const url = `${SITE_URL}/card/${login}.png?theme=${activeTheme.slug}&size=${size}`;
    announce('Preparing the image…');
    try {
      const response = await fetch(url);
      if (!response.ok) throw new Error(String(response.status));
      const blob = await response.blob();
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = objectUrl;
      anchor.download = `${login}-sigil-${size}.png`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(objectUrl);
      announce('Card downloaded.');
    } catch {
      window.open(url, '_blank', 'noopener');
      announce('Opened the image in a new tab.');
    }
    setPanel(null);
  }

  async function save() {
    try {
      const me = await getMe();
      if (!me.authenticated) {
        window.location.href = signInUrl(`/${login}`);
        return;
      }
      await saveToGarage(login, 'card', activeTheme.slug);
      announce('Saved to your garage.');
    } catch {
      announce('Could not save that just now.');
    }
  }

  const markdown = `[![${login}'s Sigil card](${badgeUrl})](${shareUrl})`;
  const markdownCard = `[![${login}'s Sigil card](${imageUrl})](${shareUrl})`;
  const html = `<a href="${shareUrl}"><img src="${badgeUrl}" alt="${login}'s Sigil rating: ${card.rating} out of 99, ${card.tier}" height="28" /></a>`;

  return (
    <div className="w-full">
      {/* Stacked rather than a wrapping row: the card rail is narrow, and the
          two actions people actually come for — share and download — deserve
          to be the full width of it. */}
      <div className="flex flex-col gap-3">
        <div className="relative flex items-center justify-between gap-3">
          <button
            type="button"
            className="sg-btn sg-btn-ghost"
            aria-expanded={panel === 'livery'}
            onClick={() => setPanel(panel === 'livery' ? null : 'livery')}
          >
            Livery
          </button>
          {panel === 'livery' ? (
            <LiveryPicker
              themes={themes}
              active={activeTheme.slug}
              rating={card.rating}
              wins={card.record?.wins ?? 0}
              onPick={(slug) => {
                onThemeChange(slug);
                announce('Livery changed.');
              }}
            />
          ) : null}
          <Link
            href="/methodology"
            className="text-xs font-bold uppercase tracking-[0.14em] text-cream underline decoration-neon-orange/70 underline-offset-4 hover:text-neon-sun"
          >
            How it works <span aria-hidden="true">&#8599;</span>
          </Link>
        </div>

        <div className="flex items-center justify-between gap-3 border-y border-neon-pink/15 py-2.5 text-sm">
          <button type="button" className="text-cream hover:text-neon-sun" onClick={save}>
            Save to garage
          </button>
          <Link href="/garage" className="text-muted hover:text-cream">
            Open garage <span aria-hidden="true">&#8599;</span>
          </Link>
        </div>

        <button
          type="button"
          className="group flex items-center gap-2 text-left text-sm text-cream hover:text-neon-sun"
          aria-expanded={panel === 'embed'}
          onClick={() => setPanel(panel === 'embed' ? null : 'embed')}
        >
          <span
            aria-hidden="true"
            className={`inline-block text-neon-orange transition-transform ${
              panel === 'embed' ? 'rotate-90' : ''
            }`}
          >
            &#9656;
          </span>
          Embed in your GitHub README
        </button>

        <div className="flex items-stretch gap-2">
          <a
            className="sg-btn sg-btn-ghost shrink-0 px-3"
            href={`https://twitter.com/intent/tweet?text=${encodeURIComponent(
              `@${login} is rated ${card.rating}/99 on Sigil — ${card.tier}.`,
            )}&url=${encodeURIComponent(shareUrl)}`}
            target="_blank"
            rel="noopener noreferrer"
            aria-label="Share on X"
            title="Share on X"
          >
            <span aria-hidden="true" className="font-display">
              X
            </span>
          </a>
          <button
            type="button"
            className="sg-btn sg-btn-primary flex-1 justify-center py-2.5"
            onClick={share}
          >
            Share
          </button>
        </div>

        <div className="relative">
          <button
            type="button"
            className="sg-btn sg-btn-ghost w-full justify-center py-2.5"
            aria-expanded={panel === 'download'}
            onClick={() => setPanel(panel === 'download' ? null : 'download')}
          >
            Download card <span aria-hidden="true" className="ml-1">&#9662;</span>
          </button>
          {panel === 'download' ? (
            <ul className="sg-panel absolute right-0 z-20 mt-2 w-full overflow-hidden p-1">
              {(Object.keys(CARD_SIZES) as CardSizeKey[]).map((key) => (
                <li key={key}>
                  <button
                    type="button"
                    className="w-full rounded-xl px-3 py-2 text-left text-sm text-cream hover:bg-neon-purple/50"
                    onClick={() => download(key)}
                  >
                    {CARD_SIZES[key].label}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      </div>


      {panel === 'embed' ? (
        <div className="sg-panel mt-4 flex flex-col gap-4 p-4">
          <div>
            <h3 className="font-display text-lg">Embed in your README</h3>
            <p className="mt-1 text-sm text-muted">
              Both are cached for an hour and refresh themselves when your score changes.
            </p>
          </div>
          <Snippet label="Badge (Markdown)" value={markdown} onCopy={copy} />
          <Snippet label="Full card (Markdown)" value={markdownCard} onCopy={copy} />
          <Snippet label="Badge (HTML)" value={html} onCopy={copy} />
          <p className="text-xs text-muted">
            Direct image URL: <code className="text-neon-soft">{imageUrl}</code>
            <br />
            API: <code className="text-neon-soft">{PUBLIC_API_URL}/api/v1/cards/{login}</code>
          </p>
        </div>
      ) : null}

      <p role="status" aria-live="polite" className={toast ? 'mt-3 text-sm text-neon-sun' : 'sr-only'}>
        {toast ?? ''}
      </p>
    </div>
  );
}

function Snippet({
  label,
  value,
  onCopy,
}: {
  label: string;
  value: string;
  onCopy: (value: string, what: string) => void;
}) {
  return (
    <div>
      <div className="flex items-center justify-between gap-3">
        <span className="sg-label">{label}</span>
        <button type="button" className="sg-btn sg-btn-quiet px-3 py-1 text-xs" onClick={() => onCopy(value, label)}>
          Copy
        </button>
      </div>
      <pre className="mt-1.5 overflow-x-auto rounded-xl border border-neon-pink/20 bg-ink-deep/80 p-3 text-xs text-neon-soft">
        <code>{value}</code>
      </pre>
    </div>
  );
}

function LiveryPicker({
  themes,
  active,
  rating,
  wins,
  onPick,
}: {
  themes: Theme[];
  active: string;
  rating: number;
  wins: number;
  onPick: (slug: string) => void;
}) {
  return (
    <div className="sg-panel absolute bottom-full left-0 z-30 mb-2 w-[19rem] max-w-[90vw] overflow-hidden">
      <p className="border-b border-neon-pink/15 px-4 py-3 text-[0.65rem] uppercase tracking-[0.18em] text-muted">
        Choose your livery
      </p>
      <ul className="max-h-72 overflow-y-auto p-1">
        {themes.map((theme) => {
          const unlocked = isUnlocked(theme, rating, wins);
          const progress = unlockProgress(theme, rating, wins);
          return (
            <li key={theme.slug}>
              <button
                type="button"
                disabled={!unlocked}
                aria-pressed={active === theme.slug}
                onClick={() => onPick(theme.slug)}
                className={`flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left transition ${
                  active === theme.slug ? 'bg-neon-purple/50' : 'hover:bg-neon-purple/30'
                } ${unlocked ? '' : 'cursor-not-allowed opacity-55'}`}
                title={unlocked ? theme.description : theme.unlock.label}
              >
                <span
                  aria-hidden="true"
                  className="h-4 w-4 shrink-0 rounded-[0.25rem] ring-1 ring-black/40"
                  style={{ backgroundColor: theme.palette.border }}
                />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm text-cream">{theme.name}</span>
                  {!unlocked ? (
                    <>
                      <span className="block truncate text-[0.68rem] text-muted">
                        {theme.unlock.label}
                      </span>
                      <span className="sg-meter mt-1">
                        <span style={{ width: `${Math.round(progress * 100)}%` }} />
                      </span>
                    </>
                  ) : null}
                </span>
                <span
                  aria-hidden="true"
                  className="shrink-0 font-display text-[0.65rem] tracking-[0.12em] text-muted"
                >
                  {code(theme.slug)}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** A stable three-letter shorthand for a livery, for the right edge of its row. */
function code(slug: string): string {
  const letters = slug.replace(/[^a-z]/gi, '').toUpperCase();
  return letters.slice(0, 3) || '—';
}

function isUnlocked(theme: Theme, rating: number, wins: number): boolean {
  if (theme.unlock.type === 'rating') return rating >= (theme.unlock.threshold ?? 0);
  if (theme.unlock.type === 'versus_wins') return wins >= (theme.unlock.threshold ?? 0);
  return true;
}

function unlockProgress(theme: Theme, rating: number, wins: number): number {
  const threshold = theme.unlock.threshold ?? 0;
  if (!threshold) return 1;
  if (theme.unlock.type === 'rating') return Math.min(1, rating / threshold);
  if (theme.unlock.type === 'versus_wins') return Math.min(1, wins / threshold);
  return 1;
}
