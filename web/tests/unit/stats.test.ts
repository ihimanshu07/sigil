import { describe, expect, it } from 'vitest';

import { STAT_META, STAT_ORDER } from '@/lib/stats';
import { STAT_CODES } from '@/lib/types';

describe('stat metadata', () => {
  it('covers exactly the six stats, in card order', () => {
    expect(STAT_ORDER).toEqual(['DRV', 'GUN', 'STL', 'HST', 'RPT', 'CHA']);
    expect(Object.keys(STAT_META).sort()).toEqual([...STAT_CODES].sort());
  });

  it('gives every stat a name and a tagline', () => {
    for (const code of STAT_ORDER) {
      expect(STAT_META[code].name.length).toBeGreaterThan(2);
      expect(STAT_META[code].tagline.length).toBeGreaterThan(8);
    }
  });

  it('matches the names the API uses', async () => {
    // Skipped unless an API is reachable: CI runs this job without one.
    const base = process.env.E2E_API_URL;
    if (!base) return;
    const response = await fetch(`${base}/api/v1/methodology`);
    const body = (await response.json()) as { stats: { code: string; name: string }[] };
    for (const stat of body.stats) {
      expect(STAT_META[stat.code as keyof typeof STAT_META]?.name).toBe(stat.name);
    }
  });
});
