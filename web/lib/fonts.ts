/**
 * Font loading for the server-side renderers.
 *
 * Satori needs real font data, not a family name. The files live in the
 * repository and are read once per process, so a render never waits on the
 * network and a cold start pays the cost only once.
 *
 * `next.config.mjs` lists `assets/fonts` under `outputFileTracingIncludes` so
 * the standalone build carries them into the container.
 */

import { readFile } from 'node:fs/promises';
import path from 'node:path';

export type FontWeight = 400 | 500 | 600 | 700;

export interface LoadedFont {
  name: string;
  data: ArrayBuffer;
  weight: FontWeight;
  style: 'normal';
}

const FONT_FILES: { name: string; file: string; weight: FontWeight }[] = [
  { name: 'Oswald', file: 'Oswald-700.ttf', weight: 700 },
  { name: 'Oswald', file: 'Oswald-500.ttf', weight: 500 },
  { name: 'Barlow', file: 'Barlow-600.ttf', weight: 600 },
  { name: 'Barlow', file: 'Barlow-400.ttf', weight: 400 },
];

let cache: Promise<LoadedFont[]> | null = null;

async function readFonts(): Promise<LoadedFont[]> {
  const dir = path.join(process.cwd(), 'assets', 'fonts');
  const loaded = await Promise.all(
    FONT_FILES.map(async ({ name, file, weight }) => {
      const buffer = await readFile(path.join(dir, file));
      return {
        name,
        weight,
        style: 'normal' as const,
        data: buffer.buffer.slice(
          buffer.byteOffset,
          buffer.byteOffset + buffer.byteLength,
        ) as ArrayBuffer,
      };
    }),
  );
  return loaded;
}

export function loadFonts(): Promise<LoadedFont[]> {
  cache ??= readFonts().catch((error) => {
    // Reset so a transient failure does not poison the process.
    cache = null;
    throw error;
  });
  return cache;
}
