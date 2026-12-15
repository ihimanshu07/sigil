/**
 * GET /card/{username}.png
 *
 * Renders the card server-side with Satori (JSX → SVG) and resvg (SVG → PNG),
 * both of which `next/og`'s ImageResponse wraps.
 *
 * Caching: the response is immutable for the life of a snapshot, so it carries
 * a long `max-age` plus `stale-while-revalidate`. The ETag is derived from the
 * snapshot timestamp, theme and size, which means a CDN re-fetches exactly when
 * the score changes and not before.
 *
 * Query parameters:
 *   theme  livery slug          (default: neon-sunset)
 *   size   card | social | portrait
 */

import { ImageResponse } from 'next/og';
import type { NextRequest } from 'next/server';

import { CardArtwork, PortraitLayout, SocialLayout } from '@/components/card-og';
import { getCard, scout, SigilApiError } from '@/lib/api';
import { CARD_SIZES, type CardSizeKey } from '@/lib/card-art';
import { loadFonts } from '@/lib/fonts';
import { loadTheme } from '@/lib/theme';
import type { Card, Theme } from '@/lib/types';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

const CACHE_SECONDS = Number(process.env.CARD_CACHE_MAX_AGE ?? 3600);
const SWR_SECONDS = Number(process.env.CARD_STALE_WHILE_REVALIDATE ?? 86400);

function resolveSize(value: string | null): CardSizeKey {
  if (value === 'social' || value === 'portrait' || value === 'card') return value;
  return 'card';
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ username: string }> },
) {
  const { username: raw } = await context.params;
  const login = raw.replace(/\.png$/i, '');
  const url = new URL(request.url);
  const sizeKey = resolveSize(url.searchParams.get('size'));
  const themeSlug = url.searchParams.get('theme');
  const { width, height } = CARD_SIZES[sizeKey];

  let card: Card;
  try {
    // Prefer the stored card; fall back to a live scout the first time a
    // README embeds a profile nobody has looked at yet.
    card = await getCard(login, themeSlug ?? undefined).catch(async (error) => {
      if (error instanceof SigilApiError && error.status === 404) return scout(login);
      throw error;
    });
  } catch (error) {
    return placeholder(login, error, { width, height });
  }

  const [theme, fonts] = await Promise.all([loadTheme(themeSlug), loadFonts()]);

  const element =
    sizeKey === 'social' ? (
      <SocialLayout card={card} theme={theme} width={width} height={height} />
    ) : sizeKey === 'portrait' ? (
      <PortraitLayout card={card} theme={theme} width={width} height={height} />
    ) : (
      <CardFrame card={card} theme={theme} width={width} height={height} />
    );

  const response = new ImageResponse(element, { width, height, fonts });
  response.headers.set(
    'Cache-Control',
    `public, max-age=${CACHE_SECONDS}, s-maxage=${CACHE_SECONDS}, stale-while-revalidate=${SWR_SECONDS}`,
  );
  response.headers.set('ETag', `W/"${card.computed_at}-${theme.slug}-${sizeKey}"`);
  response.headers.set('Content-Disposition', `inline; filename="${login}-sigil-${sizeKey}.png"`);
  return response;
}

/** The bare shield on a transparent-looking backdrop, for the 512×775 size. */
function CardFrame({ card, theme, width, height }: { card: Card; theme: Theme; width: number; height: number }) {
  return (
    <div
      style={{
        width,
        height,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: theme.palette.bg,
      }}
    >
      <CardArtwork card={card} theme={theme} scale={width / 512} />
    </div>
  );
}

/**
 * A readable image for the failure cases, so an embedded card never turns into
 * a broken-image icon in somebody's README.
 */
async function placeholder(login: string, error: unknown, size: { width: number; height: number }) {
  const [theme, fonts] = await Promise.all([loadTheme(null), loadFonts()]);
  const message =
    error instanceof SigilApiError
      ? error.message
      : 'This card could not be rendered right now.';

  const response = new ImageResponse(
    (
      <div
        style={{
          width: size.width,
          height: size.height,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 18,
          padding: 64,
          backgroundColor: theme.palette.bg,
          textAlign: 'center',
        }}
      >
        <div
          style={{
            fontFamily: 'Oswald',
            fontWeight: 700,
            fontSize: 20,
            letterSpacing: 6,
            color: theme.palette.accentWarm,
          }}
        >
          SIGIL
        </div>
        <div style={{ fontFamily: 'Oswald', fontWeight: 700, fontSize: 40, color: theme.palette.text }}>
          {`@${login}`}
        </div>
        <div
          style={{
            fontFamily: 'Barlow',
            fontWeight: 400,
            fontSize: 20,
            color: theme.palette.textMuted,
            maxWidth: size.width - 160,
          }}
        >
          {message}
        </div>
      </div>
    ),
    { width: size.width, height: size.height, fonts },
  );
  // Short cache: the underlying problem is usually temporary.
  response.headers.set('Cache-Control', 'public, max-age=60');
  return response;
}
