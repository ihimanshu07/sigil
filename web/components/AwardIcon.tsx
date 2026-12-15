/**
 * Award glyphs.
 *
 * Original line icons drawn here rather than pulled from an icon package: the
 * set is small, it keeps the bundle free of a dependency, and it means no
 * third-party artwork ships with the cards. Each path is stroked so one colour
 * controls the whole glyph.
 */

const PATHS: Record<string, string> = {
  target: 'M12 3a9 9 0 1 0 9 9 M12 7a5 5 0 1 0 5 5 M12 12 21 3 M17 3h4v4',
  'arrow-out': 'M7 17 17 7 M9 7h8v8',
  flame: 'M12 3c3 4 5 6 5 9a5 5 0 0 1-10 0c0-1.6.8-3 2-4.2 0 1.6.9 2.4 1.7 2.4 1 0 1.6-.8 1.6-2 0-1.8-.7-3.6-.3-5.2Z',
  calendar: 'M4 6h16v15H4z M4 10h16 M8 3v5 M16 3v5',
  languages: 'M3 6h9 M7.5 6v2c0 3-2 5-4.5 6 M8 11c1.2 2.2 3 3.6 4.6 4.3 M13 20l4-10 4 10 M14.5 17h5',
  eye: 'M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6-10-6-10-6Z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z',
  star: 'M12 3.5 14.7 9l6.3.9-4.5 4.4 1 6.2-5.5-2.9L6.5 20.5l1-6.2L3 9.9 9.3 9Z',
  heart: 'M12 20s-7-4.4-7-9.2A3.8 3.8 0 0 1 12 8a3.8 3.8 0 0 1 7 2.8C19 15.6 12 20 12 20Z',
  message: 'M4 5h16v11H9l-5 4Z M8 9h8 M8 12.5h5',
  'list-checks': 'M4 6.5 6 8.5 9.5 5 M4 16.5 6 18.5 9.5 15 M13 7h7 M13 17h7',
  shield: 'M12 3 20 6v6c0 4.5-3.4 7.6-8 9-4.6-1.4-8-4.5-8-9V6Z',
  crown: 'M4 18h16 M4 18 3 7l5 4 4-7 4 7 5-4-1 11',
  trophy: 'M7 4h10v5a5 5 0 0 1-10 0Z M7 6H4v2a3 3 0 0 0 3 3 M17 6h3v2a3 3 0 0 1-3 3 M10 14h4l.6 4H9.4Z M8 20h8',
  swords: 'M4 4h3l9 9-3 3-9-9Z M20 4h-3l-4 4 3 3 4-4Z M5 17l3 3 M19 17l-3 3',
  flag: 'M6 21V4 M6 4h11l-2 3.5L17 11H6',
  'trending-up': 'M3 17l6-6 4 4 7-7 M17 8h4v4',
};

export function AwardIcon({
  name,
  className = '',
  title,
}: {
  name: string;
  className?: string;
  title?: string;
}) {
  const path = PATHS[name] ?? PATHS.shield!;
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      role={title ? 'img' : 'presentation'}
      aria-hidden={title ? undefined : true}
      aria-label={title}
    >
      {title ? <title>{title}</title> : null}
      {path.split(' M').map((segment, i) => (
        <path key={i} d={i === 0 ? segment : `M${segment}`} />
      ))}
    </svg>
  );
}

/** Tier colour. Bronze/silver/gold/platinum, taken from the card palette. */
export const AWARD_TIER_COLOUR: Record<string, string> = {
  bronze: '#ff9a3c',
  silver: '#c9a7d9',
  gold: '#ffd166',
  platinum: '#ff7ab0',
};
