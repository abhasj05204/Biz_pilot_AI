import {test,expect,type Page} from '@playwright/test';

const overlay=(page:Page)=>page.locator('[data-page-transition]');
type RecordEntry={kind:string;word:string;delays:number[];start:number;end?:number;fullWord?:string;visibleAtCompletion?:boolean;animationCount?:number;read?:boolean};
test.beforeEach(async({page})=>{
 await page.addInitScript(()=>{
  const original=HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext=function(this:HTMLCanvasElement,type:string,...args:unknown[]){
   if(type==='webgl'||type==='webgl2'||type==='experimental-webgl')return null;
   return Reflect.apply(original,this,[type,...args]);
  } as typeof original;
  const records:RecordEntry[]=[];
  (window as typeof window & {transitionRecords:RecordEntry[]}).transitionRecords=records;
  const seen=new Map<Element,RecordEntry>();
  new MutationObserver(()=>{
   for(const [node,record] of seen){
    if(!node.isConnected&&record.end===undefined)record.end=performance.now();
    if(node.isConnected&&node.classList.contains('bp-page-transition-settled')){
     const last=node.querySelector('.bp-loader-word span:last-child')!;
     record.fullWord=getComputedStyle(last).opacity;
     record.visibleAtCompletion=getComputedStyle(node).opacity!=='0';
    }
   }
   document.querySelectorAll<HTMLElement>('[data-page-transition]').forEach(node=>{
    if(seen.has(node))return;
    const letters=Array.from(node.querySelectorAll('.bp-loader-word span'));
    const record:RecordEntry={kind:node.dataset.pageTransition!,word:letters.map(el=>el.textContent).join(''),start:performance.now(),delays:letters.map(el=>parseFloat(getComputedStyle(el).animationDelay))};
    seen.set(node,record);records.push(record);
    record.animationCount=letters.flatMap(el=>el.getAnimations()).length;
   });
  }).observe(document,{childList:true,subtree:true,attributes:true,attributeFilter:['class']});
 });
});
async function completed(page:Page,kind:string,duration:number){
 // Record from DOM insertion: slow renderers may finish before Playwright attaches.
 await expect.poll(()=>page.evaluate(()=>(window as typeof window & {transitionRecords:RecordEntry[]}).transitionRecords?.find(r=>!r.read)?.end!==undefined),{timeout:30000}).toBe(true);
 const measured=await page.evaluate(()=>{
  const item=(window as typeof window & {transitionRecords:RecordEntry[]}).transitionRecords.find(r=>!r.read)!;
  item.read=true;return item;
 });
 expect(measured.kind).toBe(kind);
 expect(measured.word).toBe('BIZPILOTAI');
 expect(measured.delays).toEqual([...measured.delays].sort((a,b)=>a-b));
 expect(new Set(measured.delays).size).toBe(9);
 expect(measured.animationCount).toBe(9);
 expect(measured.fullWord).toBe('1');
 expect(measured.visibleAtCompletion).toBe(true);
 expect(measured.end!-measured.start).toBeGreaterThanOrEqual(duration-50);
 await expect(overlay(page)).toHaveCount(0);
}

test('landing entry shows the complete cinematic wordmark',async({page})=>{
 await page.emulateMedia({reducedMotion:'no-preference'});
 await page.goto('/',{waitUntil:'domcontentloaded'});
 await completed(page,'cinematic',2500);
 await expect(page.getByRole('heading',{name:'Make your next move count.'})).toBeVisible();
});
test('all major workspace page transitions finish in both themes',async({page})=>{
 test.setTimeout(180000);
 await page.emulateMedia({reducedMotion:'no-preference'});
 await page.route('**/api/v1/**',route=>route.fulfill({json:route.request().url().endsWith('/auth/mode')?{required:false}:[]}));
 await page.addInitScript(()=>localStorage.setItem('bizpilot-theme','dark'));
 await page.goto('/workspace',{waitUntil:'domcontentloaded'});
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
 await page.goto('/workspace',{waitUntil:'domcontentloaded'});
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

test('manual toolkit section navigation uses appropriate variants without replaying the active section',async({page})=>{
 await page.route('**/api/v1/**',route=>route.fulfill({json:route.request().url().endsWith('/auth/mode')?{required:false}:[]}));
 await page.goto('/workspace?view=tools',{waitUntil:'domcontentloaded'});
 await completed(page,'cinematic',2000);
 const sections=page.getByRole('navigation',{name:'Workspace sections'});
 for(const [label,kind] of [['Ask BizPilot','glass'],['Persistent advisor','glass'],['Calculators','metal'],['Market research','metal'],['Business plan','metal'],['Saved plans','glass']]){
  const button=sections.getByRole('button',{name:label,exact:true});
  await button.click();
  await completed(page,kind,1500);
  await expect(button).toHaveAttribute('aria-pressed','true');
  await button.click();
  await expect(overlay(page)).toHaveCount(0);
 }
});


test('decorative transition never intercepts an actionable report control',async({page})=>{
 await page.route('**/api/v1/**',route=>route.fulfill({json:route.request().url().endsWith('/auth/mode')?{required:false}:[]}));
 await page.goto('/workspace?view=overview',{waitUntil:'domcontentloaded'});
 await expect(overlay(page)).toHaveCSS('pointer-events','none');
 await completed(page,'cinematic',2000);
 await expect(overlay(page)).toHaveCount(0);
});
