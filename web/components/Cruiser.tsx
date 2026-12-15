/**
 * The cruiser: a side-profile sports car that wears the active livery.
 *
 * Drawn in profile rather than plan view — at the ~200px this renders at, a
 * top-down car reads as a pod, while a silhouette with wheels, a greenhouse
 * and a roofline is unmistakable.
 *
 * Original geometry. One `paint` colour drives the whole thing: the body
 * gradient is built on `currentColor`, so changing the livery repaints the car
 * without touching a path. Purely decorative, so it is hidden from assistive
 * technology.
 */

import { useId } from 'react';

export function Cruiser({
  paint,
  trim,
  glass = '#0d0718',
  className,
}: {
  /** The body colour; everything else is derived from it. */
  paint: string;
  /** Lamps, brake callipers and the beltline, usually the livery's warm accent. */
  trim: string;
  /** Window tint. */
  glass?: string;
  className?: string;
}) {
  const raw = useId();
  const id = raw.replace(/[^a-zA-Z0-9_-]/g, '');

  const WHEEL = [
    { cx: 126, cy: 126 },
    { cx: 330, cy: 126 },
  ];

  return (
    <svg viewBox="0 0 440 170" aria-hidden="true" className={className} style={{ color: paint }}>
      <defs>
        {/* Sky above, ground below: bright along the shoulder, dark in the
            sill, which is what makes a flat shape look like sheet metal. */}
        <linearGradient id={`${id}-body`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.55" />
          <stop offset="0.16" stopColor="currentColor" />
          <stop offset="0.62" stopColor="currentColor" />
          <stop offset="0.88" stopColor="#07050c" />
          <stop offset="1" stopColor="#07050c" />
        </linearGradient>
        <linearGradient id={`${id}-glass`} x1="0" y1="0" x2="0.6" y2="1">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.4" />
          <stop offset="0.45" stopColor={glass} stopOpacity="0.92" />
          <stop offset="1" stopColor={glass} />
        </linearGradient>
        <radialGradient id={`${id}-tyre`} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0.52" stopColor="#1a1922" />
          <stop offset="0.56" stopColor="#0a0910" />
          <stop offset="1" stopColor="#05050a" />
        </radialGradient>
        <linearGradient id={`${id}-ground`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor={paint} stopOpacity="0" />
          <stop offset="0.5" stopColor={paint} stopOpacity="0.45" />
          <stop offset="1" stopColor={paint} stopOpacity="0" />
        </linearGradient>
      </defs>

      {/* the shell: long bonnet, raked screen, fastback roof dropping to a
          cut-off tail */}
      <path
        d="M58 116
           C 58 104, 62 96, 76 93
           L 118 85
           C 146 60, 178 50, 214 49
           C 252 48, 282 60, 300 78
           L 346 90
           C 378 95, 398 102, 410 111
           C 416 116, 415 124, 409 128
           L 396 133
           L 72 133
           C 62 132, 58 126, 58 116
           Z"
        fill={`url(#${id}-body)`}
        stroke={paint}
        strokeOpacity="0.5"
        strokeWidth="1.5"
      />

      {/* greenhouse */}
      <path
        d="M136 85
           C 160 64, 186 56, 214 55
           C 244 54, 268 63, 284 78
           Z"
        fill={`url(#${id}-glass)`}
      />
      {/* door pillar splitting screen from side glass */}
      <path d="M206 55 L 198 85" stroke={paint} strokeOpacity="0.85" strokeWidth="3" />

      {/* beltline running the length of the car */}
      <path
        d="M64 100 C 140 92, 250 90, 352 96 L 404 110"
        stroke={trim}
        strokeOpacity="0.7"
        strokeWidth="2"
        fill="none"
      />
      {/* sill shadow */}
      <path d="M86 128 L 376 128" stroke="#07050c" strokeOpacity="0.55" strokeWidth="5" />

      {/* door shut line and handle */}
      <path d="M196 88 C 200 104, 200 112, 198 124" stroke="#07050c" strokeOpacity="0.4" strokeWidth="1.6" fill="none" />
      <rect x="168" y="100" width="16" height="4" rx="2" fill="#07050c" opacity="0.5" />

      {/* front intake and headlamp */}
      <path d="M382 118 L 406 121 L 404 127 L 380 126 Z" fill="#07050c" opacity="0.6" />
      <path d="M368 101 L 396 108 L 392 114 L 366 108 Z" fill={trim} />
      {/* tail lamp */}
      <rect x="59" y="102" width="12" height="7" rx="3" fill={trim} />

      {/* rear haunch over the back wheel */}
      <path
        d="M96 92 C 110 80, 146 78, 162 88"
        stroke="#07050c"
        strokeOpacity="0.3"
        strokeWidth="2"
        fill="none"
      />

      {/* wheels: arch, tyre, dished rim */}
      {WHEEL.map(({ cx, cy }) => (
        <g key={cx}>
          <path
            d={`M${cx - 34} ${cy + 7} A 34 34 0 0 1 ${cx + 34} ${cy + 7}`}
            fill="none"
            stroke="#07050c"
            strokeOpacity="0.55"
            strokeWidth="3"
          />
          <circle cx={cx} cy={cy} r={28} fill={`url(#${id}-tyre)`} />
          <circle cx={cx} cy={cy} r={16} fill="#2b2a36" />
          <circle cx={cx} cy={cy} r={16} fill="none" stroke={trim} strokeOpacity="0.55" strokeWidth="1.5" />
          {/* five spokes */}
          {[0, 72, 144, 216, 288].map((deg) => (
            <rect
              key={deg}
              x={cx - 1.6}
              y={cy - 15}
              width={3.2}
              height={13}
              rx={1.6}
              fill="#5d5b6b"
              transform={`rotate(${deg} ${cx} ${cy})`}
            />
          ))}
          <circle cx={cx} cy={cy} r={4} fill={trim} />
        </g>
      ))}

      {/* contact shadow */}
      <rect x="54" y="150" width="340" height="3" rx="1.5" fill={`url(#${id}-ground)`} />
    </svg>
  );
}
