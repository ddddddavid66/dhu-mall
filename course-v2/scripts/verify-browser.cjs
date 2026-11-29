const fs = require('node:fs/promises');
const path = require('node:path');
const { createRequire } = require('node:module');
const { chromium, expect } = createRequire(path.resolve('frontend/package.json'))('@playwright/test');
async function main() {
  // 只重试只读就绪检查；不自动重放下单或付款。
  for(let i=0;i<60;i++){
    try{const response=await fetch('http://127.0.0.1:18080/api/v1/books');if(response.ok)break;}catch{}
    if(i===59)throw new Error('Gateway discovery did not become ready');
    await new Promise(resolve=>setTimeout(resolve,1000));
  }
  const credentials = JSON.parse(await fs.readFile('.runtime/credentials.json','utf8'));
  const browser = await chromium.launch();
  const contexts=[];
  async function actor(username,password) {
    const context=await browser.newContext({baseURL:'https://localhost:18443',ignoreHTTPSErrors:true,viewport:{width:1440,height:1000}});
    contexts.push(context);const page=await context.newPage();
    await page.goto('/');await page.getByRole('button',{name:'登录',exact:true}).click();
    await page.getByLabel('用户名',{exact:true}).fill(username);await page.getByLabel('密码',{exact:true}).fill(password);
    const pending=page.waitForResponse(r=>r.url().endsWith('/auth/login')&&r.request().method()==='POST');
    const [response]=await Promise.all([pending,page.locator('form').getByRole('button',{name:'登录',exact:true}).click()]);expect(response.status()).toBe(200);
    return page;
  }
  try {
    const buyer=await actor('reader_a',credentials.BUYER_PASSWORD);
    await buyer.getByRole('button',{name:'购买',exact:true,disabled:false}).first().click();
    const creating=buyer.waitForResponse(r=>r.url().endsWith('/api/v1/orders')&&r.request().method()==='POST');
    await buyer.getByRole('button',{name:'确认下单',exact:true}).click();
    const created=await creating;expect(created.status()).toBe(201);const order=await created.json();
    const row=buyer.locator('article.order').filter({hasText:order.id});
    const payment=buyer.waitForResponse(r=>r.url().endsWith(`/orders/${order.id}/mock-payment`));
    await row.getByRole('button',{name:'模拟付款',exact:true}).click();expect((await payment).status()).toBe(200);
    const index=Number(order.shopId.replace('shop',''));
    const seller=await actor('merchant_'+String.fromCharCode(96+index),credentials.SELLER_PASSWORD);
    await seller.getByRole('button',{name:'订单发货',exact:true}).click();
    const shipping=seller.locator('article.order').filter({hasText:order.id});
    await shipping.getByLabel('承运方',{exact:true}).fill('课程模拟承运商');await shipping.getByLabel('物流单号',{exact:true}).fill('BROWSER-'+order.id);
    const shipped=seller.waitForResponse(r=>r.url().endsWith(`/orders/${order.id}/shipment`));
    await shipping.getByRole('button',{name:'发货',exact:true}).click();expect((await shipped).status()).toBe(200);
    await buyer.getByRole('button',{name:'刷新订单',exact:true}).click();
    const receipt=buyer.waitForResponse(r=>r.url().endsWith(`/orders/${order.id}/receipt`));
    await row.getByRole('button',{name:'确认收货',exact:true}).click();expect((await receipt).status()).toBe(200);
    await expect(row).toContainText('已完成');await expect(row).not.toContainText('待发货');
    await buyer.screenshot({path:'.runtime/browser-completed.png',fullPage:false});
    await buyer.reload();await buyer.getByRole('button',{name:'我的订单',exact:true}).waitFor();
    await buyer.setViewportSize({width:390,height:844});await buyer.getByRole('button',{name:'找书',exact:true}).click();
    expect(await buyer.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    await buyer.screenshot({path:'.runtime/browser-mobile.png',fullPage:false});
    await fs.writeFile('.runtime/browser-result.json',JSON.stringify({status:'PASSED',orderId:order.id,login:true,checkout:true,payment:true,shipment:true,receipt:true,refresh:true,mobileOverflow:false},null,2));
    console.log('Browser buyer/seller lifecycle and mobile layout passed');
  } finally {for(const context of contexts)await context.close();await browser.close();}
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
