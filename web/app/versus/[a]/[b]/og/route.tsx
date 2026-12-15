/**
 * GET /versus/{a}/{b}/og — the shareable race result, 1200×630.
 *
 * Also the OG image for the race page, so the link preview and the download
 * button produce the same picture.
 */

import { ImageResponse } from 'next/og';
import type { NextRequest } from 'next/server';

import { VersusLayout } from '@/components/card-og';
import { getVersus, SigilApiError } from '@/lib/api';
import { loadFonts } from '@/lib/fonts';
import { loadTheme } from '@/lib/theme';
import type { VersusResult } from '@/lib/types';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

const WIDTH = 1200;
const HEIGHT = 630;
const CACHE_SECONDS = Number(process.env.CARD_CACHE_MAX_AGE ?? 3600);
const SWR_SECONDS = Number(process.env.CARD_STALE_WHILE_REVALIDATE ?? 86400);

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ a: string; b: string }> },
) {
  const { a: rawA, b } = await context.params;
  const a = rawA.replace(/\.png$/i, '');
  const loginB = b.replace(/\.png$/i, '');
  const themeSlug = new URL(request.url).searchParams.get('theme');
  const [theme, fonts] = await Promise.all([loadTheme(themeSlug), loadFonts()]);

  let result: VersusResult;
  try {
    result = await getVersus(a, loginB, themeSlug ?? undefined);
  } catch (error) {
    const message =
      error instanceof SigilApiError ? error.message : 'This race could not be rendered.';
    const fallback = new ImageResponse(
      (
        <div
          style={{
            width: WIDTH,
            height: HEIGHT,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 18,
            padding: 72,
            backgroundColor: theme.palette.bg,
            textAlign: 'center',
          }}
        >
          <div style={{ fontFamily: 'Oswald', fontWeight: 700, fontSize: 20, letterSpacing: 6, color: theme.palette.accentWarm }}>
            SIGIL
          </div>
          <div style={{ fontFamily: 'Oswald', fontWeight: 700, fontSize: 48, color: theme.palette.text }}>
            {`@${a} vs @${loginB}`}
          </div>
          <div style={{ fontFamily: 'Barlow', fontWeight: 400, fontSize: 22, color: theme.palette.textMuted }}>
            {message}
          </div>
        </div>
      ),
      { width: WIDTH, height: HEIGHT, fonts },
    );
    fallback.headers.set('Cache-Control', 'public, max-age=60');
    return fallback;
  }

  const response = new ImageResponse(
    (
      <VersusLayout
        a={result.a}
        b={result.b}
        sectors={result.sectors}
        sectorsA={result.sectors_a}
        sectorsB={result.sectors_b}
        winner={result.winner}
        cleanSweep={result.clean_sweep}
        theme={theme}
        width={WIDTH}
        height={HEIGHT}
      />
    ),
    { width: WIDTH, height: HEIGHT, fonts },
  );
  response.headers.set(
    'Cache-Control',
    `public, max-age=${CACHE_SECONDS}, s-maxage=${CACHE_SECONDS}, stale-while-revalidate=${SWR_SECONDS}`,
  );
  response.headers.set(
    'ETag',
    `W/"${result.a.computed_at}-${result.b.computed_at}-${theme.slug}"`,
  );
  response.headers.set(
    'Content-Disposition',
    `inline; filename="${result.a.profile.login}-vs-${result.b.profile.login}-sigil.png"`,
  );
  return response;
}
