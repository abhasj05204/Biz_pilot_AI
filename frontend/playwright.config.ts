import { defineConfig } from '@playwright/test';
export default defineConfig({
 testDir:'./e2e',outputDir:process.env.BIZPILOT_BROWSER_AUTH==='1'?'test-results-auth':'test-results',workers:1,timeout:90000,
 testMatch:process.env.BIZPILOT_BROWSER_AUTH==='1'?'f08-auth.spec.ts':/.*\.spec\.ts/,
 use:{launchOptions:{executablePath:process.env.CHROMIUM_PATH,args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']},baseURL:'http://127.0.0.1:5173',browserName:'chromium',trace:'retain-on-failure'},
 webServer:{command:'npm run dev -- --port 5173 --strictPort',url:'http://127.0.0.1:5173',reuseExistingServer:false}
});
