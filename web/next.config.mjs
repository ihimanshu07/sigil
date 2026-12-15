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
