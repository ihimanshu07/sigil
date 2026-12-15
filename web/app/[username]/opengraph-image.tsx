/**
 * The social preview for /{username}.
 *
 * It reuses the same `SocialLayout` as /card/{username}.png?size=social, so a
 * link preview and a downloaded share image are the same picture.
 */

import { ImageResponse } from 'next/og';

import { SocialLayout } from '@/components/card-og';
import { getCard, scout, SigilApiError } from '@/lib/api';
import { CARD_SIZES } from '@/lib/card-art';
import { loadFonts } from '@/lib/fonts';
import { loadTheme } from '@/lib/theme';
import type { Card } from '@/lib/types';

export const runtime = 'nodejs';
export const alt = 'Sigil player card';
export const size = { width: CARD_SIZES.social.width, height: CARD_SIZES.social.height };
export const contentType = 'image/png';

export default async function OpengraphImage({ params }: { params: Promise<{ username: string }> }) {
  const { username: login } = await params;
  const [theme, fonts] = await Promise.all([loadTheme(null), loadFonts()]);

  let card: Card | null = null;
  try {
    card = await getCard(login).catch(async (error) => {
      if (error instanceof SigilApiError && error.status === 404) return scout(login);
      throw error;
    });
  } catch {
    card = null;
  }

  if (!card) {
    return new ImageResponse(
      (
        <div
          style={{
            width: size.width,
            height: size.height,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 20,
            backgroundColor: theme.palette.bg,
          }}
        >
          <div
            style={{
              fontFamily: 'Oswald',
              fontWeight: 700,
              fontSize: 26,
              letterSpacing: 8,
              color: theme.palette.accentWarm,
            }}
          >
            SIGIL
          </div>
          <div style={{ fontFamily: 'Oswald', fontWeight: 700, fontSize: 64, color: theme.palette.text }}>
            {`@${login}`}
          </div>
          <div style={{ fontFamily: 'Barlow', fontWeight: 400, fontSize: 24, color: theme.palette.textMuted }}>
            Rate this GitHub profile out of 99
          </div>
        </div>
      ),
      { ...size, fonts },
    );
  }

  return new ImageResponse(
    <SocialLayout card={card} theme={theme} width={size.width} height={size.height} />,
    { ...size, fonts },
  );
}
