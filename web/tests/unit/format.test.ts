import { describe, expect, it } from 'vitest';

import {
  cardHandle,
  compactNumber,
  handleFontSize,
  ordinal,
  percentileLabel,
  relativeTime,
  signed,
} from '@/lib/format';

describe('compactNumber', () => {
  it('leaves small integers alone', () => {
    expect(compactNumber(0)).toBe('0');
    expect(compactNumber(999)).toBe('999');
  });

  it('abbreviates thousands and millions without trailing zeros', () => {
    expect(compactNumber(1000)).toBe('1k');
    expect(compactNumber(1500)).toBe('1.5k');
    expect(compactNumber(1_000_000)).toBe('1M');
    expect(compactNumber(2_350_000)).toBe('2.4M');
  });

  it('keeps one decimal for small fractions', () => {
    expect(compactNumber(0.5)).toBe('0.5');
  });

  it('survives rubbish rather than printing NaN on a card', () => {
    expect(compactNumber(Number.NaN)).toBe('0');
    expect(compactNumber(Number.POSITIVE_INFINITY)).toBe('0');
  });
});

describe('percentileLabel', () => {
  it('reads as "top n%"', () => {
    expect(percentileLabel(0.9)).toBe('top 10%');
    expect(percentileLabel(0.5)).toBe('top 50%');
    expect(percentileLabel(0.04)).toBe('bottom 4%');
    expect(percentileLabel(0)).toBe('bottom 1%');
  });

  it('never claims top 0%', () => {
    expect(percentileLabel(1)).toBe('top 1%');
  });

  it('shows an em dash when there is no percentile', () => {
    expect(percentileLabel(null)).toBe('—');
    expect(percentileLabel(undefined)).toBe('—');
  });
});

describe('ordinal', () => {
  it('handles the teens', () => {
    expect(ordinal(11)).toBe('11th');
    expect(ordinal(12)).toBe('12th');
    expect(ordinal(13)).toBe('13th');
    expect(ordinal(111)).toBe('111th');
  });

  it('handles the rest', () => {
    expect(ordinal(1)).toBe('1st');
    expect(ordinal(2)).toBe('2nd');
    expect(ordinal(3)).toBe('3rd');
    expect(ordinal(4)).toBe('4th');
    expect(ordinal(21)).toBe('21st');
  });
});

describe('relativeTime', () => {
  it('describes recent instants', () => {
    const now = new Date().toISOString();
    expect(relativeTime(now)).toBe('just now');
    expect(relativeTime(new Date(Date.now() - 5 * 60_000).toISOString())).toBe('5 min ago');
    expect(relativeTime(new Date(Date.now() - 3 * 3_600_000).toISOString())).toBe('3h ago');
    expect(relativeTime(new Date(Date.now() - 3 * 86_400_000).toISOString())).toBe('3d ago');
  });

  it('degrades to "recently" rather than "Invalid Date"', () => {
    expect(relativeTime('not a date')).toBe('recently');
  });
});

describe('signed', () => {
  it('prefixes gains with a plus', () => {
    expect(signed(4)).toBe('+4');
    expect(signed(0)).toBe('0');
    expect(signed(-4)).toBe('-4');
  });
});

describe('card handle fitting', () => {
  it('upper-cases and leaves short handles whole', () => {
    expect(cardHandle('torvalds')).toBe('TORVALDS');
  });

  it('truncates rather than wrapping, because the card has fixed geometry', () => {
    const long = cardHandle('averyveryverylonghandle');
    expect(long).toHaveLength(14);
    expect(long.endsWith('…')).toBe(true);
  });

  it('shrinks the type as the handle grows, monotonically', () => {
    const sizes = ['abc', 'abcdefghij', 'abcdefghijklm', 'abcdefghijklmnopqrst'].map((h) =>
      handleFontSize(h),
    );
    for (let i = 1; i < sizes.length; i += 1) {
      expect(sizes[i]!).toBeLessThan(sizes[i - 1]!);
    }
  });
});
