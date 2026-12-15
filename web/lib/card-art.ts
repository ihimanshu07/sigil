/**
 * Card artwork, as pure SVG generators.
 *
 * Why SVG strings rather than two component trees: the card is rendered twice,
 * once as HTML in the page and once through Satori for the PNG, and Satori
 * supports neither `clip-path` nor SVG masks. Generating the frame, sunset and
 * texture as a single SVG that both paths use as a background image keeps the
 * hard geometry in exactly one place, so the page and the download cannot drift
 * apart.
 *
 * Every function takes the theme and the target size, so a new theme restyles
 * the whole card with no code change.
 */

import type { Theme } from './types';

/** Reference geometry. All card art is authored at this size and scaled. */
export const CARD_W = 512;
export const CARD_H = 775;

export interface Size {
  width: number;
  height: number;
}

/**
 * Card geometry, in the 512x775 reference space.
 *
 * Both renderers multiply these by `width / 512`, so the HTML card and the PNG
 * are the same drawing at different sizes. Nothing here is a percentage:
 * percentages and a scale factor cannot both be applied without the layout
 * drifting as the card gets smaller.
 */
export const LAYOUT = {
  panel: { x: 28, y: 98, width: 108 },
  portrait: { x: 151, y: 74, size: 242 },
  handle: { y: 337 },
  grid: { x: 46, y: 438, width: 420, cellWidth: 140, cellHeight: 84 },
  footer: { x: 66, bottom: 92, width: 380 },
  watermark: { y: 30 },
} as const;

export const CARD_SIZES = {
  card: { width: 512, height: 775, label: 'Card only (512 × 775)' },
  social: { width: 1200, height: 630, label: 'Social (1200 × 630)' },
  portrait: { width: 1080, height: 1350, label: 'Portrait (1080 × 1350)' },
} as const;

export type CardSizeKey = keyof typeof CARD_SIZES;

/**
 * The shield outline: chamfered top corners, a slight arch across the top,
 * straight sides, and a taper to a point at the bottom.
 */
export function shieldPath(w: number, h: number, theme: Theme): string {
  const chamfer = (theme.card?.cornerChamfer ?? 34) * (w / CARD_W);
  const arch = (theme.card?.topArch ?? 16) * (w / CARD_W);
  const point = (theme.card?.pointDepth ?? 58) * (h / CARD_H);
  const shoulder = h - point;

  return [
    `M ${chamfer} ${arch}`,
    // Top edge, bowed upward through the middle.
    `Q ${w / 2} ${-arch * 0.6} ${w - chamfer} ${arch}`,
    `L ${w} ${chamfer + arch * 0.4}`,
    `L ${w} ${shoulder}`,
    // Taper to the point.
    `Q ${w} ${shoulder + point * 0.42} ${w / 2} ${h}`,
    `Q 0 ${shoulder + point * 0.42} 0 ${shoulder}`,
    `L 0 ${chamfer + arch * 0.4}`,
    'Z',
  ].join(' ');
}

function palms(theme: Theme): string {
  if (!theme.portrait?.palms) return '';
  const trunk = theme.palette.deep;
  const frond = theme.palette.deep;

  // Two silhouettes, mirrored, sitting on the horizon behind the portrait.
  const tree = (x: number, scale: number, flip: boolean) => `
    <g transform="translate(${x} 150) scale(${flip ? -scale : scale} ${scale})" opacity="0.92">
      <path d="M0 0 C -2 -22 -3 -42 -1 -62 L 4 -62 C 5 -42 4 -22 3 0 Z" fill="${trunk}"/>
      <path d="M1 -62 C -14 -74 -30 -74 -40 -66 C -27 -70 -13 -67 -1 -58 Z" fill="${frond}"/>
      <path d="M1 -62 C -10 -80 -24 -88 -37 -88 C -23 -82 -11 -72 -2 -58 Z" fill="${frond}"/>
      <path d="M3 -62 C 16 -78 31 -84 42 -80 C 29 -80 15 -72 5 -58 Z" fill="${frond}"/>
      <path d="M3 -62 C 14 -82 28 -92 41 -93 C 28 -86 15 -76 5 -59 Z" fill="${frond}"/>
      <path d="M2 -63 C 2 -82 6 -96 14 -104 C 8 -92 6 -78 5 -62 Z" fill="${frond}"/>
    </g>`;

  return `${tree(46, 1.0, false)}${tree(196, 0.82, true)}`;
}

