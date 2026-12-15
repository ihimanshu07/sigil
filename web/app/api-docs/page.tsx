/**
 * /api-docs — a human page about the API.
 *
 * The machine-readable truth is the OpenAPI document the API serves at /docs
 * and /openapi.json; this page is the orientation that a schema cannot give:
 * what the endpoints are for, how to authenticate, what the limits are.
 */

import type { Metadata } from 'next';
import Link from 'next/link';

import { ApiKeyManager } from '@/components/ApiKeyManager';
import { PUBLIC_API_URL } from '@/lib/api';

export const metadata: Metadata = {
  title: 'API · Sigil',
  description:
    'The public Sigil API: scout a profile, read a card, race two profiles. ' +
    'Versioned, OpenAPI-documented, with keys for higher limits.',
  alternates: { canonical: '/api-docs' },
};

const ENDPOINTS: { method: string; path: string; summary: string; auth?: string }[] = [
  { method: 'GET', path: '/api/v1/scout/{username}', summary: 'Scout a profile and return its card. Queues a refresh when the stored card is stale.' },
  { method: 'GET', path: '/api/v1/cards/{username}', summary: 'The stored card. 404 if nobody has scouted this profile yet.' },
  { method: 'GET', path: '/api/v1/cards/{username}/history', summary: 'Weekly rating and stat snapshots, up to 52 weeks.' },
  { method: 'DELETE', path: '/api/v1/cards/{username}', summary: 'Remove a card and its snapshots.', auth: 'session (own profile)' },
  { method: 'GET', path: '/api/v1/versus/{a}/{b}', summary: 'Race two profiles across the six sectors.' },
  { method: 'POST', path: '/api/v1/versus', summary: 'Same, with a body; `live: true` opens a watch-together room.' },
  { method: 'WS', path: '/api/v1/versus/live/{room}', summary: 'Follow a live reveal; the server drives the clock.' },
  { method: 'GET', path: '/api/v1/awards/{username}', summary: 'Every award with its progress, locked and unlocked.' },
  { method: 'GET', path: '/api/v1/awards', summary: 'The award catalogue.' },
  { method: 'GET', path: '/api/v1/themes', summary: 'Liveries, with their unlock conditions.' },
  { method: 'GET', path: '/api/v1/methodology', summary: 'The whole formula as JSON: weights, sub-metrics, tiers, anti-gaming rules.' },
  { method: 'GET', path: '/api/v1/stats', summary: 'Site totals: cards rated, mean rating, sectors raced.' },
  { method: 'GET', path: '/api/v1/samples', summary: 'A handful of example cards.' },
  { method: 'GET', path: '/api/v1/garage', summary: 'Your saved cards and rivals.', auth: 'session' },
  { method: 'GET', path: '/api/v1/keys', summary: 'Your API keys.', auth: 'session' },
  { method: 'GET', path: '/badge/{username}.svg', summary: 'A dynamic SVG badge for a README.' },
  { method: 'GET', path: '/health', summary: 'Liveness plus database, cache and GitHub rate-limit state.' },
];

const METHOD_COLOUR: Record<string, string> = {
  GET: 'text-neon-sun',
  POST: 'text-neon-soft',
  DELETE: 'text-neon-orange',
  WS: 'text-[#17a5d6]',
};

