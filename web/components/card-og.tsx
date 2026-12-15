/**
 * The card as Satori-compatible JSX.
 *
 * Satori implements a subset of CSS: flexbox only, no `filter`, no
 * `mixBlendMode`, no `clip-path`. The shield geometry and the sunset portrait
 * are therefore supplied as SVG background images from `lib/card-art` — the
 * same generators the in-page component uses — and only the type and the stat
 * grid are laid out here.
 */

import {
  buildBackdropSvg,
  buildFrameSvg,
  buildPortraitSvg,
  buildStarsSvg,
  LAYOUT,
  svgToDataUri,
} from '@/lib/card-art';
import { cardHandle, handleFontSize } from '@/lib/format';
import type { Card, Theme } from '@/lib/types';

const STAT_ORDER = ['DRV', 'GUN', 'STL', 'HST', 'RPT', 'CHA'] as const;

const CARD_W = 512;
const CARD_H = 775;

/** Original silhouette used when a profile has no avatar. */
function silhouetteSvg(theme: Theme): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="198" height="198" viewBox="0 0 198 198" fill="none">
  <defs><clipPath id="s"><circle cx="99" cy="99" r="99"/></clipPath></defs>
  <g clip-path="url(#s)" fill="${theme.portrait.duotoneDark}" fill-opacity="0.85">
    <circle cx="99" cy="78" r="34"/>
    <path d="M25 198 C 25 148 58 123 99 123 C 140 123 173 148 173 198 Z"/>
  </g>
