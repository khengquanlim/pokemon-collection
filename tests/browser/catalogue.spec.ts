import { expect, test, type Page } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';

async function openSharedCollection(page: Page) {
  const owned = [{
    cardId: 'cardcorpus:japanese/sun-moon-promos:243',
    variantId: 'normal',
    status: 'Owned',
    quantity: 1,
  }];
  await page.route('**/api/auth/me', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ username: 'browser-test', collectionId: 'browser-test' }),
  }));
  await page.route('**/api/collection', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ items: owned }),
  }));
  await page.route('**/api/custom-cards', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ cards: [] }),
  }));
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Find your next favorite.' })).toBeVisible();
  await expect.poll(() => page.locator('article.card').count(), { timeout: 30_000 }).toBeGreaterThan(0);
}

test('desktop search, related printings, images, ownership and rarity/language filters', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await openSharedCollection(page);

  const firstImageGrid = page.locator('article.card').first();
  await expect(firstImageGrid.locator('.photo img, .imageMissing')).toBeVisible();
  await expect.poll(() => page.locator('article.card img').evaluateAll(images =>
    images.filter(image => (image as HTMLImageElement).naturalWidth > 0).length,
  ), { timeout: 30_000 }).toBeGreaterThan(0);
  const screenshots = path.resolve('.cache/playwright');
  fs.mkdirSync(screenshots, { recursive: true });
  await page.screenshot({ path: path.join(screenshots, 'desktop-explore.png'), fullPage: true });

  const search = page.getByPlaceholder('Search card name, collector number, or expansion…');
  await search.fill('243/SM-P');
  const cards = page.locator('article.card');
  await expect.poll(() => cards.count()).toBe(4);
  const results = await cards.allTextContents();
  expect(results[0]).toContain('243/SM-P');
  const equivalentIdentifiers = ['295/SM-P', 'SM184', '133/176'];
  for (const identifier of equivalentIdentifiers) {
    expect(results.slice(1, 4).some(result => result.includes(identifier))).toBeTruthy();
  }
  await expect(cards.first()).toHaveClass(/owned/);

  const relatedImageSources = await cards.evaluateAll(nodes =>
    nodes.slice(0, 4).map(node => ({
      text: node.textContent || '',
      image: node.querySelector('img')?.getAttribute('src') || '',
    })),
  );
  expect(relatedImageSources.find(card => card.text.includes('243/SM-P'))?.image).toMatch(/^https:\/\/img\.cardcorpus\.com\/s1\/240\/.+\.avif$/);
  expect(relatedImageSources.find(card => card.text.includes('295/SM-P'))?.image).toMatch(/^https:\/\/img\.cardcorpus\.com\/s1\/240\/.+\.avif$/);
  expect(relatedImageSources.find(card => card.text.includes('SM184'))?.image).toMatch(/^https:\/\/img\.cardcorpus\.com\/s1\/240\/.+\.avif$/);
  expect(relatedImageSources.find(card => card.text.includes('133/176'))?.image).toMatch(/^https:\/\/img\.cardcorpus\.com\/s1\/240\/.+\.avif$/);
  await expect.poll(async () => cards.locator('img').evaluateAll(images =>
    images.filter(image => (image as HTMLImageElement).naturalWidth > 0).length,
  ), { timeout: 30_000 }).toBeGreaterThanOrEqual(3);

  await cards.first().click();
  await expect(page.getByText('Other printings')).toBeVisible();
  await expect(page.locator('.printing')).toHaveCount(4);
  await expect.poll(() => page.locator('.printing img').evaluateAll(images =>
    images.filter(image => (image as HTMLImageElement).naturalWidth > 0).length,
  ), { timeout: 30_000 }).toBe(4);
  await page.screenshot({ path: path.join(screenshots, 'desktop-printing-details.png') });
  await page.locator('.close').click();

  await search.fill('');
  await page.getByRole('button', { name: 'Filters' }).click();
  await page.getByLabel('Language').selectOption('JP');
  await page.getByLabel('Rarity').selectOption({ label: 'Promo' });
  const filtered = page.locator('article.card');
  await expect.poll(() => filtered.count()).toBeGreaterThan(0);
  for (const text of await filtered.allTextContents()) {
    expect(text).toContain('JP');
    expect(text).toContain('Promo');
  }
});

test('mobile layout keeps two image cards readable and controls on screen', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await openSharedCollection(page);
  const screenshots = path.resolve('.cache/playwright');
  fs.mkdirSync(screenshots, { recursive: true });
  await page.getByPlaceholder('Search card name, collector number, or expansion…').fill('243/SM-P');
  const cards = page.locator('article.card');
  await expect.poll(() => cards.count()).toBe(4);
  await expect(cards).toHaveCount(4);
  await expect.poll(() => cards.locator('img').evaluateAll(images =>
    images.filter(image => (image as HTMLImageElement).naturalWidth > 0).length,
  ), { timeout: 30_000 }).toBe(4);
  await page.screenshot({ path: path.join(screenshots, 'mobile-related-printings.png'), fullPage: true });
  const geometry = await page.evaluate(() => ({
    viewport: window.innerWidth,
    document: document.documentElement.scrollWidth,
    cardWidth: document.querySelector('article.card')?.getBoundingClientRect().width || 0,
    gridColumns: getComputedStyle(document.querySelector('.grid')!).gridTemplateColumns,
  }));
  expect(geometry.document).toBeLessThanOrEqual(geometry.viewport);
  expect(geometry.cardWidth).toBeGreaterThan(150);
  expect(geometry.gridColumns.split(' ').length).toBe(2);
  await page.getByRole('button', { name: 'Filters' }).click();
  const languageFilter = page.getByLabel('Language');
  await expect(languageFilter).toBeVisible();
  expect((await languageFilter.boundingBox())!.x).toBeGreaterThanOrEqual(0);
  expect((await languageFilter.boundingBox())!.x + (await languageFilter.boundingBox())!.width).toBeLessThanOrEqual(390);
});
