import { test, expect } from '@playwright/test';

test('guarded tools require explicit assumptions and block specific factual answers', async ({ page }) => {
  await page.goto('/workspace?view=new-analysis');
  await page.getByRole('button', { name: 'Guarded tools', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Guarded tools' })).toBeVisible();
  const tool=page.locator('.guarded-tools');
  const calculate = page.getByRole('button', {name:'Check and calculate'});
  const consent = page.getByRole('checkbox', {name:'I confirm the entered values are my assumptions; blank fields are unknown.'});
  await expect(calculate).toBeDisabled();
  await consent.check();
  await calculate.click();
  await expect(tool.getByText('No calculation performed. Please enter:')).toBeVisible();
  const inputs = {
    'First-month paid units':'100', 'Selling price per unit':'100', 'Variable cost per unit':'60',
    'Monthly fixed expenses':'2000', 'Cash before setup':'10000', 'One-time setup cost':'5000',
    'Monthly demand growth (fraction)':'0',
  };
  for (const [label,value] of Object.entries(inputs)) await tool.getByLabel(label,{exact:true}).fill(value);
  await expect(calculate).toBeDisabled();
  await consent.check(); await calculate.click();
  await expect(tool.getByText('Closing cash: 29000.00',{exact:true})).toBeVisible();
  await page.setViewportSize({width:360,height:920});
  expect(await page.evaluate(()=>document.body.scrollWidth)).toBe(360);
  await tool.getByLabel('Selling price per unit',{exact:true}).fill('120');
  await expect(tool.getByText('Closing cash: 29000.00',{exact:true})).toHaveCount(0);
  await expect(calculate).toBeDisabled();
  await tool.getByLabel('What do you need?').selectOption('specific_fact');
  await tool.getByLabel('Question',{exact:true}).fill('Exact current percentage of local customers buying this product?');
  await page.getByRole('button',{name:'Check evidence'}).click();
  await expect(tool.getByText('Needs verified evidence.',{exact:false})).toBeVisible();
  await tool.getByLabel('What do you need?').selectOption('general_guidance');
  await tool.getByLabel('Question',{exact:true}).fill('customer validation paid orders interviews');
  await page.getByRole('button',{name:'Check evidence'}).click();
  await expect(tool.getByText('General guidance only',{exact:false})).toBeVisible();
  await expect(page.getByRole('link',{name:'Source'}).first()).toBeVisible();
});
