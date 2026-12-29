import {test,expect,type Page} from '@playwright/test';
test.skip(process.env.BIZPILOT_BROWSER_AUTH!=='1','Run against the authentication-required API instance.');
const credentials=()=>({email:'f08-'+Date.now()+'-'+Math.random().toString(36).slice(2)+'@example.test',password:'Test-Only-Password-2026!'});
async function register(page:Page,user:ReturnType<typeof credentials>){
 await page.goto('/workspace?register=1');
 await page.getByLabel('Email').fill(user.email);await page.getByLabel('Password').fill(user.password);
 await page.getByRole('button',{name:'Register and sign in'}).click();
 await page.getByRole('button',{name:'Open workspace'}).click();
 await expect(page.getByText('Signed in as '+user.email)).toBeVisible();
}
test('real authenticated owner workflow: onboarding, assumptions, strategy, scenarios, snapshot PDF and isolation',async({page,browser,request})=>{
 const user=credentials();await register(page,user);
 await page.locator('.sidenav').getByRole('button',{name:'Project advisor',exact:true}).click();
 const title='F08 private business '+Date.now();
 await page.getByRole('button',{name:'New project',exact:true}).click();
 await page.getByLabel('Project title').fill(title);
 await page.getByLabel('Business description').fill('Subscription tiffin service for office customers in Indore');
 await page.getByLabel('Geography',{exact:true}).fill('Indore');
 await page.getByLabel('Provide business model assumptions').check();
 const created=page.waitForResponse(r=>r.url().endsWith('/conversations')&&r.status()===201);
 await page.getByRole('button',{name:'Create project',exact:true}).click();
 const {id}=await (await created).json();
 await page.getByLabel('Project question').fill('Calculate profit; monthly units 1500; price ₹150; unit cost ₹90; fixed cost ₹60,000');
 await page.getByRole('button',{name:'Send project message'}).click();
 await page.getByRole('button',{name:'Confirm project assumptions'}).click();
 await expect(page.getByRole('table',{name:'Current operating metrics'})).toContainText('30000.00');
 await page.getByLabel('Project question').fill('How do I plan a go-to-market strategy?');
 await page.getByRole('button',{name:'Send project message'}).click();
 await expect(page.locator('.advisor-answer').last()).toBeVisible();
 await page.getByRole('button',{name:'Open advanced project inputs'}).click();
 for(const [label,value] of [['Starting monthly units / active subscribers','100'],['Price per sale / monthly subscriber / transaction value','100'],['All variable costs per unit','40'],['Monthly fixed expenses','1000'],['Initial available cash','10000'],['Upfront startup cost','0'],['Net monthly unit growth (%)','0']])await page.locator('.advisor-main').getByLabel(label,{exact:true}).fill(value);
 await page.locator('.advisor-main').getByLabel('I confirm these assumptions and periods are correct.').check();
 await page.getByRole('button',{name:'Calculate advanced finance'}).click();
 await expect(page.getByRole('heading',{name:'Base results (INR)'})).toBeVisible();
 await page.getByRole('button',{name:'Attach confirmed finance'}).click();
 await expect(page.getByRole('table',{name:'Current operating metrics'})).toContainText('5000.00');
 await page.getByRole('button',{name:'Save current project plan'}).click();
 await page.getByRole('button',{name:'Open snapshot 1',exact:true}).click();
 await expect(page.getByText('Closing cash: 70000.00',{exact:true})).toBeVisible();
 const pdf=page.waitForEvent('download');await page.getByRole('button',{name:'Download PDF 1',exact:true}).click();expect((await pdf).suggestedFilename()).toBe('bizpilot-plan.pdf');
 await page.locator('.sidenav').getByRole('button',{name:'Overview',exact:true}).click();
 await expect(page.getByLabel('Overview project')).toBeVisible();
 await expect(page.getByText('Calculated from confirmed inputs in '+title+'.',{exact:false})).toBeVisible();
 const other=await browser.newPage();
 try{
  await register(other,credentials());
  await other.locator('.sidenav').getByRole('button',{name:'Project advisor',exact:true}).click();
  await expect(other.getByRole('button',{name:title,exact:true})).toHaveCount(0);
  const unauth=await request.get('/api/v1/conversations/'+id);expect(unauth.status()).toBe(401);
 }finally{await other.close();}
 await page.getByRole('button',{name:'Log out'}).click();
 await expect(page.getByRole('heading',{name:'Sign in'})).toBeVisible();
 await page.getByLabel('Email').fill(user.email);await page.getByLabel('Password').fill(user.password);await page.getByRole('button',{name:'Sign in',exact:true}).click();
 await page.locator('.sidenav').getByRole('button',{name:'Project advisor',exact:true}).click();
 await page.getByRole('button',{name:title,exact:true}).click();
 await expect(page.getByRole('button',{name:'Open snapshot 1',exact:true})).toBeVisible();
});
