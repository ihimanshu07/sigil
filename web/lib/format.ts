/** Small display helpers shared by the page and the renderers. */

export function compactNumber(value: number): string {
  if (!Number.isFinite(value)) return '0';
  const abs = Math.abs(value);
  if (abs >= 1_000_000) return `${(value / 1_000_000).toFixed(1).replace(/\.0$/, '')}M`;
  if (abs >= 1_000) return `${(value / 1_000).toFixed(1).replace(/\.0$/, '')}k`;
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

/**
 * "top 12%" or "bottom 4%" from a 0..1 percentile.
 *
 * Everything used to read as "top N%", which made the bottom of the field
 * sound like praise — an empty profile scored "top 100%". Below the median the
 * label flips, so a weak placing reads as one.
 */
export function percentileLabel(percentile: number | null | undefined): string {
  if (percentile === null || percentile === undefined) return '—';
  if (percentile < 0.5) return `bottom ${Math.max(1, Math.round(percentile * 100))}%`;
  return `top ${Math.max(1, Math.round((1 - percentile) * 100))}%`;
}

export function ordinal(n: number): string {
  const rem100 = n % 100;
  if (rem100 >= 11 && rem100 <= 13) return `${n}th`;
  switch (n % 10) {
    case 1:
      return `${n}st`;
    case 2:
      return `${n}nd`;
    case 3:
      return `${n}rd`;
    default:
      return `${n}th`;
  }
}

export function relativeTime(iso: string): string {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return 'recently';
  const seconds = Math.round((Date.now() - then) / 1000);
  if (seconds < 60) return 'just now';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  if (days < 7) return `${days}d ago`;
  const weeks = Math.round(days / 7);
  if (weeks < 5) return `${weeks}w ago`;
  return new Date(iso).toLocaleDateString(undefined, { month: 'short', year: 'numeric' });
}

export function signed(value: number): string {
  return value > 0 ? `+${value}` : String(value);
}

/**
 * Shorten a handle for the card's centre line.
 * Long handles are truncated rather than wrapped, because the card's type size
 * is fixed by the layout and wrapping would push the stat grid off the shield.
 */
export function cardHandle(login: string, max = 14): string {
  const upper = login.toUpperCase();
  return upper.length <= max ? upper : `${upper.slice(0, max - 1)}…`;
}

/** Type size that keeps a handle inside the card's centre line. */
export function handleFontSize(login: string, base = 46): number {
  const length = login.length;
  if (length <= 9) return base;
  if (length <= 12) return base - 7;
  if (length <= 15) return base - 13;
  return base - 18;
}