</svg>`;
}

/** The shield itself, drawn at `scale` times the 512×775 reference size. */
export function CardArtwork({ card, theme, scale = 1 }: { card: Card; theme: Theme; scale?: number }) {
  const { profile } = card;
  const w = CARD_W * scale;
  const h = CARD_H * scale;
  const px = (n: number) => n * scale;
  const topLanguage = (card.languages?.top ?? profile.top_language ?? 'Polyglot').toUpperCase();

  return (
    <div
      style={{
        position: 'relative',
        display: 'flex',
        width: w,
        height: h,
        backgroundImage: `url("${svgToDataUri(buildFrameSvg(theme, { width: CARD_W, height: CARD_H }))}")`,
        backgroundSize: `${w}px ${h}px`,
        backgroundRepeat: 'no-repeat',
      }}
    >
      {/* Watermark. Kept in JSX, not in the frame SVG: resvg rasterises that
          SVG without the fonts Satori has loaded, and the text would vanish. */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          top: px(LAYOUT.watermark.y),
          width: w,
          display: 'flex',
          justifyContent: 'center',
          fontFamily: 'Oswald',
          fontWeight: 700,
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
        style={{
          position: 'absolute',
          left: px(28),
          top: px(98),
          width: px(108),
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
        }}
      >
        <div
          style={{ display: 'flex',
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: px(15),
            letterSpacing: px(2.6),
            color: theme.palette.statLabel,
          }}
        >
          {theme.labels.rating}
        </div>
        <div
          style={{ display: 'flex',
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: px(62),
            lineHeight: 1,
            color: theme.palette.text,
          }}
        >
          {card.rating}
        </div>
        <div
          style={{ display: 'flex',
            marginTop: px(10),
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: px(12),
            letterSpacing: px(2),
            color: theme.palette.statLabel,
          }}
        >
          {theme.labels.number}
        </div>
        <div
          style={{ display: 'flex',
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: px(26),
            lineHeight: 1,
            color: theme.palette.text,
          }}
        >
          {String(profile.player_number).padStart(2, '0')}
        </div>
        {/* Satori renders raw <img> only; next/image is not available here. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={svgToDataUri(buildStarsSvg(theme, card.tier_stars, 5, 16))}
          width={px(120)}
          height={px(24)}
          style={{ display: 'flex', marginTop: px(12) }}
          alt=""
        />
        <div
          style={{ display: 'flex',
            marginTop: px(10),
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: px(13),
            letterSpacing: px(1.3),
            color: theme.palette.accentSoft,
            textTransform: 'uppercase',
          }}
        >
          {card.tier}
        </div>
      </div>

      {/* Portrait medallion */}
      <div
        style={{
          position: 'absolute',
          left: px(LAYOUT.portrait.x),
          top: px(LAYOUT.portrait.y),
          width: px(LAYOUT.portrait.size),
          height: px(LAYOUT.portrait.size),
          display: 'flex',
          backgroundImage: `url("${svgToDataUri(buildPortraitSvg(theme))}")`,
          backgroundSize: `${px(242)}px ${px(242)}px`,
        }}
      >
        {profile.avatar_url ? (
          <div
            style={{
              position: 'absolute',
              left: px(22),
              top: px(22),
              width: px(198),
              height: px(198),
              display: 'flex',
              borderRadius: px(99),
              overflow: 'hidden',
            }}
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={profile.avatar_url}
              width={px(198)}
              height={px(198)}
              style={{ display: 'flex', objectFit: 'cover', opacity: 0.78 }}
              alt=""
            />
            {/* Satori has no blend modes, so the duotone is approximated with
                two translucent tints over the avatar. */}
            <div
              style={{
                position: 'absolute',
                inset: 0,
                display: 'flex',
                backgroundImage: `linear-gradient(165deg, ${theme.portrait.duotoneLight}73, ${theme.portrait.duotoneDark}cc)`,
              }}
            />
          </div>
        ) : (
          <div
            style={{
              position: 'absolute',
              left: px(22),
              top: px(22),
              width: px(198),
              height: px(198),
              display: 'flex',
              alignItems: 'flex-end',
              justifyContent: 'center',
              borderRadius: px(99),
              overflow: 'hidden',
            }}
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={svgToDataUri(silhouetteSvg(theme))}
              width={px(198)}
              height={px(198)}
              alt=""
            />
          </div>
        )}
      </div>

      {/* Handle and crew line */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          top: px(LAYOUT.handle.y),
          width: w,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
        }}
      >
        <div
          style={{ display: 'flex',
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: px(handleFontSize(profile.login, 46)),
            lineHeight: 1,
            color: theme.palette.text,
            textTransform: 'uppercase',
          }}
        >
          {cardHandle(profile.login)}
        </div>
        <div
          style={{ display: 'flex',
            marginTop: px(8),
            fontFamily: 'Oswald',
            fontWeight: 500,
            fontSize: px(13),
            letterSpacing: px(2.6),
            color: theme.palette.accentWarm,
          }}
        >
          {`— ${topLanguage} ${theme.labels.crewSuffix} —`}
        </div>
        <div
          style={{ display: 'flex',
            marginTop: px(8),
            fontFamily: 'Barlow',
            fontWeight: 600,
            fontSize: px(11),
            letterSpacing: px(1.8),
            color: theme.palette.textMuted,
            textTransform: 'uppercase',
          }}
        >
          {card.archetype}
        </div>
      </div>

      {/* Stat grid: two explicit rows of three.
          Not flex-wrap — three cells whose widths sum to the container can
          still wrap on a sub-pixel rounding difference once the card is
          scaled, which drops CHA onto a third row and collides with the
          footer. Two fixed rows cannot do that. */}
      <div
        style={{
          position: 'absolute',
          left: px(LAYOUT.grid.x),
          top: px(LAYOUT.grid.y),
          width: px(LAYOUT.grid.width),
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        {[STAT_ORDER.slice(0, 3), STAT_ORDER.slice(3, 6)].map((row, rowIndex) => (
          <div key={rowIndex} style={{ display: 'flex', flexDirection: 'row' }}>
            {row.map((code) => (
              <div
                key={code}
                style={{
                  width: px(LAYOUT.grid.cellWidth),
                  height: px(LAYOUT.grid.cellHeight),
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    fontFamily: 'Oswald',
                    fontWeight: 700,
                    fontSize: px(32),
                    lineHeight: 1,
                    color: theme.palette.statValue,
                  }}
                >
                  {card.stats[code] ?? 0}
                </div>
                <div
                  style={{
                    display: 'flex',
                    marginTop: px(4),
                    fontFamily: 'Oswald',
                    fontWeight: 700,
                    fontSize: px(12),
                    letterSpacing: px(2),
                    color: theme.palette.statLabel,
                  }}
                >
                  {code}
                </div>
              </div>
            ))}
          </div>
        ))}
      </div>

      {/* Footer */}
      <div
        style={{
          position: 'absolute',
          left: px(LAYOUT.footer.x),
          bottom: px(LAYOUT.footer.bottom),
          width: px(LAYOUT.footer.width),
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-end',
        }}
      >
        <div
          style={{ display: 'flex',
            fontFamily: 'Barlow',
            fontWeight: 600,
            fontSize: px(14),
            color: theme.palette.text,
          }}
        >
          {`@${profile.login}`}
        </div>
        <div
          style={{ display: 'flex',
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: px(10),
            letterSpacing: px(3),
            color: theme.palette.accentSoft,
            opacity: 0.72,
          }}
        >
          {theme.labels.brand}
        </div>
      </div>
    </div>
  );
}

/** Landscape share image: shield on the left, summary on the right. */
export function SocialLayout({ card, theme, width, height }: { card: Card; theme: Theme; width: number; height: number }) {
  const scale = (height * 0.86) / CARD_H;
  return (
    <div
      style={{
        width,
        height,
        display: 'flex',
        alignItems: 'center',
        gap: 56,
        padding: 48,
        backgroundColor: theme.palette.bg,
        backgroundImage: `url("${svgToDataUri(buildBackdropSvg(theme, { width, height }))}")`,
        backgroundSize: `${width}px ${height}px`,
      }}
    >
      <CardArtwork card={card} theme={theme} scale={scale} />
      <SummaryColumn card={card} theme={theme} width={width - CARD_W * scale - 152} />
    </div>
  );
}

/** Portrait share image: shield above, summary below. */
export function PortraitLayout({ card, theme, width, height }: { card: Card; theme: Theme; width: number; height: number }) {
  const scale = (height * 0.68) / CARD_H;
  return (
    <div
      style={{
        width,
        height,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 36,
        padding: 48,
        backgroundColor: theme.palette.bg,
        backgroundImage: `url("${svgToDataUri(buildBackdropSvg(theme, { width, height }))}")`,
        backgroundSize: `${width}px ${height}px`,
      }}
    >
      <CardArtwork card={card} theme={theme} scale={scale} />
      <SummaryColumn card={card} theme={theme} width={width - 120} centred />
    </div>
  );
}

function SummaryColumn({
  card,
  theme,
  width,
  centred = false,
}: {
  card: Card;
  theme: Theme;
  width: number;
  centred?: boolean;
}) {
  return (
    <div
      style={{
        width,
        display: 'flex',
        flexDirection: 'column',
        alignItems: centred ? 'center' : 'flex-start',
        gap: 14,
      }}
    >
      <div
        style={{ display: 'flex',
          fontFamily: 'Oswald',
          fontWeight: 700,
          fontSize: 22,
          letterSpacing: 6,
          color: theme.palette.accentWarm,
        }}
      >
        {theme.labels.brand}
      </div>
      <div
        style={{ display: 'flex',
          fontFamily: 'Oswald',
          fontWeight: 700,
          fontSize: 56,
          lineHeight: 1.02,
          color: theme.palette.text,
          textAlign: centred ? 'center' : 'left',
        }}
      >
        {`@${card.profile.login}`}
      </div>
      <div
        style={{ display: 'flex',
          fontFamily: 'Barlow',
          fontWeight: 600,
          fontSize: 26,
          color: theme.palette.accentSoft,
          textAlign: centred ? 'center' : 'left',
        }}
      >
        {`${card.rating} / 99 · ${card.tier} · ${card.archetype}`}
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginTop: 8, justifyContent: centred ? 'center' : 'flex-start' }}>
        {STAT_ORDER.map((code) => (
          <div
            key={code}
            style={{
              display: 'flex',
              alignItems: 'baseline',
              gap: 7,
              paddingLeft: 14,
              paddingRight: 14,
              paddingTop: 7,
              paddingBottom: 7,
              borderRadius: 999,
              backgroundColor: `${theme.palette.panelAlt}cc`,
              borderWidth: 1,
              borderStyle: 'solid',
              borderColor: `${theme.palette.accent}4d`,
            }}
          >
            <span
              style={{ display: 'flex',
                fontFamily: 'Oswald',
                fontWeight: 700,
                fontSize: 15,
                letterSpacing: 1.6,
                color: theme.palette.statLabel,
              }}
            >
              {code}
            </span>
            <span style={{ display: 'flex', fontFamily: 'Oswald', fontWeight: 700, fontSize: 22, color: theme.palette.statValue }}>
              {card.stats[code] ?? 0}
            </span>
          </div>
        ))}
      </div>
      <div
        style={{ display: 'flex',
          marginTop: 10,
          fontFamily: 'Barlow',
          fontWeight: 400,
          fontSize: 16,
          color: theme.palette.textMuted,
          textAlign: centred ? 'center' : 'left',
        }}
      >
        Not affiliated with GitHub or any game studio.
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Head-to-head result image
// ---------------------------------------------------------------------------

export interface VersusSector {
  stat: string;
  name: string;
  a: number;
  b: number;
  winner: string;
}

/**
 * The shareable race result: both shields, the sector tally, and a bar per
 * sector. Drawn with the same palette as the cards so a timeline of Sigil
 * images reads as one set.
 */
export function VersusLayout({
  a,
  b,
  sectors,
  sectorsA,
  sectorsB,
  winner,
  cleanSweep,
  theme,
  width,
  height,
}: {
  a: Card;
  b: Card;
  sectors: VersusSector[];
  sectorsA: number;
  sectorsB: number;
  winner: string | null;
  cleanSweep: boolean;
  theme: Theme;
  width: number;
  height: number;
}) {
  const scale = (height * 0.74) / CARD_H;
  const colourA = theme.palette.accent;
  const colourB = '#17a5d6';

  return (
    <div
      style={{
        width,
        height,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 28,
        padding: 36,
        backgroundColor: theme.palette.bg,
        backgroundImage: `url("${svgToDataUri(buildBackdropSvg(theme, { width, height }))}")`,
        backgroundSize: `${width}px ${height}px`,
      }}
    >
      <CardArtwork card={a} theme={theme} scale={scale} />

      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          flex: 1,
          gap: 14,
        }}
      >
        <div
          style={{
            display: 'flex',
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: 17,
            letterSpacing: 7,
            color: theme.palette.accentWarm,
          }}
        >
          HEAD TO HEAD
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
          <span style={{ fontFamily: 'Oswald', fontWeight: 700, fontSize: 74, color: colourA }}>
            {sectorsA}
          </span>
          {/* A drawn bar rather than a dash glyph: Oswald's en dash sits low
              enough at this size to read as an underscore. */}
          <span
            style={{
              display: 'flex',
              width: 26,
              height: 5,
              borderRadius: 3,
              backgroundColor: theme.palette.textMuted,
            }}
          />
          <span style={{ fontFamily: 'Oswald', fontWeight: 700, fontSize: 74, color: colourB }}>
            {sectorsB}
          </span>
        </div>

        <div
          style={{
            display: 'flex',
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: 25,
            color: theme.palette.text,
            textAlign: 'center',
          }}
        >
          {winner ? `@${winner.toUpperCase()} WINS` : 'DEAD HEAT'}
        </div>

        {cleanSweep ? (
          <div
            style={{
              display: 'flex',
              fontFamily: 'Barlow',
              fontWeight: 600,
              fontSize: 15,
              letterSpacing: 3,
              color: theme.palette.sun,
            }}
          >
            CLEAN SWEEP
          </div>
        ) : null}

        <div style={{ display: 'flex', flexDirection: 'column', gap: 7, width: '100%', marginTop: 4 }}>
          {sectors.map((sector) => {
            const span = Math.max(1, sector.a + sector.b);
            return (
              <div key={sector.stat} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span
                  style={{
                    display: 'flex',
                    width: 38,
                    fontFamily: 'Oswald',
                    fontWeight: 700,
                    fontSize: 14,
                    color: theme.palette.statLabel,
                  }}
                >
                  {sector.stat}
                </span>
                <span
                  style={{
                    display: 'flex',
                    width: 26,
                    justifyContent: 'flex-end',
                    fontFamily: 'Oswald',
                    fontWeight: 700,
                    fontSize: 15,
                    color: sector.winner === 'a' ? colourA : theme.palette.textMuted,
                  }}
                >
                  {sector.a}
                </span>
                <div style={{ display: 'flex', flex: 1, height: 9, gap: 2 }}>
                  <div
                    style={{
                      display: 'flex',
                      width: `${(sector.a / span) * 100}%`,
                      backgroundColor: colourA,
                      borderRadius: 5,
                    }}
                  />
                  <div
                    style={{
                      display: 'flex',
                      width: `${(sector.b / span) * 100}%`,
                      backgroundColor: colourB,
                      borderRadius: 5,
                    }}
                  />
                </div>
                <span
                  style={{
                    display: 'flex',
                    width: 26,
                    fontFamily: 'Oswald',
                    fontWeight: 700,
                    fontSize: 15,
                    color: sector.winner === 'b' ? colourB : theme.palette.textMuted,
                  }}
                >
                  {sector.b}
                </span>
              </div>
            );
          })}
        </div>

        <div
          style={{
            display: 'flex',
            fontFamily: 'Barlow',
            fontWeight: 400,
            fontSize: 13,
            letterSpacing: 2,
            color: theme.palette.textMuted,
            marginTop: 2,
          }}
        >
          {`@${a.profile.login}  ·  @${b.profile.login}  ·  SIGIL`}
        </div>
      </div>

      <CardArtwork card={b} theme={theme} scale={scale} />
    </div>
  );
}
