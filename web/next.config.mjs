/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  output: 'standalone',
  // The PNG and OG renderers read font files from disk at request time, so the
  // standalone build has to carry them.
  outputFileTracingIncludes: {
    '/card/[username]': ['./assets/fonts/**'],
    '/versus/[a]/[b]/og': ['./assets/fonts/**'],
    '/[username]/opengraph-image': ['./assets/fonts/**'],
  },
  images: {
    remotePatterns: [
      { protocol: 'https', hostname: 'avatars.githubusercontent.com' },
      { protocol: 'https', hostname: 'github.com' },
    ],
  },
  /**
   * Proxy the API through this origin.
   *
   * The session cookie is `SameSite=Lax`, so a browser will not send it to an
   * API on a different registrable domain — sign-in and the garage break while
   * everything public keeps working, which is a confusing way to fail. Serving
   * the API under this origin makes every call same-site, so the cookie works
   * without weakening it to `SameSite=None`.
   *
   * Server components bypass this and call `INTERNAL_API_URL` directly, so the
   * proxy only ever carries browser traffic. Unset locally, where the browser
   * talks to `localhost:8000` and both are already same-site.
   */
  async rewrites() {
    const origin = process.env.INTERNAL_API_URL?.replace(/\/$/, '');
    if (!origin) return [];
    return [{ source: '/api/:path*', destination: `${origin}/api/:path*` }];
  },

  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
        ],
      },
      {
        // Embeddable artefacts are meant to be hotlinked from READMEs.
        source: '/(card|badge)/:path*',
        headers: [{ key: 'Access-Control-Allow-Origin', value: '*' }],
      },
    ];
  },
};

export default nextConfig;
