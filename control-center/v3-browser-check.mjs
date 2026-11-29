/** Live, read-only V3 acceptance. The owner password is used locally and never emitted. */
import {chromium} from '@playwright/test';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';

const root=process.cwd(),shots=join(root,'docs/automation/screenshots/v3');mkdirSync(shots,{recursive:true});
const browser=await chromium.launch({headless:true}),context=await browser.newContext({viewport:{width:1440,height:900},timezoneId:'America/Los_Angeles',reducedMotion:'reduce'}),page=await context.newPage();
const sections=['Overview','Projects','Agents','Inbox','Activity','Settings'];let stage='login';const errors=[],viewports=[];
page.on('pageerror',error=>errors.push(error.name));
const navButton=name=>page.getByRole('navigation').getByRole('button',{name:name==='Inbox'?/^Inbox\s*\d*$/:name,exact:name!=='Inbox'});
async function open(name){stage=name;const menu=page.getByLabel('Open navigation',{exact:true});if(await menu.isVisible())await menu.click();await navButton(name).click();await page.getByRole('heading',{name,exact:true}).first().waitFor();}
async function noOverflow(label){const result=await page.evaluate(()=>({content:document.documentElement.scrollWidth,viewport:innerWidth}));if(result.content>result.viewport+2)throw Error(`Horizontal overflow: ${label}: ${result.content}/${result.viewport}`);}
try{
 await page.goto('http://127.0.0.1:3100');
 await page.getByLabel('Local password',{exact:true}).fill(readFileSync(join(root,'.automation/control-center/owner-password.txt'),'utf8').trim());
 await page.locator('form.login-card button').click();await page.getByRole('heading',{name:'Overview',exact:true}).waitFor();
 const nav=page.getByRole('navigation');for(const name of sections)if(await navButton(name).count()!==1)throw Error(`Navigation missing ${name}`);
 if(await nav.getByRole('button').count()!==6)throw Error('Primary navigation is not six destinations.');
 await page.getByRole('heading',{name:'Codex provider usage',exact:true}).waitFor();
 const state=await page.evaluate(async()=>{const response=await fetch('/api/state');if(!response.ok)throw Error('Authenticated state unavailable');const value=await response.json();return {provider:value.providerUsage,standing:value.standingAuthorization,local:value.localBudget,mode:value.automation?.mode};});
 if(state.provider?.retrievalStatus!=='fresh'||typeof state.provider.primary?.usedPercent!=='number')throw Error('Live provider observation unavailable.');
 const providerText=await page.getByRole('heading',{name:'Codex provider usage',exact:true}).locator('..').locator('..').innerText();
 if(!providerText.includes(`${state.provider.primary.remainingPercent}%`)||!providerText.includes(`${state.provider.primary.usedPercent}%`))throw Error('Overview provider values differ from authenticated API.');
 await page.screenshot({path:join(shots,'overview-dark.png'),animations:'disabled',fullPage:true});
 await open('Projects');await page.getByRole('heading',{name:'Fantasy Evolution',exact:true}).first().waitFor();await page.screenshot({path:join(shots,'projects.png'),animations:'disabled',fullPage:true});
 await page.getByRole('tab',{name:'Work'}).click();await page.getByRole('heading',{name:'Development tasks',exact:true}).waitFor();
 await page.getByRole('tab',{name:'Product'}).click();await page.getByText('Product Management',{exact:false}).first().waitFor();
 await open('Agents');await page.getByText('No agent is currently verified as working.').waitFor();await page.screenshot({path:join(shots,'agents.png'),animations:'disabled',fullPage:true});
 await open('Inbox');await page.getByRole('heading',{name:'Approvals required',exact:true}).waitFor();await page.screenshot({path:join(shots,'inbox.png'),animations:'disabled',fullPage:true});
 await open('Activity');await page.getByRole('heading',{name:'What changed',exact:true}).waitFor();
 await open('Settings');await page.getByRole('tab',{name:'Project'}).click();await page.getByText(/standing authorization/i).first().waitFor();await page.screenshot({path:join(shots,'settings-project.png'),animations:'disabled',fullPage:true});
 await page.getByRole('tab',{name:'Advanced'}).click();await page.getByText('Local execution capacity',{exact:false}).first().waitFor();
 await page.getByRole('tab',{name:'Global'}).click();await page.getByLabel('Theme',{exact:true}).selectOption('light');await open('Overview');await page.screenshot({path:join(shots,'overview-light.png'),animations:'disabled',fullPage:true});
 await open('Settings');await page.getByLabel('Theme',{exact:true}).selectOption('dark');
 for(const size of [{width:768,height:1024},{width:390,height:844}]){await page.setViewportSize(size);for(const name of sections){await open(name);await noOverflow(`${size.width}/${name}`);}viewports.push(size);await open('Overview');if(size.width===390)await page.screenshot({path:join(shots,'overview-mobile.png'),animations:'disabled',fullPage:true});}
 if(errors.length)throw Error('Browser runtime error.');
 const report={version:'control-center-v3-browser-1',actualLocalDashboard:true,sections,viewports,provider:{usedPercent:state.provider.primary.usedPercent,remainingPercent:state.provider.primary.remainingPercent,observedAt:state.provider.observedAt},ownerControlsExecuted:0,modelCalls:0,screenshotsDirectory:'docs/automation/screenshots/v3',beforeScreenshot:'docs/automation/screenshots/v2/overview.png',browserErrors:errors.length};
 writeFileSync(join(root,'reports/control-center-v3-browser.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify({sections:sections.length,viewports:viewports.length,providerUsed:report.provider.usedPercent,providerRemaining:report.provider.remainingPercent,ownerControlsExecuted:0,browserErrors:0}));
}catch(error){console.error('V3 browser acceptance failed:',JSON.stringify({stage,error:error instanceof Error?error.message:'Unknown error'}));process.exitCode=1;}finally{await context.close();await browser.close();}
