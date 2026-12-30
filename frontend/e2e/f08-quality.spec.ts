import {test,expect} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import {mkdirSync} from 'node:fs';
test('F08 visual evidence and WCAG automated scan for public and workspace themes',async({page},info)=>{
 test.setTimeout(150000);
 const evidence='test-results/f08-visual';mkdirSync(evidence,{recursive:true});
 await page.setViewportSize({width:1440,height:900});
 const issues:{surface:string;violations:unknown[]}[]=[];
 async function audit(surface:string){
  const result=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
  issues.push({surface,violations:result.violations.map(v=>({id:v.id,impact:v.impact,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))});
 }
 await page.goto('/');await expect(page.getByRole('heading',{name:'Make your next move count.'})).toBeVisible();
 await expect(page.locator('.sculpture')).toHaveAttribute('data-renderer',/live|fallback/,{timeout:30000});
 await expect(page.locator('[data-page-transition]')).toHaveCount(0);await page.screenshot({path:evidence+'/landing-dark.png'});await audit('landing dark');
 await page.getByRole('button',{name:'Toggle theme'}).click();await expect(page.locator('html')).toHaveAttribute('data-theme','light');await page.screenshot({path:evidence+'/landing-light.png'});await audit('landing light');
 await page.setViewportSize({width:390,height:844});await page.screenshot({path:evidence+'/landing-mobile-light.png'});await page.getByRole('button',{name:'Toggle theme'}).click();await page.screenshot({path:evidence+'/landing-mobile-dark.png'});await page.getByRole('button',{name:'Toggle theme'}).click();
 await page.setViewportSize({width:1440,height:900});await page.goto('/workspace');await expect(page.getByRole('heading',{name:/Clarity for your next move/})).toBeVisible();
 await expect(page.getByRole('heading',{name:'Business snapshot'})).toBeVisible();
 await expect(page.locator('[data-page-transition]')).toHaveCount(0);await page.screenshot({path:evidence+'/workspace-light.png'});await audit('workspace light');
 await page.getByRole('button',{name:'Toggle theme'}).click();await expect(page.locator('html')).toHaveAttribute('data-theme','dark');await page.screenshot({path:evidence+'/workspace-dark.png'});await audit('workspace dark');
 await page.setViewportSize({width:390,height:844});await page.screenshot({path:evidence+'/workspace-mobile-dark.png'});await page.getByRole('button',{name:'Toggle theme'}).click();await page.screenshot({path:evidence+'/workspace-mobile-light.png'});
 expect(await page.evaluate(()=>document.body.scrollWidth)).toBe(390);
 await info.attach('axe-results',{body:JSON.stringify(issues,null,2),contentType:'application/json'});
 console.log('F08 accessibility:',JSON.stringify(issues));
 expect(issues.flatMap(i=>i.violations)).toEqual([]);
});
