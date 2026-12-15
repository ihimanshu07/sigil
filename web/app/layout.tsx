import type { Metadata, Viewport } from 'next';
import localFont from 'next/font/local';

import { SiteFooter } from '@/components/SiteFooter';
import { SiteHeader } from '@/components/SiteHeader';

import './globals.css';

/**
 * Fonts are loaded from files in the repository rather than fetched at build
 * time, so a build never depends on an external service. Both are SIL Open Font
 * License faces — see README for attribution.
 */
const display = localFont({
  src: [
    { path: '../assets/fonts/Oswald-500.ttf', weight: '500', style: 'normal' },
    { path: '../assets/fonts/Oswald-700.ttf', weight: '700', style: 'normal' },
  ],
  variable: '--font-display',
  display: 'swap',
  fallback: ['Arial Narrow', 'Arial', 'sans-serif'],
});

const body = localFont({
  src: [
    { path: '../assets/fonts/Barlow-400.ttf', weight: '400', style: 'normal' },
    { path: '../assets/fonts/Barlow-600.ttf', weight: '600', style: 'normal' },
  ],
  variable: '--font-body',
  display: 'swap',
  fallback: ['system-ui', 'Segoe UI', 'sans-serif'],
});

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? 'http://localhost:3000';

export const metadata: Metadata = {
  metadataBase: new URL(siteUrl),
  title: {
    default: 'Sigil — Race your GitHub',
    template: '%s · Sigil',
  },
  description:
    'Turn any GitHub profile into a rated player card out of 99, race a rival head to head, and climb the weekly leaderboard.',
  applicationName: 'Sigil',
  keywords: ['GitHub', 'developer card', 'rating', 'open source', 'leaderboard'],
  openGraph: {
    type: 'website',
    siteName: 'Sigil',
    title: 'Sigil — Race your GitHub',
    description:
      'Turn any GitHub profile into a rated player card out of 99. Six stats, one rating, fully explained.',
    url: siteUrl,
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Sigil — Race your GitHub',
    description: 'Turn any GitHub profile into a rated player card out of 99.',
  },
  robots: { index: true, follow: true },
  icons: { icon: '/icon.svg' },
};

export const viewport: Viewport = {
  themeColor: '#1a0f2e',
  width: 'device-width',
  initialScale: 1,
  colorScheme: 'dark',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${body.variable}`}>
      <body className="flex min-h-svh flex-col antialiased">
        <a href="#main" className="sg-visually-hidden focus:not-sr-only">
          Skip to content
        </a>
        <SiteHeader />
        <main id="main" className="flex-1">
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