/** The sunset disc with horizontal stripe cut-outs. */
function sun(theme: Theme): string {
  if (!theme.portrait?.sun) return '';
  const stripes: string[] = [];
  // Cut-outs widen toward the bottom of the disc, the classic sunset motif.
  for (let i = 0; i < 6; i += 1) {
    const y = 96 + i * 11;
    const height = 2 + i * 1.15;
    stripes.push(`<rect x="34" y="${y}" width="174" height="${height}" fill="url(#sigil-sky)"/>`);
  }
  return `
    <circle cx="121" cy="104" r="56" fill="url(#sigil-sun)"/>
    ${stripes.join('')}`;
}

/**
 * Thin rules between the six stat cells.
 *
 * Drawn here rather than as cell borders: a border adds to a cell's width, and
 * three bordered cells no longer fit the row once the card is scaled down.
 */
function statDividers(theme: Theme, scale: number): string {
  const { x, y, width, cellWidth, cellHeight } = LAYOUT.grid;
  const colour = theme.palette.accent;
  const left = x * scale;
  const top = y * scale;
  const right = (x + width) * scale;
  const bottom = (y + cellHeight * 2) * scale;
  const middle = (y + cellHeight) * scale;

  const verticals = [1, 2]
    .map((i) => {
      const vx = (x + cellWidth * i) * scale;
      return `<line x1="${vx}" y1="${top}" x2="${vx}" y2="${bottom}" stroke="${colour}" stroke-opacity="0.26" stroke-width="${scale}"/>`;
    })
    .join('');

  return `${verticals}<line x1="${left}" y1="${middle}" x2="${right}" y2="${middle}" stroke="${colour}" stroke-opacity="0.26" stroke-width="${scale}"/>`;
}

function texture(theme: Theme, w: number, h: number): string {
  const kind = theme.texture?.type ?? 'scanlines';
  const opacity = theme.texture?.opacity ?? 0.07;
  const spacing = Math.max(2, theme.texture?.spacing ?? 3);
  if (!opacity) return '';

  if (kind === 'grid') {
    return `
      <pattern id="sigil-texture" width="${spacing}" height="${spacing}" patternUnits="userSpaceOnUse">
        <path d="M ${spacing} 0 L 0 0 0 ${spacing}" fill="none" stroke="#ffffff" stroke-width="0.5"/>
      </pattern>
      <rect width="${w}" height="${h}" fill="url(#sigil-texture)" opacity="${opacity}"/>`;
  }

  return `
    <pattern id="sigil-texture" width="${spacing}" height="${spacing}" patternUnits="userSpaceOnUse">
      <rect width="${spacing}" height="1" fill="#ffffff"/>
    </pattern>
    <rect width="${w}" height="${h}" fill="url(#sigil-texture)" opacity="${opacity}"/>`;
}

/**
 * The complete card frame: body fill, border, inner line, texture and the faint
 * watermark across the top. Content is layered over this by the caller.
 */
export function buildFrameSvg(theme: Theme, size: Size = { width: CARD_W, height: CARD_H }): string {
  const { width: w, height: h } = size;
  const scale = w / CARD_W;
  const border = (theme.card?.borderWidth ?? 10) * scale;
  const inner = (theme.card?.innerLineWidth ?? 2) * scale;
  const path = shieldPath(w, h, theme);
  const body = theme.gradients?.body ?? [theme.palette.bg, theme.palette.panel];

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="none">
  <defs>
    <linearGradient id="sigil-body" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0%" stop-color="${body[0]}"/>
      <stop offset="100%" stop-color="${body[1] ?? body[0]}"/>
    </linearGradient>
    <clipPath id="sigil-shield"><path d="${path}"/></clipPath>
  </defs>
  <g clip-path="url(#sigil-shield)">
    <rect width="${w}" height="${h}" fill="url(#sigil-body)"/>
    ${texture(theme, w, h)}
    ${statDividers(theme, scale)}
  </g>
  <path d="${path}" stroke="${theme.palette.border}" stroke-width="${border}" fill="none"/>
  <path d="${path}" stroke="${theme.palette.borderInner}" stroke-width="${inner}"
    stroke-opacity="0.85" fill="none" transform="translate(${border * 0.9} ${border * 0.9}) scale(${
      (w - border * 1.8) / w
    } ${(h - border * 1.8) / h})"/>
