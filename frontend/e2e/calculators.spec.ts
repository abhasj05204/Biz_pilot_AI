import { expect, test } from '@playwright/test';

test('manual calculations use the API and clear stale results', async ({page}) => {
  await page.goto('/workspace?view=new-analysis');
  await page.getByRole('button', {name:'Manual tools', exact:true}).click();
  await page.getByRole('button', {name:'Calculators', exact:true}).click();
  const panel = page.locator('section').filter({has:page.getByRole('heading', {name:'Business calculators'})}).last();
  const calculate = panel.getByRole('button', {name:'Calculate', exact:true});
  await calculate.click();
  await expect(panel.locator('dd')).toHaveText(['10000.00','-1000.00','40.00','125','12.00']);
  await panel.getByLabel('Monthly units sold').fill('125');
  await expect(panel.locator('dd')).toHaveCount(0);
  await calculate.click();
  await expect(panel.getByText('No operating loss')).toBeVisible();
  await panel.getByRole('combobox').selectOption('market_size');
  await expect(panel.locator('dd')).toHaveCount(0);
  await calculate.click();
  await expect(panel.locator('dd')).toHaveText(['5000000.00','2000000.00','100000.00']);
  await panel.locator('[name="capture_pct"]').fill('101');
  await expect(panel.locator('input:invalid')).toHaveCount(1);
});
