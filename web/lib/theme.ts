/**
 * Theme access for the web app.
 *
 * Themes are owned by the API (one JSON file per livery), so the frontend
 * fetches them rather than keeping its own copy — that is what makes "a new
 * theme needs no code change" true across both halves of the stack. The default
 * livery is additionally inlined as a fallback so a card still renders if the
 * API is briefly unreachable, which matters for the PNG route that READMEs hit.
 */

import { getThemes } from './api';
import type { Theme } from './types';

export const DEFAULT_THEME_SLUG = 'neon-sunset';

/** Fallback copy of the default livery. Kept in step by a unit test. */
export const FALLBACK_THEME: Theme = {
  slug: 'neon-sunset',
  name: 'Neon Sunset',
  description: 'The default livery.',
  order: 1,
  unlock: { type: 'default', label: 'Unlocked for everyone' },
  unlocked: true,
  progress: 1,
  palette: {
    bg: '#1a0f2e',
    panel: '#241640',
    panelAlt: '#2e1b50',
    border: '#ff3d8b',
    borderInner: '#ff9a3c',
    accent: '#ff3d8b',
    accentSoft: '#ff7ab0',
    accentWarm: '#ff9a3c',
    sun: '#ffd166',
    deep: '#3a1a5c',
    text: '#ffe9f3',
    textMuted: '#c9a7d9',
    statLabel: '#ff9a3c',
    statValue: '#ffe9f3',
    starOn: '#ffd166',
    starOff: '#5a3a78',
  },
  gradients: {
    sky: ['#3a1a5c', '#ff3d8b', '#ff9a3c'],
    body: ['#1a0f2e', '#241640'],
    rim: ['#ff9a3c', '#ff3d8b'],
  },
  fonts: {
    display: 'Oswald',
    displayWeight: 700,
    body: 'Barlow',
    bodyWeight: 500,
    numerals: 'Oswald',
  },
  labels: {
    rating: 'RTG',
    number: 'NO.',
    crewSuffix: 'CREW',
    watermark: 'NEON COAST',
    brand: 'SIGIL',
  },
  texture: { type: 'scanlines', opacity: 0.07, spacing: 3 },
  portrait: {
    filter: 'duotone',
    duotoneDark: '#3a1a5c',
    duotoneLight: '#ff7ab0',
    rim: '#ff9a3c',
    rimGlow: 0.55,
    sun: true,
    palms: true,
  },
  card: { cornerChamfer: 34, topArch: 16, pointDepth: 58, borderWidth: 10, innerLineWidth: 2 },
};

export async function loadThemes(): Promise<Theme[]> {
  try {
    const themes = await getThemes();
    return themes.length ? themes : [FALLBACK_THEME];
  } catch {
    return [FALLBACK_THEME];
  }
}

export async function loadTheme(slug: string | undefined | null): Promise<Theme> {
  const themes = await loadThemes();
  return (
    themes.find((t) => t.slug === slug) ??
    themes.find((t) => t.slug === DEFAULT_THEME_SLUG) ??
    themes[0] ??
    FALLBACK_THEME
  );
}

/** CSS custom properties, so the surrounding chrome can follow the livery. */
export function themeCssVars(theme: Theme): Record<string, string> {
  return {
    '--card-bg': theme.palette.bg,
    '--card-panel': theme.palette.panel,
    '--card-panel-alt': theme.palette.panelAlt,
    '--card-border': theme.palette.border,
    '--card-border-inner': theme.palette.borderInner,
    '--card-accent': theme.palette.accent,
    '--card-accent-soft': theme.palette.accentSoft,
    '--card-accent-warm': theme.palette.accentWarm,
    '--card-sun': theme.palette.sun,
    '--card-deep': theme.palette.deep,
    '--card-text': theme.palette.text,
    '--card-text-muted': theme.palette.textMuted,
    '--card-stat-label': theme.palette.statLabel,
    '--card-stat-value': theme.palette.statValue,
    '--card-star-on': theme.palette.starOn,
    '--card-star-off': theme.palette.starOff,
  };
}