</svg>`;
}

/**
 * The portrait medallion: an oval sunset window with sun and palms, ready for
 * the avatar to be layered on top.
 */
export function buildPortraitSvg(theme: Theme, diameter = 242): string {
  const sky = theme.gradients?.sky ?? [theme.palette.deep, theme.palette.accent, theme.palette.accentWarm];
  const rim = theme.gradients?.rim ?? [theme.palette.accentWarm, theme.palette.accent];
  const d = diameter;

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${d}" height="${d}" viewBox="0 0 242 242" fill="none">
  <defs>
    <linearGradient id="sigil-sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${sky[0]}"/>
      <stop offset="52%" stop-color="${sky[1] ?? sky[0]}"/>
      <stop offset="100%" stop-color="${sky[2] ?? sky[1] ?? sky[0]}"/>
    </linearGradient>
    <radialGradient id="sigil-sun" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="${theme.palette.sun}"/>
      <stop offset="70%" stop-color="${theme.palette.sun}"/>
      <stop offset="100%" stop-color="${theme.palette.accentWarm}"/>
    </radialGradient>
    <linearGradient id="sigil-rim" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="${rim[0]}"/>
      <stop offset="100%" stop-color="${rim[1] ?? rim[0]}"/>
    </linearGradient>
    <clipPath id="sigil-oval"><ellipse cx="121" cy="121" rx="110" ry="116"/></clipPath>
  </defs>
  <g clip-path="url(#sigil-oval)">
    <rect width="242" height="242" fill="url(#sigil-sky)"/>
    ${sun(theme)}
    ${palms(theme)}
  </g>
  <ellipse cx="121" cy="121" rx="110" ry="116" fill="none"
    stroke="url(#sigil-rim)" stroke-width="7"/>
  <ellipse cx="121" cy="121" rx="114" ry="120" fill="none"
    stroke="${theme.palette.accentWarm}" stroke-width="2"
    stroke-opacity="${theme.portrait?.rimGlow ?? 0.5}"/>
</svg>`;
}

/** A five-pointed star outline, used for the tier row. */
export function starPoints(cx: number, cy: number, r: number): string {
  const points: string[] = [];
  for (let i = 0; i < 10; i += 1) {
    const radius = i % 2 === 0 ? r : r * 0.42;
    const angle = -Math.PI / 2 + (i * Math.PI) / 5;
    points.push(`${(cx + radius * Math.cos(angle)).toFixed(2)},${(cy + radius * Math.sin(angle)).toFixed(2)}`);
  }
  return points.join(' ');
}

export function buildStarsSvg(theme: Theme, filled: number, total = 5, size = 15): string {
  const gap = size * 1.5;
  const width = total * gap;
  const stars = Array.from({ length: total }, (_, i) => {
    const colour = i < filled ? theme.palette.starOn : theme.palette.starOff;
    return `<polygon points="${starPoints(gap / 2 + i * gap, size * 0.75, size * 0.62)}" fill="${colour}"/>`;
  }).join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${size * 1.5}" viewBox="0 0 ${width} ${
    size * 1.5
  }" fill="none">${stars}</svg>`;
}

/** Background for the 1200×630 and 1080×1350 share images. */
export function buildBackdropSvg(theme: Theme, size: Size): string {
  const { width: w, height: h } = size;
  const sky = theme.gradients?.sky ?? [theme.palette.deep, theme.palette.accent, theme.palette.accentWarm];
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" fill="none">
  <defs>
    <radialGradient id="sigil-glow" cx="0.5" cy="0.15" r="0.9">
      <stop offset="0%" stop-color="${sky[1] ?? theme.palette.accent}" stop-opacity="0.42"/>
      <stop offset="60%" stop-color="${theme.palette.bg}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sigil-horizon" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${theme.palette.accent}" stop-opacity="0"/>
      <stop offset="100%" stop-color="${theme.palette.accentWarm}" stop-opacity="0.3"/>
    </linearGradient>
  </defs>
  <rect width="${w}" height="${h}" fill="${theme.palette.bg}"/>
  <rect width="${w}" height="${h}" fill="url(#sigil-glow)"/>
  <rect y="${h * 0.62}" width="${w}" height="${h * 0.38}" fill="url(#sigil-horizon)"/>
  ${Array.from({ length: 14 }, (_, i) => {
    const y = h * 0.64 + i * (h * 0.028);
    return `<rect x="0" y="${y.toFixed(1)}" width="${w}" height="1" fill="${
      theme.palette.accentSoft
    }" opacity="${(0.16 - i * 0.01).toFixed(3)}"/>`;
  }).join('')}
</svg>`;
}

export function escapeXml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;');
}

/** SVG string -> data URI, for use as a CSS/Satori background image. */
export function svgToDataUri(svg: string): string {
  return `data:image/svg+xml;base64,${Buffer.from(svg, 'utf-8').toString('base64')}`;
}

/** Browser-safe variant, for the in-page card. */
export function svgToInlineUri(svg: string): string {
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
}
