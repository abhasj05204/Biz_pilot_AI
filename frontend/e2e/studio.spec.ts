import {test,expect} from '@playwright/test';

test('local founder report fits mobile, recalculates and saves without a provider',async({page,request})=>{
  await page.goto('/workspace?view=new-analysis');
  for(const width of [1440,768,360]){
    await page.setViewportSize({width,height:920});
    await expect(page.getByRole('heading',{name:'What are you building?'})).toBeVisible();
    expect(await page.evaluate(()=>document.body.scrollWidth)).toBe(width);
  }
  const click=(name:string)=>page.getByRole('button',{name,exact:true}).first().click();
  await page.getByRole('button',{name:/Meal subscription/}).click();
  await click('Analyze idea');
  await click('Financials');
  await expect(page.getByRole('table',{name:'Monthly financial projection'})).toContainText('29,000');
  await click('Edit assumptions');
  await page.getByLabel('Starting capital').fill('11000');
  await click('Generate report');
  await expect(page.locator('.report')).toContainText('30,000');
  const response=page.waitForResponse(r=>r.url().endsWith('/saved-plans')&&r.status()===201);
  await click('Save plan');
  const {id}=await (await response).json();
  try{
    await page.getByRole('button',{name:'Open workspace menu'}).click();
    await click('Saved plans');
    await click('Open');
    await click('Full plan');
    await expect(page.getByRole('table',{name:'Monthly financial projection'})).toContainText('30,000');
    expect(await page.evaluate(()=>document.body.scrollWidth)).toBe(360);
    const pdf=page.waitForEvent('download');
    const exportRequest=page.waitForRequest(r=>r.url().endsWith('/saved-plans/'+id+'/pdf')&&r.method()==='GET');
    await click('Export PDF');
    await exportRequest;
    expect((await pdf).suggestedFilename()).toBe('bizpilot-plan.pdf');
  }finally{await request.delete('/api/v1/saved-plans/'+id)}
});
