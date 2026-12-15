import type { MetadataRoute } from 'next';

import { getSamples } from '@/lib/api';

const SITE = (process.env.NEXT_PUBLIC_SITE_URL ?? 'http://localhost:3000').replace(/\/$/, '');

export const revalidate = 3600;

/**
 * Static pages plus whichever cards the API offers as samples.
 *
 * Every scouted profile is deliberately *not* listed: the set is unbounded, it
 * changes constantly, and a sitemap of a hundred thousand profile pages is a
 * crawl budget problem rather than a feature.
 */
export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const now = new Date();
  const staticPages: MetadataRoute.Sitemap = [
    { url: `${SITE}/`, lastModified: now, changeFrequency: 'daily', priority: 1 },
    { url: `${SITE}/methodology`, lastModified: now, changeFrequency: 'monthly', priority: 0.7 },
    { url: `${SITE}/api-docs`, lastModified: now, changeFrequency: 'monthly', priority: 0.5 },
    { url: `${SITE}/privacy`, lastModified: now, changeFrequency: 'yearly', priority: 0.3 },
  ];

  try {
    const { samples } = await getSamples(20);
    return [
      ...staticPages,
      ...samples.map((card) => ({
        url: `${SITE}/${card.profile.login}`,
        lastModified: new Date(card.computed_at),
        changeFrequency: 'weekly' as const,
        priority: 0.6,
      })),
    ];
  } catch {
    return staticPages;
  }
}
