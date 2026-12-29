import { expect, test } from '@playwright/test';

test('routes a follow-up, shows its inputs and calculates after confirmation', async ({ page }) => {
  await page.goto('/workspace?view=new-analysis');
  await page.getByRole('button', { name: 'Manual tools', exact: true }).click();
  await page.getByRole('button', { name: 'Ask BizPilot', exact: true }).click();
  await page.getByLabel('Business question', { exact: true }).fill(
    'Calculate profit; monthly units 200; price ₹500; unit cost ₹250; fixed cost ₹1,20,000 per year',
  );
  await page.getByRole('button', { name: 'Ask', exact: true }).click();
  await expect(page.getByText('Missing inputs: cash')).toBeVisible();
  await page.getByLabel('Follow-up question').fill('cash ₹1 lakh');
  await page.getByRole('button', { name: 'Ask', exact: true }).click();
  await expect(page.getByText('Confirm these inputs before calculating.')).toBeVisible();
  await expect(page.getByText('Monthly operating profit')).toHaveCount(0);
  await page.getByRole('button', { name: 'Confirm and calculate' }).click();
  await expect(page.getByText('40000.00', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Start a new question' }).click();
  await expect(page.getByText('40000.00', { exact: true })).toHaveCount(0);
});
