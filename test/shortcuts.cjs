const assert = require('node:assert/strict');
const playwright = require('playwright-core');

async function check(name) {
  const browser = await playwright[name].launch();
  const page = await browser.newPage({viewport: {width: 1440, height: 960}});
  page.setDefaultTimeout(15000);
  const origin = 'http://127.0.0.1:8301';
  const session = {thread:'root', machine:'alpha', title:'Browser fixture', agent:'codex', workspace:'default', active:0, unread:1};
  let jumps=0;
  try {
    page.on('pageerror', error => console.error(name, error.message));
    await page.route('**/api/**', async route => {
      const url = new URL(route.request().url());
      if(url.pathname==='/api/auth') return route.fulfill({json:{token:'fixture'}});
      if(url.pathname==='/api/v1/fleet'){
        if(url.searchParams.has('next_after')) jumps++;
        return route.fulfill({json:{readScope:'browser',sessions:[session],messages:[],approvals:[],machines:[
          {name:'alpha',online:1,agents:['codex'],workspaces:['default'],codexModels:['gpt-5.4']}
        ]}});
      }
      return route.fulfill({status:404});
    });
    await page.goto(origin+'/?hub='+encodeURIComponent(origin)+'&token=fixture');
    await page.locator('flt-semantics-placeholder').evaluate(el => el.click());
    await page.getByRole('button',{name:'连接 Hub'}).click();
    await page.getByRole('button',{name:'新会话',exact:true}).first().waitFor();
    await page.keyboard.press('Control+k');
    await page.getByText('Browser fixture · alpha').first().waitFor();
    await page.keyboard.press('Escape');
    await page.getByText('Browser fixture · alpha').first().waitFor({state:'hidden'});
    await page.keyboard.press('Control+g');
    await page.waitForRequest(req => new URL(req.url()).searchParams.get('thread')==='root');
    assert.equal(jumps,1);
    await page.keyboard.press('Control+Shift+s');
    await page.getByText('草稿清单 · 0/200').first().waitFor();
    console.log(name,'search, unread and scratch shortcuts passed');
  } catch(error) {
    console.error(await page.locator('body').ariaSnapshot());
    throw error;
  } finally {
    await browser.close();
  }
}
check(process.argv[2]).catch(error=>{console.error(error);process.exitCode=1;});
