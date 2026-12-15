import { describe, expect, it } from 'vitest';

import {
  buildBackdropSvg,
  buildFrameSvg,
  buildPortraitSvg,
  buildStarsSvg,
  CARD_SIZES,
  LAYOUT,
  shieldPath,
  svgToDataUri,
} from '@/lib/card-art';
import { FALLBACK_THEME } from '@/lib/theme';

const theme = FALLBACK_THEME;

describe('shield geometry', () => {
  it('closes the path, so the border strokes all the way round', () => {
    const path = shieldPath(512, 775, theme);
    expect(path.startsWith('M')).toBe(true);
    expect(path.trim().endsWith('Z')).toBe(true);
  });

  it('scales with the card rather than hard-coding one size', () => {
    expect(shieldPath(512, 775, theme)).not.toBe(shieldPath(1024, 1550, theme));
  });
});

describe('layout constants', () => {
  it('keeps the stat grid inside the 512-wide card', () => {
    expect(LAYOUT.grid.x + LAYOUT.grid.width).toBeLessThanOrEqual(512);
    expect(LAYOUT.grid.cellWidth * 3).toBeLessThanOrEqual(LAYOUT.grid.width);
  });

  it('keeps the portrait inside the card and clear of the left panel', () => {
    expect(LAYOUT.portrait.x).toBeGreaterThan(LAYOUT.panel.x + LAYOUT.panel.width);
    expect(LAYOUT.portrait.x + LAYOUT.portrait.size).toBeLessThanOrEqual(512);
  });

  it('puts the handle between the portrait and the stat grid', () => {
    expect(LAYOUT.handle.y).toBeGreaterThan(LAYOUT.portrait.y + LAYOUT.portrait.size * 0.9);
    expect(LAYOUT.handle.y).toBeLessThan(LAYOUT.grid.y);
  });

  it('leaves room between the last stat row and the footer', () => {
    const gridBottom = LAYOUT.grid.y + LAYOUT.grid.cellHeight * 2;
    const footerTop = 775 - LAYOUT.footer.bottom;
    expect(footerTop).toBeGreaterThan(gridBottom);
  });
});

describe('svg generators', () => {
  it('produce well-formed svg documents', () => {
    const svgs = [
      buildFrameSvg(theme, { width: 512, height: 775 }),
      buildPortraitSvg(theme, 242),
      buildStarsSvg(theme, 4),
      buildBackdropSvg(theme, { width: 1200, height: 630 }),
    ];
    for (const svg of svgs) {
      expect(svg.startsWith('<svg')).toBe(true);
      expect(svg.trim().endsWith('</svg>')).toBe(true);
      expect(svg).toContain('xmlns="http://www.w3.org/2000/svg"');
    }
  });

  it('carries no text, because resvg rasterises these without our fonts', () => {
    // A <text> element here renders blank in the PNG: the font database the
    // SVG rasteriser uses is not the one Satori loaded. Type belongs in JSX.
    const frame = buildFrameSvg(theme, { width: 512, height: 775 });
    expect(frame).not.toContain('<text');
  });

  it('fills exactly as many stars as the tier earns', () => {
    const svg = buildStarsSvg(theme, 3);
    const on = svg.split(theme.palette.starOn).length - 1;
    const off = svg.split(theme.palette.starOff).length - 1;
    expect(on).toBe(3);
    expect(off).toBe(2);
  });

  it('encodes to a data URI an <img> can take', () => {
    const uri = svgToDataUri(buildStarsSvg(theme, 5));
    expect(uri.startsWith('data:image/svg+xml')).toBe(true);
    expect(uri).not.toContain('\n');
  });
});

describe('card sizes', () => {
  it('offers exactly the three the download menu advertises', () => {
    expect(Object.keys(CARD_SIZES).sort()).toEqual(['card', 'portrait', 'social']);
  });

  it('matches the sizes in the spec', () => {
    expect(CARD_SIZES.social).toMatchObject({ width: 1200, height: 630 });
    expect(CARD_SIZES.portrait).toMatchObject({ width: 1080, height: 1350 });
    expect(CARD_SIZES.card).toMatchObject({ width: 512, height: 775 });
  });
});
