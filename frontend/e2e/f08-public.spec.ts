import {test,expect} from '@playwright/test';
test('public landing is responsive in both themes and real CTAs navigate',async({page})=>{
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.goto('/');
 await expect(page.getByRole('heading',{name:'Make your next move count.'})).toBeVisible();
 await expect(page.locator('.sculpture')).toHaveAttribute('data-renderer','fallback');
 for(const theme of ['dark','light']){
  if(await page.locator('html').getAttribute('data-theme')!==theme)await page.getByRole('button',{name:'Toggle theme'}).click();
  for(const width of [1920,1440,1280,1024,768,390,360]){
   await page.setViewportSize({width,height:900});
   expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(width);
   await expect(page.getByRole('heading',{name:'Make your next move count.'})).toBeVisible();
  }
 }
 await page.getByRole('button',{name:'Open menu'}).click();
 await page.getByRole('navigation',{name:'Public navigation'}).getByText('Use cases').click();
 await page.getByRole('button',{name:'Growing businesses'}).click();
 await expect(page.getByRole('heading',{name:'Find the next decision that matters.'})).toBeVisible();
 await page.getByRole('link',{name:'Start your strategy'}).click();
 await expect(page).toHaveURL(/workspace/);
 await expect(page.getByRole('heading',{name:'Clarity for your next move.'})).toBeVisible();
 await expect(page.locator('html')).toHaveAttribute('data-theme','light');
});
test('desktop WebGL scene renders actual canvas; context loss uses the fallback',async({page})=>{
 await page.setViewportSize({width:1100,height:800});
 await page.goto('/');
 await expect(page.locator('.sculpture')).toHaveAttribute('data-renderer','live',{timeout:60000});
 await expect(page.locator('.sculpture canvas')).toBeVisible();
 // Test the actual installed context loss listener without inventing rendering success.
 await page.locator('.sculpture canvas').evaluate(canvas=>canvas.dispatchEvent(new Event('webglcontextlost',{cancelable:true})));
 await expect(page.locator('.sculpture')).toHaveAttribute('data-renderer','fallback');
 await expect(page.locator('.sculpture-fallback')).toBeVisible();
});
test('workspace settings persist and all primary tools are reachable',async({page})=>{
 await page.goto('/workspace');
 await expect(page.getByRole('heading',{name:'Clarity for your next move.'})).toBeVisible();
 const links=[['Financial intelligence','Advanced financial analysis'],['Market intelligence','Advanced market sizing'],['Business strategy','Strategy brief'],['Scenario analysis','Financial scenario planner'],['Reports','Report studio'],['My projects','Project advisor'],['Settings','Settings']];
 for(const [button,heading] of links){
  await page.locator('.sidenav').getByRole('button',{name:button,exact:true}).click();
  await expect(page.getByRole('heading',{name:heading,exact:true}).first()).toBeVisible();
 }
 await page.getByLabel('Theme preference').selectOption('light');
 await page.reload();
 await expect(page.getByLabel('Theme preference')).toHaveValue('light');
 await expect(page.locator('html')).toHaveAttribute('data-theme','light');
 await page.setViewportSize({width:360,height:800});
 await page.getByRole('button',{name:'Open workspace menu'}).click();
 await page.locator('.sidenav').getByRole('button',{name:'Overview',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Clarity for your next move.'})).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(360);
});
test('real pending calls show all three loader variants and errors are recoverable',async({page})=>{
 await page.emulateMedia({reducedMotion:'reduce'});
 let release:()=>void=()=>{};
 const wait=new Promise<void>(r=>release=r);
 await page.route('**/api/v1/auth/mode',async route=>{await wait;await route.continue();});
 await page.goto('/workspace?view=new-analysis');
 await expect(page.locator('[data-loader=cinematic]')).toBeVisible();
 release();
 await expect(page.getByRole('heading',{name:'What are you building?'})).toBeVisible();
 let resolveOverview:()=>void=()=>{};
 const overviewWait=new Promise<void>(r=>resolveOverview=r);
 await page.route('**/api/v1/conversations?limit=10',async route=>{await overviewWait;await route.continue();});
 await page.locator('.sidenav').getByRole('button',{name:'Overview',exact:true}).click();
 await expect(page.locator('[data-loader=glass]')).toBeVisible();
 resolveOverview();
 await page.locator('.sidenav').getByRole('button',{name:'New analysis',exact:true}).click();
 let resolveStudio:()=>void=()=>{};
 const studioWait=new Promise<void>(r=>resolveStudio=r);
 await page.route('**/api/v1/studio',async route=>{await studioWait;await route.continue();});
 await page.getByRole('button',{name:/Meal subscription/}).click();
 await page.getByRole('button',{name:'Analyze idea',exact:true}).click();
 await expect(page.locator('[data-loader=metal]')).toBeVisible();
 resolveStudio();
 await expect(page.getByRole('heading',{name:'Meal subscription',exact:true})).toBeVisible();
 await page.unroute('**/api/v1/auth/mode');
 await page.route('**/api/v1/auth/mode',route=>route.abort());
 await page.reload();
 await expect(page.getByRole('heading',{name:'Workspace unavailable'})).toBeVisible();
 await page.unroute('**/api/v1/auth/mode');
 await page.getByRole('button',{name:'Retry connection'}).click();
 await expect(page.getByRole('heading',{name:'What are you building?'})).toBeVisible();
});
