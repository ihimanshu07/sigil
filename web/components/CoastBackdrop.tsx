/**
 * The landing page's atmosphere: a coast road at dusk.
 *
 * A sun bloom sits behind the card fan on the right, a horizon line cuts the
 * frame, and a perspective road runs away from the viewer into it, with palm
 * silhouettes on the verge. All of it is absolutely positioned decoration, so
 * it never adds scroll height and never takes a pointer event, and it is
 * hidden from assistive technology.
 *
 * It fades out under `prefers-reduced-motion` only in the sense that nothing
 * here moves in the first place — it is a still image built from CSS and one
 * small SVG.
 */

export function CoastBackdrop() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-0 overflow-hidden">
      {/* base grade: warm on the right where the sun sits, cooling to deep
          violet on the left behind the type */}
      <div
        className="absolute inset-0"
        style={{
          background:
            'radial-gradient(90% 70% at 78% 18%, rgba(255, 122, 176, 0.16), transparent 58%),' +
            'radial-gradient(70% 55% at 86% 30%, rgba(255, 154, 60, 0.13), transparent 62%),' +
            'radial-gradient(80% 70% at 6% -10%, rgba(58, 26, 92, 0.55), transparent 62%)',
        }}
      />

      {/* the sun, low and wide behind the deck */}
      <div
        className="absolute hidden lg:block"
        style={{
          right: '8%',
          top: '6%',
          width: '30rem',
          height: '30rem',
          borderRadius: '50%',
          background:
            'radial-gradient(closest-side, rgba(255, 209, 102, 0.20), rgba(255, 61, 139, 0.10) 52%, transparent 74%)',
        }}
      />

      {/* horizon */}
      <div
        className="absolute inset-x-0"
        style={{
          bottom: '26%',
          height: 1,
          background:
            'linear-gradient(90deg, transparent, rgba(255, 154, 60, 0.42), rgba(255, 61, 139, 0.30), transparent)',
        }}
      />

      {/* the floor: a perspective grid running back to the horizon. Lines
          converge on a vanishing point above centre and the lateral bands
          compress towards it, which is what sells the depth. */}
      <svg
        className="absolute inset-x-0 bottom-0 h-[26%] w-full"
        viewBox="0 0 1000 260"
        preserveAspectRatio="none"
      >
        <defs>
          <linearGradient id="sg-floor" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#ff3d8b" stopOpacity="0" />
            <stop offset="1" stopColor="#ff3d8b" stopOpacity="0.5" />
          </linearGradient>
        </defs>

        {/* lines radiating from the vanishing point */}
        {Array.from({ length: 19 }, (_, i) => (i - 9) * 150).map((offset) => (
          <path
            key={`r-${offset}`}
            d={`M500 0 L${500 + offset} 260`}
            stroke="url(#sg-floor)"
            strokeWidth="1"
            fill="none"
          />
        ))}

        {/* lateral bands, packed tight at the horizon */}
        {Array.from({ length: 11 }, (_, i) => Math.round(260 * Math.pow((i + 1) / 11, 2.3))).map(
          (y) => (
            <rect
              key={`b-${y}`}
              x="0"
              y={y}
              width="1000"
              height="1"
              fill="#ff7ab0"
              opacity={0.06 + (y / 260) * 0.22}
            />
          ),
        )}
      </svg>

      {/* palms on the left verge, flat silhouettes */}
      <svg
        className="absolute bottom-[24%] left-[-1%] hidden h-[26%] w-[16%] lg:block"
        viewBox="0 0 200 220"
        preserveAspectRatio="xMinYMax meet"
      >
        <g fill="#1a0f2e" opacity="0.85">
          {[
            { x: 34, h: 150, s: 1 },
            { x: 96, h: 196, s: 1.18 },
          ].map(({ x, h, s }) => (
            <g key={x} transform={`translate(${x} ${220 - h})`}>
              <path d={`M0 0 q4 ${h / 2} -3 ${h}`} stroke="#1a0f2e" strokeWidth={5 * s} fill="none" />
              {[-1, 1].map((dir) =>
                [0, 1, 2].map((i) => (
                  <path
                    key={`${dir}-${i}`}
                    d={`M0 0 q ${dir * (16 + i * 9) * s} ${-6 - i * 3} ${dir * (30 + i * 13) * s} ${
                      10 + i * 11
                    }`}
                    stroke="#1a0f2e"
                    strokeWidth={4 * s}
                    fill="none"
                    strokeLinecap="round"
                  />
                )),
              )}
            </g>
          ))}
        </g>
      </svg>

      {/* a last wash so the type at the left always has a quiet field */}
      <div
        className="absolute inset-y-0 left-0 w-2/3"
        style={{
          background: 'linear-gradient(90deg, rgba(14, 8, 26, 0.72), transparent 78%)',
        }}
      />
    </div>
  );
}
