/**
 * Display names for the six stats.
 *
 * The authoritative descriptions live in the API's methodology endpoint; these
 * are the short labels the UI needs synchronously (chart titles, headings),
 * kept in step by a unit test that compares them against /api/v1/methodology.
 */

import type { StatCode } from './types';

export interface StatMeta {
  code: StatCode;
  name: string;
  tagline: string;
}

export const STAT_META: Record<StatCode, StatMeta> = {
  DRV: { code: 'DRV', name: 'Drive', tagline: 'Commit volume and consistency' },
  GUN: { code: 'GUN', name: 'Gunplay', tagline: 'Pull requests that actually landed' },
  STL: { code: 'STL', name: 'Stealth', tagline: 'Reviews, issues and quiet upkeep' },
  HST: { code: 'HST', name: 'Heist', tagline: 'The scale of what you have built' },
  RPT: { code: 'RPT', name: 'Reputation', tagline: 'Stars, forks and followers' },
  CHA: { code: 'CHA', name: 'Charisma', tagline: 'Pull from the wider community' },
};

export const STAT_ORDER: StatCode[] = ['DRV', 'GUN', 'STL', 'HST', 'RPT', 'CHA'];
