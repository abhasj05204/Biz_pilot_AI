import { expect, test } from '@playwright/test';

const fact = {
  evidence_id: 'wdi-fixture-ind-2020', title: 'GDP', country: 'India', country_code: 'IND',
  indicator: 'NY.GDP.MKTP.CD', year: 2020, value: '123.45', unit: 'current US$',
  url: 'https://data.worldbank.org/indicator/NY.GDP.MKTP.CD',
  snapshot_date: '2026-12-29', publication_date: null, source_sha256: 'a'.repeat(64),
  scope: 'Historical national statistic; not a live estimate.',
  license: 'CC BY 4.0', license_url: 'https://creativecommons.org/licenses/by/4.0/',
  kind: 'historical_statistic',
};
const evidence = { status: 'verified_facts', evidence: [], retrieval_mode: null, facts: [fact], detail: 'Historical evidence only.' };

test('renders a synthetic historical evidence response in both tools', async ({ page }) => {
  await page.route('**/api/v1/guarded/route', route => route.fulfill({ json: [{
    intent: 'market_research', status: 'verified_facts', message: 'Historical evidence only.',
    inputs: {}, missing: [], issues: {}, currency: null, result: null, evidence,
  }] }));
  await page.route('**/api/v1/guarded/evidence', route => route.fulfill({ json: evidence }));
  await page.goto('/workspace?view=new-analysis');
  await page.getByRole('button', { name: 'Manual tools', exact: true }).click();
  await page.getByRole('button', { name: 'Ask BizPilot', exact: true }).click();
  await page.getByLabel('Business question', { exact: true }).fill('India GDP 2020');
  await page.getByRole('button', { name: 'Ask', exact: true }).click();
  await expect(page.getByText('123.45 current US$', { exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: /World Bank WDI/ })).toHaveAttribute('href', fact.url);
  await page.getByRole('button', { name: 'Guarded tools', exact: true }).click();
  await page.locator('.guarded-tools').getByLabel('What do you need?').selectOption('specific_fact');
  await page.locator('.guarded-tools').getByLabel('Question', { exact: true }).fill('India GDP 2020');
  await page.getByRole('button', { name: 'Check evidence' }).click();
  await expect(page.locator('.guarded-tools').getByText('123.45 current US$', { exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'CC BY 4.0' })).toHaveAttribute('href', fact.license_url);
});
