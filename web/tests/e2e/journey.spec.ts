import { expect, test, type Page } from '@playwright/test';

/**
 * The one journey the spec asks for end to end: scout a profile, read its
 * card, share it. Runs against the Docker Compose stack seeded with demo
 * profiles, so it needs no GitHub credentials and no network beyond the
 * compose network.
 */

const API = process.env.E2E_API_URL ?? 'http://localhost:8000';
const HANDLE = process.env.E2E_HANDLE ?? 'demo-01';

async function seededHandle(page: Page): Promise<string> {
  const response = await page.request.get(`${API}/api/v1/samples?limit=1`);
  if (!response.ok()) return HANDLE;
  const body = (await response.json()) as { samples: { profile: { login: string } }[] };
  return body.samples[0]?.profile.login ?? HANDLE;
}

test.describe('scout → card → share', () => {
  test('a visitor can scout a profile from the home page', async ({ page }) => {
    const handle = await seededHandle(page);

    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();

    // The spec's legal line, on every page.
    await expect(page.getByText(/not affiliated with github or any game studio/i)).toBeVisible();

    const input = page.getByRole('textbox').first();
    await input.fill(handle);
    await input.press('Enter');

    await expect(page).toHaveURL(new RegExp(`/${handle}$`), { timeout: 60_000 });
  });

  test('the card page shows the rating, the six stats and the data tabs', async ({ page }) => {
    const handle = await seededHandle(page);
    await page.goto(`/${handle}`);

    // The card itself is an image with a long alt string; the stat list in the
    // RATINGS tab repeats the numbers as text, which is what a screen reader
    // reads, and the right rail repeats them again as a table.
    await expect(page.getByRole('tab', { name: 'RATINGS' })).toHaveAttribute(
      'aria-selected',
      'true',
    );

    for (const code of ['DRV', 'GUN', 'STL', 'HST', 'RPT', 'CHA']) {
      await expect(page.getByText(code, { exact: true }).first()).toBeVisible();
    }

    await page.getByRole('tab', { name: 'TRENDS' }).click();
    await expect(
      page.getByRole('heading', { name: /twelve-week trend per stat/i }),
    ).toBeVisible();

    await page.getByRole('tab', { name: 'BREAKDOWN' }).click();
    await expect(
      page.getByRole('heading', { name: /how each stat was calculated/i }),
    ).toBeVisible();

    await page.getByRole('tab', { name: 'AWARDS' }).click();
    await expect(page.getByText(/of \d+ unlocked/i)).toBeVisible();

    await page.getByRole('tab', { name: 'RATINGS' }).click();
  });

  test('the share actions produce the URLs they promise', async ({ page, context }) => {
    const handle = await seededHandle(page);
    await context.grantPermissions(['clipboard-read', 'clipboard-write']).catch(() => undefined);
    await page.goto(`/${handle}`);

    // Embed snippets: the two URLs a README would carry.
    await page.getByRole('button', { name: /embed in your readme/i }).click();
    const markdown = page.locator('code, pre, textarea').filter({ hasText: '/card/' }).first();
    await expect(markdown).toBeVisible();
    await expect(markdown).toContainText(handle);

    // Download menu offers the three sizes from the spec.
    await page.getByRole('button', { name: /download card/i }).click();
    for (const size of ['1200', '1080', '512']) {
      await expect(page.getByText(new RegExp(size)).first()).toBeVisible();
    }
  });

  test('the card image and the badge render for an embed', async ({ page }) => {
    const handle = await seededHandle(page);

    const png = await page.request.get(`/card/${handle}.png`);
    expect(png.status()).toBe(200);
    expect(png.headers()['content-type']).toContain('image/png');
    expect(png.headers()['cache-control']).toContain('max-age');
    expect((await png.body()).byteLength).toBeGreaterThan(5_000);

    const svg = await page.request.get(`/badge/${handle}.svg`);
    expect(svg.status()).toBe(200);
    expect(svg.headers()['content-type']).toContain('image/svg');
    expect(await svg.text()).toContain('</svg>');
  });

  test('a head-to-head race resolves and can be shared', async ({ page }) => {
    const response = await page.request.get(`${API}/api/v1/samples?limit=2`);
    const body = (await response.json()) as { samples: { profile: { login: string } }[] };
    test.skip(body.samples.length < 2, 'needs two seeded profiles');
    const [a, b] = body.samples.map((s) => s.profile.login);

    await page.goto(`/versus/${a}/${b}`);
    await expect(page.getByRole('heading', { level: 1 })).toContainText(a!);

    // Reduced motion is on, so the result is there immediately.
    await expect(page.getByText(/takes it|dead heat/i)).toBeVisible();
    await expect(page.getByRole('link', { name: /download result/i })).toBeVisible();

    const og = await page.request.get(`/versus/${a}/${b}/og`);
    expect(og.status()).toBe(200);
    expect(og.headers()['content-type']).toContain('image/png');
  });

  test('the league, methodology and privacy pages are reachable', async ({ page }) => {
    for (const [path, heading] of [
      ['/league', /weekly league/i],
      ['/methodology', /how the rating works/i],
      ['/privacy', /privacy/i],
      ['/api-docs', /the api/i],
    ] as const) {
      await page.goto(path);
      await expect(page.getByRole('heading', { level: 1 })).toHaveText(heading);
    }
  });

  test('an unknown handle fails with an explanation, not a stack trace', async ({ page }) => {
    await page.goto('/this-handle-does-not-exist-0000000');
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await expect(page.locator('body')).not.toContainText('Traceback');
    await expect(page.locator('body')).not.toContainText('Internal Server Error');
  });
});
