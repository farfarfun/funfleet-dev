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
  // Screenshots must also be readable without external font services.
  await page.route(url => url.origin !== origin, route => route.abort());
  const localFont = page.waitForResponse(res =>
    res.url().endsWith('/FleetSC.ttf') && res.ok());
  await page.route('**/api/**', async route => {
    const req = route.request();
    const url = new URL(req.url());
    if (url.pathname === '/api/auth') return route.fulfill({json:{token:'fixture'}});
    if (url.pathname === '/api/v1/fleet') {
      snaps.push(url.searchParams.get('thread'));
      const first=submitted[0];
      const sessions=first ? [
        {thread:first.id,title:'概括项目结构',machine:'local',workspace:'default',agent:'codex',state:'done',resumable:1},
        {thread:'earlier',title:'检查移动端的长标题与工具栏布局',machine:'local',workspace:'default',agent:'claude',state:'done',unread:1},
      ] : [];
      const messages=first && url.searchParams.get('thread')===first.id ? [{
        id:first.id,prompt:first.prompt,state:'done',output:'项目分为三个部分。\n\n- **客户端** 使用 Flutter 构建桌面与手机界面。\n- **Hub** 处理身份和权限。\n- **Runner** 在指定目录中执行任务。',
      }] : [];
      return route.fulfill({json:{owner:true, readScope:'owner', writesEnabled:false,
        sessions, messages, approvals:[], machines:[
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
    await localFont;
    await shot('start');
    await button('新会话').click();
    const prompt = page.getByRole('textbox',{disabled:false}).last();
    await enter(page,prompt,'概括项目结构');
    await Promise.all([
      page.waitForResponse(res=>new URL(res.url()).searchParams.has('thread') && res.ok()),
      button('发送').click(),
    ]);
    assert.equal(submitted.length,1);
    const body = submitted[0];
    assert.equal(body.prompt,'概括项目结构');
    assert.equal(body.machine,'local');
    assert.equal(body.agent,'codex');
    assert.equal(body.workspace,'default');
    assert.ok(!('thread' in body) && body.id);
    assert.ok(snaps.includes(body.id));
    await button('草稿清单').or(button('更多操作')).first().waitFor();
    await page.getByRole('heading',{name:body.prompt}).waitFor();
    await page.getByText('已完成',{exact:true}).waitFor();
    await page.mouse.move(1,1);
    await page.waitForTimeout(500);
    await shot('chat');
    if (width < 760) await button('Open navigation menu').click();
    const group=button('local / default 2');
    const previous=page.getByRole('button',{name:/检查移动端的长标题/});
    await previous.waitFor();
    await group.click();
    await previous.waitFor({state:'hidden'});
    await group.click();
    await previous.waitFor();
    await page.mouse.move(1,1);
    await page.waitForTimeout(500);
    await shot('list');
    if (width < 760) {
      await page.keyboard.press('Escape');
      await group.waitFor({state:'hidden'});
    }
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
