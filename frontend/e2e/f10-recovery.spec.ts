import { test, expect } from '@playwright/test';

test('same-tab recovery consumes the latest link and removes credentials from history', async ({page}) => {
  await page.setViewportSize({width:360,height:760});
  await page.emulateMedia({reducedMotion:'reduce'});
  const posts: {name:string,token:string}[]=[];
  await page.route('**/api/v1/auth/**', async route=>{
    const request=route.request();
    const name=request.url().split('/').pop()!;
    if(request.method()==='POST') posts.push({name,token:request.postDataJSON().token});
    const json=name==='mode'?{required:true}:name==='capabilities'?
      {email:true,google:false,apple:false}:{message:'Processed'};
    await route.fulfill({json});
  });
  const verification='a'.repeat(43), reset='b'.repeat(43);
  await page.goto('/workspace#verify='+verification);
  await page.getByRole('button',{name:'Verify email',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Sign in',exact:true})).toBeVisible();
  await expect(page).toHaveURL(/\/workspace$/);
  await page.evaluate(token=>{location.hash='reset='+token},reset);
  const save=page.getByRole('button',{name:'Save new password'});
  await expect(save).toBeVisible();
  await expect(page).toHaveURL(/\/workspace$/);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(360);
  for(const matches of [false,true]){
    await page.getByLabel('Password',{exact:true}).fill('Local-example-1234');
    await page.getByLabel('Confirm new password').fill(matches?'Local-example-1234':'Mismatch-example-1234');
    await save.click();
    if(!matches){
      await expect(page.getByRole('alert')).toContainText('Passwords do not match');
      expect(posts).toHaveLength(1);
    }
  }
  await expect(page.getByRole('heading',{name:'Sign in',exact:true})).toBeVisible();
  expect(posts).toEqual([{name:'verify-email',token:verification},{name:'reset-password',token:reset}]);
});
