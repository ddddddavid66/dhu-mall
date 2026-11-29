const fs = require('node:fs/promises');
const path = require('node:path');
const {createRequire} = require('node:module');
const assert = require('node:assert/strict');
const bundle = process.env.COURSE_DOCUMENT_BUNDLE;
if (!bundle) throw new Error('Set COURSE_DOCUMENT_BUNDLE to the bundled Node runtime directory');
const {chromium} = createRequire(path.join(bundle,'entry.cjs'))('playwright');

async function main(){
  const credentials=JSON.parse(await fs.readFile('.runtime/credentials.json','utf8'));
  const simulated=JSON.parse(await fs.readFile('.runtime/batch/import.json','utf8'));
  const live=JSON.parse(await fs.readFile('.runtime/batch/live-import.json','utf8'));
  const browser=await chromium.launch({channel:'msedge'});
  try{
    const context=await browser.newContext({ignoreHTTPSErrors:true,viewport:{width:1440,height:1000}});
    const page=await context.newPage();
    await page.goto('https://localhost:18443');
    await page.getByRole('button',{name:'登录',exact:true}).click();
    await page.getByLabel('用户名',{exact:true}).fill('merchant_a');
    await page.getByLabel('密码',{exact:true}).fill(credentials.SELLER_PASSWORD);
    await page.locator('form').getByRole('button',{name:'登录',exact:true}).click();
    await page.getByRole('button',{name:'销量报表',exact:true}).click();
    const records=[];
    for(const [source,payload,file] of [['SIMULATED',simulated,'reports-simulated.png'],['LIVE_DEMO',live,'reports-live.png']]){
      const date=[...payload.dates].sort().at(-1);
      await page.getByLabel('统计日期',{exact:true}).fill(date);
      await page.getByLabel('数据来源').selectOption(source);
      const pending=page.waitForResponse(r=>r.url().includes('/seller/reports/daily?')&&r.url().includes('source='+source)&&r.url().includes('date='+date));
      await page.getByRole('button',{name:'查询报表',exact:true}).click();
      if((await pending).status()!==200)throw Error('Report query failed');
      const expected=payload.rows.filter(row=>row.date===date&&row.shopId==='shop1');
      if(!expected.length)throw Error('Missing real report fixture');
      await page.waitForFunction(count=>document.querySelectorAll('tbody tr').length===count,expected.length);
      for(const row of expected){
        const cells=page.locator('tbody tr').filter({has:page.locator('td:first-child',{hasText:new RegExp('^'+row.bookId+'$')})});
        assert.equal(await cells.count(),1);
        assert.equal((await cells.locator('td').nth(1).innerText()).trim(),String(row.quantity));
        assert.equal((await cells.locator('td').nth(2).innerText()).trim(),'¥'+(row.cents/100).toFixed(2));
        assert.equal((await cells.locator('td').nth(3).innerText()).trim(),payload.runId);
      }
      await page.screenshot({path:'.runtime/'+file,fullPage:false});
      records.push({source,date,shopId:'shop1',rows:expected.length,exactValues:true,runId:payload.runId});
    }
    const grafana=await browser.newContext({viewport:{width:1440,height:1100}});
    const auth='Basic '+Buffer.from('course:'+credentials.GRAFANA_PASSWORD).toString('base64');
    await grafana.route('http://localhost:13000/**',route=>route.continue({headers:{...route.request().headers(),Authorization:auth}}));
    const chart=await grafana.newPage();
    await chart.goto('http://localhost:13000/d/yueji-course/?orgId=1&from=now-30m&to=now&kiosk',{waitUntil:'networkidle'});
    await chart.getByText('HTTP请求速率',{exact:true}).first().waitFor({timeout:30000});
    await chart.waitForTimeout(3000);
    await chart.screenshot({path:'.runtime/monitoring-dashboard.png',fullPage:false});
    await fs.writeFile('.runtime/report-browser-result.json',JSON.stringify({status:'PASSED',reports:records,grafanaRendered:true},null,2));
    console.log('Both report sources exactly matched Hadoop import snapshots; Grafana rendered');
  }finally{await browser.close();}
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
