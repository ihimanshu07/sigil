/**
 * GET /badge/{username}.svg
 *
 * A thin proxy to the API's badge endpoint, so a README can point at the web
 * origin for both the card and the badge. The SVG itself is generated in one
 * place (the API) rather than implemented twice.
 */

import type { NextRequest } from 'next/server';

import { apiBase } from '@/lib/api';

export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ username: string }> },
) {
  const { username: raw } = await context.params;
  const login = raw.replace(/\.svg$/i, '');
  const incoming = new URL(request.url);
  const target = new URL(`${apiBase()}/badge/${encodeURIComponent(login)}.svg`);
  for (const key of ['theme', 'style', 'label']) {
    const value = incoming.searchParams.get(key);
    if (value) target.searchParams.set(key, value);
  }

  try {
    const upstream = await fetch(target, { cache: 'no-store' });
    const body = await upstream.text();
    return new Response(body, {
      status: upstream.status,
      headers: {
        'Content-Type': 'image/svg+xml',
        'Cache-Control': upstream.headers.get('cache-control') ?? 'public, max-age=300',
        'Access-Control-Allow-Origin': '*',
      },
    });
  } catch {
    // A minimal inline fallback keeps READMEs from showing a broken image.
    const svg =
      '<svg xmlns="http://www.w3.org/2000/svg" width="132" height="28" role="img" ' +
      'aria-label="Sigil badge unavailable"><title>Sigil badge unavailable</title>' +
      '<rect width="132" height="28" rx="14" fill="#1a0f2e" stroke="#ff3d8b"/>' +
      '<text x="66" y="18" text-anchor="middle" font-family="Arial,sans-serif" ' +
      'font-size="11" fill="#ffe9f3">SIGIL offline</text></svg>';
    return new Response(svg, {
      status: 200,
      headers: { 'Content-Type': 'image/svg+xml', 'Cache-Control': 'public, max-age=30' },
    });
  }
}
