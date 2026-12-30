// Check the signed-in shell with an empty history and a read-only Mac Runner.
const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
const enter = require('./browser-input.cjs');

async function session(browser, width, height) {
  const page = await browser.newPage({viewport:{width,height}});
  const origin = 'http://127.0.0.1:8301';
  const submitted = [];
  const snaps = [];
  page.setDefaultTimeout(15000);
  await page.route('**/api/**', async route => {
    const req = route.request();
    const url = new URL(req.url());
    if (url.pathname === '/api/auth') return route.fulfill({json:{token:'fixture'}});
    if (url.pathname === '/api/v1/fleet') {
      snaps.push(url.searchParams.get('thread'));
      return route.fulfill({json:{owner:true, readScope:'owner', writesEnabled:false,
        sessions:[], messages:[], approvals:[], machines:[
          {name:'local', online:1, agents:['codex'],workspaces:['default'],writeIsolation:0},
        ]}});
    }
    if (url.pathname === '/api/v1/sessions' && req.method() === 'POST') {
      submitted.push(req.postDataJSON());
      return route.fulfill({json:{}});
    }
    return route.fulfill({status:404});
  });
  const button = name => page.getByRole('button',{name,exact:true});
  const shot = stage => page.screenshot({path:process.env.RUNNER_TEMP+'/console-'+width+'-'+stage+'.png'});
  try {
    await page.goto(origin+'/#'+new URLSearchParams({hub:origin,token:'fixture'}));
    await page.locator('flt-semantics-placeholder').evaluate(el => el.click());
    await button('连接 Hub').click();
    await page.getByText('新建会话',{exact:true}).first().waitFor();
    await page.waitForTimeout(900);
    await shot('start');
    await button('新会话').click();
    const prompt = page.getByRole('textbox',{disabled:false}).last();
    await enter(page,prompt,'概括项目结构');
    await button('发送').click();
    await page.waitForRequest(req=>new URL(req.url()).searchParams.has('thread'),{timeout:2000})
      .catch(()=>assert.ok(snaps.includes(submitted[0]?.id)));
    assert.equal(submitted.length,1);
    const body = submitted[0];
    assert.equal(body.prompt,'概括项目结构');
    assert.equal(body.machine,'local');
    assert.equal(body.agent,'codex');
    assert.equal(body.workspace,'default');
    assert.ok(!('thread' in body) && body.id);
    assert.ok(snaps.includes(body.id));
    await button('新会话').click();
    await page.getByText('新建会话',{exact:true}).first().waitFor();
    assert.equal(submitted.length,1);
    console.log(width,'created a new thread with a read-only runner');
  } catch (e) {
    await shot('failure');
    console.error(await page.locator('body').ariaSnapshot());
    throw e;
  } finally { await page.close(); }
}

(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_BIN});
  try {
    for (const [width,height] of [[1366,900],[390,844]]) await session(browser,width,height);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
