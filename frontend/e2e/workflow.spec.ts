import {test,expect} from '@playwright/test';
test('compose, save, retrieve and export a plan',async({page,request})=>{
 const title='Browser test '+Date.now();
 let id:string|undefined;
 await page.route('**/api/v1/intelligence/grounded',route=>route.fulfill({json:{
 analysis:{summary:'Fixture analysis',assumptions:['Demand unknown'],risks:[{category:'market',description:'Demand',likelihood:'unknown',impact:'unknown',mitigation:'Pilot'}],audiences:[{segment:'Students',needs:['Meals'],validation_method:'Interview'}],monetization:[{revenue_model:'Subscription',pricing_approach:'Pilot',assumptions:['Price unknown']}],launch_steps:[{action:'Pilot',channel:'Campus',success_metric:'Orders'}],validation_questions:['Will customers pay?']},citations:['E1'],evidence:[{evidence_id:'E1',source_id:'s1',title:'Notes',url:'https://example.org',word_offset:0,excerpt:'Fixture evidence'}]}}));
 try{
  await page.goto('/workspace?view=new-analysis');
  await page.getByRole('button',{name:'Manual tools'}).click();
  await page.getByRole('button',{name:'Business plan',exact:true}).click();
  await expect(page.getByRole('button',{name:'Preview business plan'})).toBeDisabled();
  await page.getByRole('button',{name:'AI analysis',exact:true}).click();
  await page.getByLabel('Business idea').fill('A local meal subscription service');
  await page.getByRole('button',{name:'Generate grounded analysis'}).click();
  await expect(page.getByText('Fixture analysis')).toBeVisible();
  await page.getByRole('button',{name:'Business models',exact:true}).click();
  await page.getByRole('button',{name:'Compare models'}).click();
  await expect(page.getByText('Rule score:',{exact:false}).first()).toBeVisible();
  await page.getByRole('button',{name:'Financial planner',exact:true}).click();
  await page.getByRole('button',{name:'Calculate 12-month scenarios'}).click();
  await expect(page.getByRole('heading',{name:'Scenario comparison'})).toBeVisible();
  await page.getByRole('button',{name:'Business plan',exact:true}).click();
  await page.getByLabel('Plan title').fill(title);
  await page.getByRole('button',{name:'Preview business plan'}).click();
  await expect(page.getByText('Closing cash: 29000.00 INR')).toBeVisible();
  const saved=page.waitForResponse(r=>r.url().endsWith('/api/v1/saved-plans')&&r.request().method()==='POST');
  await page.getByRole('button',{name:'Save to database'}).click();
  const response=await saved;expect(response.status()).toBe(201);id=(await response.json()).id;
  await expect(page.getByText('Saved successfully.',{exact:false})).toBeVisible();
  const download=page.waitForEvent('download');
  await page.getByRole('button',{name:'Download PDF'}).click();
  expect((await download).suggestedFilename()).toBe('bizpilot-plan.pdf');
  await page.getByRole('navigation').getByRole('button',{name:'Saved plans',exact:true}).click();
  await page.getByRole('button',{name:'Refresh history'}).click();
  const record=page.locator('article').filter({has:page.getByRole('heading',{name:title,exact:true})});
  await expect(record).toBeVisible();
  await record.getByRole('button',{name:'View summary'}).click();
  await expect(page.getByText('Fixture analysis').last()).toBeVisible();
  const pdf=await request.get('http://127.0.0.1:8000/api/v1/saved-plans/'+id+'/pdf');
  expect(pdf.ok()).toBeTruthy();expect((await pdf.body()).subarray(0,5).toString()).toBe('%PDF-');
  await page.getByRole('button',{name:'AI analysis',exact:true}).click();
  await page.getByLabel('Business idea').fill('A different business idea');
  await page.getByRole('button',{name:'Business plan',exact:true}).click();
  await expect(page.getByRole('button',{name:'Preview business plan'})).toBeDisabled();
 }finally{if(id)await request.delete('http://127.0.0.1:8000/api/v1/saved-plans/'+id);}
});