export default function ApiDocsPage() {
  const base = PUBLIC_API_URL;

  return (
    <main className="sg-shell py-10 sm:py-14">
      <header className="max-w-3xl">
        <p className="sg-label">Version 1</p>
        <h1 className="mt-3 font-display text-4xl uppercase leading-none sm:text-5xl">The API</h1>
        <p className="mt-4 text-lg text-cream/90">
          Everything the site does, it does through this API. It is versioned under{' '}
          <code className="rounded bg-ink-raised px-1.5 py-0.5 text-cream">/api/v1</code>, returns
          JSON, and is documented by an OpenAPI schema you can point a client generator at.
        </p>
        <div className="mt-6 flex flex-wrap gap-2">
          <a href={`${base}/docs`} className="sg-btn sg-btn-primary" rel="noreferrer noopener" target="_blank">
            Interactive docs
          </a>
          <a href={`${base}/openapi.json`} className="sg-btn sg-btn-ghost" rel="noreferrer noopener" target="_blank">
            openapi.json
          </a>
          <a href={`${base}/redoc`} className="sg-btn sg-btn-quiet" rel="noreferrer noopener" target="_blank">
            ReDoc
          </a>
        </div>
      </header>

      <section className="mt-12">
        <h2 className="font-display text-2xl uppercase">Try it</h2>
        <pre className="mt-3 overflow-x-auto rounded-xl border border-neon-pink/20 bg-ink-deep p-4 text-xs leading-relaxed text-cream/90">
{`# A card, no credentials needed
curl ${base}/api/v1/cards/torvalds

# Race two profiles
curl ${base}/api/v1/versus/torvalds/sindresorhus

# With a key, for the higher limit
curl -H "X-API-Key: sgl_…" ${base}/api/v1/scout/torvalds`}
        </pre>
      </section>

      <section className="mt-12">
        <h2 className="font-display text-2xl uppercase">Endpoints</h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[44rem] border-collapse text-left text-sm">
            <caption className="sr-only">Every public endpoint</caption>
            <thead>
              <tr className="text-xs uppercase tracking-wider text-muted">
                <th scope="col" className="border-b border-neon-pink/20 py-2 pr-3 font-semibold">Method</th>
                <th scope="col" className="border-b border-neon-pink/20 py-2 pr-3 font-semibold">Path</th>
                <th scope="col" className="border-b border-neon-pink/20 py-2 pr-3 font-semibold">What it does</th>
                <th scope="col" className="border-b border-neon-pink/20 py-2 font-semibold">Auth</th>
              </tr>
            </thead>
            <tbody>
              {ENDPOINTS.map((endpoint) => (
                <tr key={`${endpoint.method} ${endpoint.path}`}>
                  <td className={`whitespace-nowrap border-b border-neon-pink/10 py-2 pr-3 font-display ${METHOD_COLOUR[endpoint.method] ?? 'text-muted'}`}>
                    {endpoint.method}
                  </td>
                  <td className="whitespace-nowrap border-b border-neon-pink/10 py-2 pr-3 font-mono text-xs text-cream">
                    {endpoint.path}
                  </td>
                  <td className="border-b border-neon-pink/10 py-2 pr-3 text-muted">
                    {endpoint.summary}
                  </td>
                  <td className="whitespace-nowrap border-b border-neon-pink/10 py-2 text-xs text-muted">
                    {endpoint.auth ?? 'none'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="mt-12 grid gap-6 lg:grid-cols-2">
        <div className="sg-panel p-5">
          <h2 className="font-display text-xl uppercase">Authentication</h2>
          <p className="mt-2 text-sm text-muted">
            Public reads need nothing. For your own garage and keys, the browser session cookie
            is enough. For scripts, create a key and send it as a header:
          </p>
          <pre className="mt-3 overflow-x-auto rounded-xl bg-ink-deep p-3 text-xs text-cream/90">
{`X-API-Key: sgl_live_…
# or
Authorization: Bearer sgl_live_…`}
          </pre>
          <p className="mt-3 text-xs text-muted">
            A key is shown once, at creation, and only its hash is stored. Lost keys are revoked
            and replaced, never recovered.
          </p>
        </div>

        <div className="sg-panel p-5">
          <h2 className="font-display text-xl uppercase">Limits &amp; errors</h2>
          <p className="mt-2 text-sm text-muted">
            Limits are per IP for anonymous callers and per key otherwise. Every response carries{' '}
            <code className="text-cream">X-RateLimit-Limit</code> and{' '}
            <code className="text-cream">X-RateLimit-Remaining</code>; a 429 adds{' '}
            <code className="text-cream">Retry-After</code>. Scouting is limited separately,
            because it costs GitHub quota.
          </p>
          <p className="mt-3 text-sm text-muted">Errors share one envelope:</p>
          <pre className="mt-2 overflow-x-auto rounded-xl bg-ink-deep p-3 text-xs text-cream/90">
{`{
  "error": {
    "code": "profile_not_found",
    "message": "GitHub has no account called @…",
    "context": {}
  }
}`}
          </pre>
        </div>
      </section>

      <section className="mt-12">
        <h2 className="font-display text-2xl uppercase">Embeds</h2>
        <p className="mt-2 max-w-prose text-muted">
          Two URLs are built for READMEs and are cached for an hour with a day of
          stale-while-revalidate, so dropping one in a popular repository does not hammer
          anything.
        </p>
        <pre className="mt-3 overflow-x-auto rounded-xl border border-neon-pink/20 bg-ink-deep p-4 text-xs leading-relaxed text-cream/90">
{`![Sigil card](${base}/card/{username}.png)
![Sigil rating](${base}/badge/{username}.svg)`}
        </pre>
        <p className="mt-2 text-xs text-muted">
          The card accepts <code className="text-cream">?size=card|social|portrait</code> and{' '}
          <code className="text-cream">?theme=</code>; the badge accepts{' '}
          <code className="text-cream">?style=</code>.
        </p>
      </section>

      <section className="mt-12 max-w-2xl">
        <h2 className="font-display text-2xl uppercase">Your keys</h2>
        <div className="mt-4">
          <ApiKeyManager />
        </div>
      </section>

      <p className="mt-12 text-sm text-muted">
        The scoring behind every number is public too —{' '}
        <Link href="/methodology" className="sg-link">
          read the formula
        </Link>
        .
      </p>
    </main>
  );
}
