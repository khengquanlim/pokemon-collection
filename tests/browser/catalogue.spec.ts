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
  await expect(page.getByPlaceholder('Search card name, collector number, or expansion…')).toBeVisible();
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
  await expect(page.getByText('Related printings')).toBeVisible();
  await expect(page.locator('.printing')).toHaveCount(4);
  await expect.poll(() => page.locator('.printing img').evaluateAll(images =>
    images.filter(image => (image as HTMLImageElement).naturalWidth > 0).length,
  ), { timeout: 30_000 }).toBe(4);
  await page.screenshot({ path: path.join(screenshots, 'desktop-printing-details.png') });
  await page.locator('.close').click();

  await search.fill('');
  await page.getByRole('button', { name: 'Filters' }).click();
  await page.locator('.filters label').filter({ hasText: 'Language' }).locator('select').selectOption('JP');
  await page.getByLabel('Rarity').selectOption({ label: 'Promo' });
  await expect(page.locator('.completion')).toHaveCount(0);
  await page.getByLabel('Expansion').selectOption({ index: 1 });
  await expect(page.locator('.completion')).toBeVisible();
  await page.getByLabel('Expansion').selectOption('All expansions');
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
  await cards.first().click();
  await expect(page.getByRole('dialog', { name: /card details/i })).toBeVisible();
  await page.screenshot({ path: path.join(screenshots, 'mobile-card-detail.png') });
  await page.getByRole('button', { name: 'Close details' }).click();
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
  await page.screenshot({ path: path.join(screenshots, 'mobile-filter.png') });
  const languageFilter = page.locator('.filters label').filter({ hasText: 'Language' }).locator('select');
  await expect(languageFilter).toBeVisible();
  expect((await languageFilter.boundingBox())!.x).toBeGreaterThanOrEqual(0);
  expect((await languageFilter.boundingBox())!.x + (await languageFilter.boundingBox())!.width).toBeLessThanOrEqual(390);
});

test('binder layout stays readable without horizontal overflow from phone to wide desktop', async ({ page }) => {
  await openSharedCollection(page);
  for (const width of [360, 390, 430, 768, 1280, 1440, 1920]) {
    await page.setViewportSize({ width, height: 900 });
    const measurements = await page.evaluate(() => {
      const card = document.querySelector('article.card')!;
      const image = card.querySelector('.photo img') as HTMLImageElement;
      const imageBox = (image || card.querySelector('.photo')!).getBoundingClientRect();
      return {
        viewport: innerWidth,
        document: document.documentElement.scrollWidth,
        columns: getComputedStyle(document.querySelector('.grid')!).gridTemplateColumns.split(' ').length,
        imageFit: image ? getComputedStyle(image).objectFit : 'contain',
        imageBox: imageBox.toJSON(),
        cardBox: card.getBoundingClientRect().toJSON(),
        identifier: card.querySelector('.cardFoot b')?.getBoundingClientRect().toJSON(),
      };
    });
    expect(measurements.document, `horizontal overflow at ${width}px`).toBeLessThanOrEqual(width);
    expect(measurements.imageFit).toBe('contain');
    expect(measurements.imageBox.width).toBeGreaterThan(0);
    expect(measurements.imageBox.height).toBeGreaterThan(0);
    expect(measurements.identifier?.width).toBeGreaterThan(0);
    if (width <= 600) expect(measurements.columns, `mobile columns at ${width}px`).toBe(2);
    if (width >= 1280) expect(measurements.columns, `desktop columns at ${width}px`).toBeGreaterThanOrEqual(5);
  }
});

test('settings has no stray plus markers and manual registration is collapsed', async ({ page }) => {
  await openSharedCollection(page);
  await page.getByRole('button', { name: 'Settings' }).click();
  await page.screenshot({ path: path.join('.cache/playwright', 'settings.png') });
  await expect(page.getByText('Register a missing card')).toBeVisible();
  await expect(page.locator('.manualSection')).not.toHaveAttribute('open', '');
  await expect(page.locator('.settings')).not.toContainText(/^\+/m);
  await page.locator('.manualSection summary').click();
  await expect(page.getByLabel('Printed name')).toBeVisible();
});

test('detail modal fits mobile viewport, supports preview and related-printing navigation', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 });
  await openSharedCollection(page);
  await page.getByPlaceholder('Search card name, collector number, or expansion…').fill('243/SM-P');
  const cards = page.locator('article.card');
  await expect(cards).toHaveCount(4);
  await cards.first().click();
  const modal = page.getByRole('dialog', { name: /card details/i });
  await expect(modal).toBeVisible();
  const modalBox = await modal.boundingBox();
  expect(modalBox!.width).toBeLessThanOrEqual(360);
  expect(modalBox!.height).toBeLessThanOrEqual(780);
  await modal.getByRole('button', { name: /view card full screen/i }).click();
  await expect(page.getByRole('dialog', { name: 'Full-screen card image' })).toBeVisible();
  await page.getByRole('button', { name: 'Close preview' }).click();
  await modal.getByRole('button', { name: /133\/176/ }).click();
  await expect(modal.getByRole('heading', { name: 'Eevee' })).toBeVisible();
  await expect(modal.locator('.details > p').filter({ hasText: '133/176' })).toBeVisible();
  await page.getByRole('button', { name: 'Close details' }).click();
  await expect(page.locator('article.card')).toHaveCount(4);
});
