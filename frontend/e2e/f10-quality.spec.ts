import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { mkdirSync } from 'node:fs';

const widths=[1920,1440,1280,1024,768,390,360];
const pages=['overview','advisor','projects','finance','market','strategy','scenarios','new-analysis','saved-plans','reports','tools','guarded','settings','guide'];
const evidence='test-results/f10-visual';

test('F10 public and workspace responsive contract at seven widths, both themes',async({page})=>{
 test.setTimeout(180000);
 mkdirSync(evidence,{recursive:true});
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.addInitScript(()=>localStorage.setItem('bizpilot-theme','dark'));
 for(const route of ['/','/workspace?view=overview']){
   await page.goto(route);
   if(route==='/')await expect(page.getByRole('heading',{name:'Make your next move count.'})).toBeVisible();
   else await expect(page.getByRole('heading',{name:'Business snapshot'})).toBeVisible();
   for(const theme of ['dark','light']){
     if(theme==='light')await page.getByRole('button',{name:'Toggle theme'}).click();
     await expect(page.locator('html')).toHaveAttribute('data-theme',theme);
     for(const width of widths){
       await page.setViewportSize({width,height:900});
       await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBe(width);
       if(width===1440||width===390)await page.screenshot({path:`${evidence}/${route==='/'?'landing':'overview'}-${theme}-${width}.png`});
     }
   }
 }
});

test('F10 every workspace destination mounts and fits desktop/mobile in both themes',async({page},info)=>{
 test.setTimeout(240000);
 mkdirSync(evidence,{recursive:true});
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.addInitScript(()=>localStorage.setItem('bizpilot-theme','dark'));
 const scans:{route:string;theme:string;violations:unknown[]}[]=[];
 for(const route of pages){
   await page.setViewportSize({width:1440,height:900});
   await page.goto('/workspace?view='+route);
   await expect(page.locator('.studio')).toBeVisible();
   // The active destination must be correctly recovered from its URL.
   await expect(page.locator('.sidenav button[aria-current="page"], .sidenav button.active').first()).toBeVisible();
   for(const theme of ['dark','light']){
     if(theme==='light')await page.getByRole('button',{name:'Toggle theme'}).click();
     await expect(page.locator('html')).toHaveAttribute('data-theme',theme);
     await page.setViewportSize({width:1440,height:900});
     await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBe(1440);
     if(['advisor','projects','finance','market','reports'].includes(route)){
       await page.screenshot({path:`${evidence}/${route}-${theme}-1440.png`});
       if(['advisor','projects','reports'].includes(route)){
         const result=await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
         scans.push({route,theme,violations:result.violations.map(v=>({id:v.id,nodes:v.nodes.map(n=>n.target)}))});
       }
     }
     await page.setViewportSize({width:390,height:844});
     await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth)).toBe(390);
     if(['advisor','projects','reports'].includes(route))await page.screenshot({path:`${evidence}/${route}-${theme}-390.png`});
   }
 }
 await info.attach('f10-axe',{body:JSON.stringify(scans,null,2),contentType:'application/json'});
 console.log('F10 workspace accessibility:',JSON.stringify(scans));
 expect(scans.flatMap(v=>v.violations)).toEqual([]);
});
