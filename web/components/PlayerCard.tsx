import { buildFrameSvg, buildPortraitSvg, LAYOUT, starPoints, svgToInlineUri } from '@/lib/card-art';
import { cardHandle, handleFontSize } from '@/lib/format';
import type { Card, Theme } from '@/lib/types';

/**
 * The shield card, in the page.
 *
 * Geometry comes from `LAYOUT` in `lib/card-art`, the same constants the PNG
 * renderer uses, and every position is an absolute offset scaled by
 * `width / 512`. Percentages are deliberately avoided: mixing them with a scale
 * factor makes the layout drift as the card shrinks, which is exactly the bug
 * this replaced.
 */

const STAT_ORDER = ['DRV', 'GUN', 'STL', 'HST', 'RPT', 'CHA'] as const;

const CARD_W = 512;
const CARD_H = 775;

export interface PlayerCardProps {
  card: Card;
  theme: Theme;
  /** Rendered width in pixels. Height follows the 512:775 ratio. */
  width?: number;
  className?: string;
  /** Drop the archetype line, for small thumbnails. */
  compact?: boolean;
  priority?: boolean;
}

export function PlayerCard({
  card,
  theme,
  width = 512,
  className = '',
  compact = false,
  priority = false,
}: PlayerCardProps) {
  const scale = width / CARD_W;
  const px = (n: number) => n * scale;
  const { profile } = card;
  const topLanguage = (card.languages?.top ?? profile.top_language ?? 'Polyglot').toUpperCase();

  const altText =
    `${profile.login}: rating ${card.rating} out of 99, ${card.tier} tier, ` +
    `${card.tier_stars} of 5 stars, archetype ${card.archetype}. Stats — ` +
    STAT_ORDER.map((code) => `${code} ${card.stats[code] ?? 0}`).join(', ') +
    `. Top language ${topLanguage}.`;

  return (
    <figure
      className={`relative select-none ${className}`}
      style={{ width, height: width * (CARD_H / CARD_W) }}
      role="img"
      aria-label={altText}
    >
      {/* Frame: shield, border, inner line, texture and stat dividers. */}
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-contain bg-center bg-no-repeat"
        style={{ backgroundImage: svgToInlineUri(buildFrameSvg(theme)) }}
      />

      <div aria-hidden="true" className="absolute inset-0">
        {/* Watermark */}
        <div
          className="absolute flex w-full justify-center font-display font-bold"
          style={{
            top: px(LAYOUT.watermark.y),
            fontSize: px(22),
            letterSpacing: px(7),
            color: theme.palette.accentSoft,
            opacity: 0.16,
          }}
        >
          {theme.labels.watermark}
        </div>

        {/* Left information panel */}
        <div
          className="absolute flex flex-col items-center"
          style={{
            left: px(LAYOUT.panel.x),
            top: px(LAYOUT.panel.y),
            width: px(LAYOUT.panel.width),
          }}
        >
          <span
            className="font-display font-bold leading-none"
            style={{ color: theme.palette.statLabel, fontSize: px(15), letterSpacing: px(2.6) }}
          >
            {theme.labels.rating}
          </span>
          <span
            className="font-display font-bold leading-none"
            style={{
              color: theme.palette.text,
              fontSize: px(62),
              textShadow: `0 0 ${px(14)}px ${theme.palette.accent}66`,
            }}
          >
            {card.rating}
          </span>

          <span
            className="font-display font-bold leading-none"
            style={{
              marginTop: px(10),
              color: theme.palette.statLabel,
              fontSize: px(12),
              letterSpacing: px(2),
            }}
          >
            {theme.labels.number}
          </span>
          <span
            className="font-display font-bold leading-none"
            style={{ color: theme.palette.text, fontSize: px(26) }}
          >
            {String(profile.player_number).padStart(2, '0')}
          </span>

          <svg
            viewBox="0 0 120 24"
            width={px(120)}
            height={px(24)}
            style={{ marginTop: px(12) }}
            aria-hidden="true"
          >
            {Array.from({ length: 5 }, (_, i) => (
              <polygon
                key={i}
                points={starPoints(12 + i * 24, 12, 10)}
                fill={i < card.tier_stars ? theme.palette.starOn : theme.palette.starOff}
              />
            ))}
          </svg>

          <span
            className="text-center font-display font-bold uppercase leading-tight"
            style={{
              marginTop: px(10),
              color: theme.palette.accentSoft,
              fontSize: px(13),
              letterSpacing: px(1.3),
            }}
          >
            {card.tier}
          </span>
        </div>

        {/* Portrait */}
        <div
          className="absolute bg-contain bg-center bg-no-repeat"
          style={{
            left: px(LAYOUT.portrait.x),
            top: px(LAYOUT.portrait.y),
            width: px(LAYOUT.portrait.size),
            height: px(LAYOUT.portrait.size),
            backgroundImage: svgToInlineUri(buildPortraitSvg(theme)),
          }}
        >
          {profile.avatar_url ? (
            <>
              <div
                className="absolute overflow-hidden rounded-full"
                style={{
                  left: px(22),
                  top: px(22),
                  width: px(198),
                  height: px(198),
                  // Duotone: strip the avatar's own colour, then tint it to the
                  // livery, so photos, logos and identicons all sit together.
                  filter: 'grayscale(1) contrast(1.05)',
                  mixBlendMode: 'luminosity',
                  opacity: 0.9,
                }}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={profile.avatar_url}
                  alt=""
                  width={198}
                  height={198}
                  className="h-full w-full object-cover"
                  loading={priority ? 'eager' : 'lazy'}
                  decoding="async"
                />
              </div>
              <div
                className="absolute rounded-full"
                style={{
                  left: px(22),
                  top: px(22),
                  width: px(198),
                  height: px(198),
                  background: `linear-gradient(165deg, ${theme.portrait.duotoneLight}73, ${theme.portrait.duotoneDark}cc)`,
                  mixBlendMode: 'color',
                }}
              />
            </>
          ) : (
            <svg
              viewBox="0 0 198 198"
              className="absolute"
              style={{ left: px(22), top: px(22), width: px(198), height: px(198) }}
              aria-hidden="true"
            >
              <defs>
                <clipPath id={`sigil-sil-${profile.login}`}>
                  <circle cx="99" cy="99" r="99" />
                </clipPath>
              </defs>
              <g
                clipPath={`url(#sigil-sil-${profile.login})`}
                fill={theme.portrait.duotoneDark}
                fillOpacity="0.85"
              >
                <circle cx="99" cy="78" r="34" />
                <path d="M25 198 C 25 148 58 123 99 123 C 140 123 173 148 173 198 Z" />
              </g>
            </svg>
          )}
        </div>

        {/* Handle and crew line */}
        <div
          className="absolute flex w-full flex-col items-center"
          style={{ top: px(LAYOUT.handle.y) }}
        >
          <span
            className="font-display font-bold uppercase leading-none"
            style={{
              color: theme.palette.text,
              fontSize: px(handleFontSize(profile.login, 46)),
              letterSpacing: px(0.8),
            }}
          >
            {cardHandle(profile.login)}
          </span>
          <span
            className="font-display font-medium uppercase leading-none"
            style={{
              marginTop: px(8),
              color: theme.palette.accentWarm,
              fontSize: px(13),
              letterSpacing: px(2.6),
            }}
          >
            — {topLanguage} {theme.labels.crewSuffix} —
          </span>
          {!compact ? (
            <span
              className="font-body font-semibold uppercase leading-none"
              style={{
                marginTop: px(8),
                color: theme.palette.textMuted,
                fontSize: px(11),
                letterSpacing: px(1.8),
              }}
            >
              {card.archetype}
            </span>
          ) : null}
        </div>

        {/* Stat grid: two rows of three, matching the dividers in the frame. */}
        <div
          className="absolute flex flex-col"
          style={{
            left: px(LAYOUT.grid.x),
            top: px(LAYOUT.grid.y),
            width: px(LAYOUT.grid.width),
          }}
        >
          {[STAT_ORDER.slice(0, 3), STAT_ORDER.slice(3, 6)].map((row, rowIndex) => (
            <div key={rowIndex} className="flex flex-row">
              {row.map((code) => (
                <div
                  key={code}
                  className="flex flex-col items-center justify-center"
                  style={{
                    width: px(LAYOUT.grid.cellWidth),
                    height: px(LAYOUT.grid.cellHeight),
                  }}
                >
                  <span
                    className="font-display font-bold leading-none"
                    style={{ color: theme.palette.statValue, fontSize: px(32) }}
                  >
                    {card.stats[code] ?? 0}
                  </span>
                  <span
                    className="font-display font-bold leading-none"
                    style={{
                      marginTop: px(4),
                      color: theme.palette.statLabel,
                      fontSize: px(12),
                      letterSpacing: px(2),
                    }}
                  >
                    {code}
                  </span>
                </div>
              ))}
            </div>
          ))}
        </div>

        {/* Footer */}
        <div
          className="absolute flex items-end justify-between"
          style={{
            left: px(LAYOUT.footer.x),
            bottom: px(LAYOUT.footer.bottom),
            width: px(LAYOUT.footer.width),
          }}
        >
          <span
            className="font-body font-semibold"
            style={{ color: theme.palette.text, fontSize: px(14) }}
          >
            @{profile.login}
          </span>
          <span
            className="font-display font-bold uppercase"
            style={{
              color: theme.palette.accentSoft,
              fontSize: px(10),
              letterSpacing: px(3),
              opacity: 0.72,
            }}
          >
            {theme.labels.brand}
          </span>
        </div>
      </div>
    </figure>
  );
}
