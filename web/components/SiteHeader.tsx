'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';

import { getMe, logout, signInUrl } from '@/lib/api';

const NAV = [
  { href: '/garage', label: 'Garage' },
  { href: '/methodology', label: 'How it works' },
];

interface Viewer {
  login: string;
  avatar_url: string | null;
}

export function SiteHeader() {
  const pathname = usePathname();
  const [viewer, setViewer] = useState<Viewer | null>(null);
  const [checked, setChecked] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getMe()
      .then((data) => {
        if (!cancelled) setViewer(data.authenticated && data.user ? data.user : null);
      })
      .catch(() => {
        if (!cancelled) setViewer(null);
      })
      .finally(() => {
        if (!cancelled) setChecked(true);
      });
    return () => {
      cancelled = true;
    };
  }, [pathname]);

  // Close the mobile menu whenever the route changes.
  useEffect(() => setMenuOpen(false), [pathname]);

  return (
    <header className="sticky top-0 z-40 border-b border-neon-pink/15 bg-ink-deep/85 backdrop-blur-md">
      <div className="sg-shell flex h-16 items-center justify-between gap-4">
        <Link
          href="/"
          className="flex items-center gap-2.5 font-display text-xl font-bold tracking-[0.24em]"
          aria-label="Sigil home"
        >
          <SigilMark />
          <span className="bg-pink-orange bg-clip-text text-transparent">SIGIL</span>
        </Link>

        <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              aria-current={pathname === item.href ? 'page' : undefined}
              className={`sg-btn sg-btn-quiet text-xs uppercase tracking-[0.18em] ${
                pathname === item.href ? 'text-cream' : ''
              }`}
            >
              {item.label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          {!checked ? (
            <div className="sg-skeleton h-9 w-24 rounded-full" aria-hidden="true" />
          ) : viewer ? (
            <>
              <Link
                href={`/${viewer.login}`}
                className="sg-btn sg-btn-ghost px-3 py-1.5 text-xs"
                title={`Your card: @${viewer.login}`}
              >
                {viewer.avatar_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={viewer.avatar_url}
                    alt=""
                    width={22}
                    height={22}
                    className="rounded-full ring-1 ring-neon-orange/60"
                  />
                ) : null}
                <span className="hidden sm:inline">@{viewer.login}</span>
              </Link>
              <button
                type="button"
                className="sg-btn sg-btn-quiet px-3 py-1.5 text-xs"
                onClick={() => logout().finally(() => setViewer(null))}
              >
                Sign out
              </button>
            </>
          ) : (
            <a href={signInUrl(pathname || '/garage')} className="sg-btn sg-btn-primary px-4 py-2 text-xs">
              Sign in
            </a>
          )}

          <button
            type="button"
            className="sg-btn sg-btn-ghost px-3 py-1.5 md:hidden"
            aria-expanded={menuOpen}
            aria-controls="mobile-nav"
            onClick={() => setMenuOpen((open) => !open)}
          >
            <span className="sg-visually-hidden">Menu</span>
            <span aria-hidden="true">☰</span>
          </button>
        </div>
      </div>

      {menuOpen ? (
        <nav
          id="mobile-nav"
          aria-label="Mobile"
          className="border-t border-neon-pink/15 bg-ink-deep/95 md:hidden"
        >
          <ul className="sg-shell flex flex-col py-2">
            {NAV.map((item) => (
              <li key={item.href}>
                <Link
                  href={item.href}
                  className="block px-2 py-3 text-sm font-semibold uppercase tracking-[0.18em] text-muted hover:text-cream"
                >
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      ) : null}
    </header>
  );
}

/**
 * The wordmark's glyph: a neon sun dissolving into a horizon behind a palm.
 *
 * Same drawing as `app/icon.svg`, so the tab and the header agree. Decoration
 * beside the word SIGIL, so it is hidden from assistive tech — the link's own
 * label already says where it goes.
 */
function SigilMark() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 32 32"
      className="h-7 w-7 shrink-0"
      focusable="false"
    >
      <defs>
        <linearGradient id="sigil-mark-sun" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#ff3d8b" />
          <stop offset="55%" stopColor="#ff7a3c" />
          <stop offset="100%" stopColor="#ffd166" />
        </linearGradient>
        <clipPath id="sigil-mark-disc">
          <circle cx="16" cy="15" r="9" />
        </clipPath>
      </defs>

      <g clipPath="url(#sigil-mark-disc)">
        <circle cx="16" cy="15" r="9" fill="url(#sigil-mark-sun)" />
        {/* Slats widen as they fall, the way a sun breaks up at the waterline. */}
        <rect x="6" y="15.6" width="20" height="1" fill="#120a21" />
        <rect x="6" y="18.1" width="20" height="1.4" fill="#120a21" />
        <rect x="6" y="21.2" width="20" height="1.9" fill="#120a21" />
      </g>

      <rect x="4" y="24.2" width="24" height="1" rx="0.5" fill="#ff3d8b" />

      <g fill="none" strokeLinecap="round">
        <path d="M23 24.2 Q22.6 18.5 23.4 15.2" stroke="#120a21" strokeWidth="1.6" />
        <path d="M23.4 15.2 Q20.6 14.6 19.4 16.8" stroke="#2b1b47" strokeWidth="1.5" />
        <path d="M23.4 15.2 Q26.4 14.4 27.4 16.6" stroke="#2b1b47" strokeWidth="1.5" />
        <path d="M23.4 15.2 Q23.8 12.9 26 12.2" stroke="#2b1b47" strokeWidth="1.5" />
      </g>
    </svg>
  );
}
