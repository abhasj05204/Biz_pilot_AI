import {test,expect,type Page} from '@playwright/test';

const overlay=(page:Page)=>page.locator('[data-page-transition]');
test.beforeEach(async({page})=>{
 await page.addInitScript(()=>{
  const stamp=()=>document.querySelectorAll<HTMLElement>('[data-page-transition]').forEach(node=>{
   if(!node.dataset.testMountedAt)node.dataset.testMountedAt=String(performance.now());
  });
  new MutationObserver(stamp).observe(document,{childList:true,subtree:true});
 });
});
async function completed(page:Page,kind:string,duration:number){
 const target=overlay(page);
 await expect(target).toHaveAttribute('data-page-transition',kind);
 // Observe the animation itself, not request duration or a screenshot of a static mark.
 const measured=await target.evaluate(async node=>{
  const initial=Number((node as HTMLElement).dataset.testMountedAt);
  const letters=Array.from(node.querySelectorAll('.bp-loader-word span'));
  const last=letters.at(-1)!;
  const delays=letters.map(el=>parseFloat(getComputedStyle(el).animationDelay));
  await Promise.all(letters.flatMap(el=>el.getAnimations()).map(a=>a.finished));
  const fullWord=getComputedStyle(last).opacity;
  const visibleAtCompletion=node.isConnected&&getComputedStyle(node).opacity!=='0';
  await new Promise<void>(resolve=>{
   const observer=new MutationObserver(()=>{if(!node.isConnected){observer.disconnect();resolve();}});
   observer.observe(document.body,{childList:true,subtree:true});
   if(!node.isConnected){observer.disconnect();resolve();}
  });
  return {elapsed:performance.now()-initial,delays,word:letters.map(el=>el.textContent).join(''),fullWord,visibleAtCompletion};
 });
 expect(measured.word).toBe('BIZPILOTAI');
 expect(measured.delays).toEqual([...measured.delays].sort((a,b)=>a-b));
 expect(new Set(measured.delays).size).toBe(9);
 expect(measured.fullWord).toBe('1');
 expect(measured.visibleAtCompletion).toBe(true);
 // Time from DOM insertion, not from when Playwright found the element.
 expect(measured.elapsed).toBeGreaterThanOrEqual(duration-50);
 await expect(target).toHaveCount(0);
}

test('initial cinematic and all major page transitions finish in both themes',async({page})=>{
 test.setTimeout(120000);
 await page.emulateMedia({reducedMotion:'no-preference'});
 await page.route('**/api/v1/**',route=>route.fulfill({json:route.request().url().endsWith('/auth/mode')?{required:false}:[]}));
 await page.addInitScript(()=>localStorage.setItem('bizpilot-theme','dark'));
 await page.goto('/');
 await completed(page,'cinematic',2500);
 await page.goto('/workspace');
 await completed(page,'cinematic',2000);
 const nav=page.locator('.sidenav');
 const destinations=[['Financial intelligence','metal'],['Market intelligence','metal'],['Business strategy','metal'],['Scenario analysis','metal'],['Reports','metal'],['My projects','glass'],['Project advisor','glass'],['Saved plans','glass'],['New analysis','metal'],['Manual tools','metal'],['Guarded tools','metal'],['Guide','glass'],['Settings','glass'],['Overview','glass']];
 for(const [name,kind] of destinations){
  await nav.getByRole('button',{name,exact:true}).click();
  await completed(page,kind,1500);
  await expect(nav.getByRole('button',{name,exact:true})).toHaveAttribute('aria-current','page');
 }
 await page.getByRole('button',{name:'Toggle theme'}).click();
 await expect(page.locator('html')).toHaveAttribute('data-theme','light');
 await page.setViewportSize({width:390,height:844});
 await page.getByRole('button',{name:'Open workspace menu'}).click();
 await nav.getByRole('button',{name:'Financial intelligence',exact:true}).click();
 await completed(page,'metal',1500);
 await page.goBack();
 await completed(page,'glass',1500);
 await page.goForward();
 await completed(page,'metal',1500);
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.getByRole('button',{name:'Open workspace menu'}).click();
 await nav.getByRole('button',{name:'Overview',exact:true}).click();
 await expect(overlay(page)).toHaveCount(0);
 await expect(page.getByRole('heading',{name:'Clarity for your next move.'})).toBeVisible();
});

test('auth page transitions and successful sign-in do not depend on API speed',async({page})=>{
 await page.route('**/api/v1/**',route=>{
  const path=new URL(route.request().url()).pathname;
  const result=path.endsWith('/auth/mode')?{required:true}:path.endsWith('/auth/capabilities')?{google:false,apple:false,email:false,require_verified_email:false}:path.endsWith('/auth/register')||path.endsWith('/auth/me')?{email:'test@example.com'}:path.endsWith('/auth/login')?{access_token:'test-token'}:[];
  return route.fulfill({json:result});
 });
 await page.goto('/workspace');
 await completed(page,'cinematic',2000);
 await page.getByRole('button',{name:'Create an account'}).click();
 await completed(page,'cinematic',2000);
 await page.getByLabel('Email',{exact:true}).fill('test@example.com');
 await page.getByLabel('Password',{exact:true}).fill('test-password-123');
 await page.getByRole('button',{name:'Create account',exact:true}).click();
 await completed(page,'cinematic',2000);
 await expect(page.getByRole('heading',{name:'Sign in'})).toBeVisible();
 await expect(page.getByRole('status')).toContainText('Account created successfully');
 await page.getByLabel('Password',{exact:true}).fill('test-password-123');
 await page.getByRole('button',{name:'Sign in',exact:true}).click();
 await completed(page,'cinematic',2000);
 await page.getByRole('button',{name:'Open workspace'}).click();
 await completed(page,'glass',1500);
 await expect(page.locator('.studio')).toBeVisible();
});
