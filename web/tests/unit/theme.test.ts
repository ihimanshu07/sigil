import { describe, expect, it } from 'vitest';

import { DEFAULT_THEME_SLUG, FALLBACK_THEME, themeCssVars } from '@/lib/theme';

/**
 * The fallback livery exists so a card still renders when the API is briefly
 * unreachable — which matters most for the PNG route that READMEs hit. These
 * tests pin it to the palette in the spec so it cannot drift silently.
 */
describe('fallback theme', () => {
  it('is the default livery', () => {
    expect(FALLBACK_THEME.slug).toBe(DEFAULT_THEME_SLUG);
    expect(FALLBACK_THEME.unlocked).toBe(true);
  });

  it('uses the specified palette', () => {
    expect(FALLBACK_THEME.palette).toMatchObject({
      bg: '#1a0f2e',
      border: '#ff3d8b',
      accentSoft: '#ff7ab0',
      borderInner: '#ff9a3c',
      sun: '#ffd166',
      deep: '#3a1a5c',
      text: '#ffe9f3',
    });
  });

  it('names only fonts we ship under an open licence', () => {
    expect(['Oswald', 'Barlow']).toContain(FALLBACK_THEME.fonts.display);
    expect(['Oswald', 'Barlow']).toContain(FALLBACK_THEME.fonts.body);
  });

  it('carries no trademarked wording', () => {
    const text = JSON.stringify(FALLBACK_THEME).toLowerCase();
    for (const forbidden of ['gta', 'rockstar', 'vice city', 'wasted', 'grand theft']) {
      expect(text).not.toContain(forbidden);
    }
  });
});

describe('themeCssVars', () => {
  it('exposes every palette entry as a custom property', () => {
    const vars = themeCssVars(FALLBACK_THEME);
    expect(Object.keys(vars)).toHaveLength(Object.keys(FALLBACK_THEME.palette).length);
    for (const key of Object.keys(vars)) {
      expect(key.startsWith('--card-')).toBe(true);
    }
    expect(vars['--card-bg']).toBe('#1a0f2e');
  });
});
