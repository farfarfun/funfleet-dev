const assert = require('node:assert/strict');
const enterField = require('./browser-input.cjs');
const {chromium} = require('playwright-core');

const origin = process.env.FUNFLEET_URL || 'http://127.0.0.1:7310';
const token = process.env.FUNFLEET_TOKEN;
const thread = process.env.FUNFLEET_WRITE_THREAD;
const writes = origin + '/api/v2/writes';
const list = writes + '?thread=' + thread;
let stage = 'start Chromium';

async function verify(browser, width) {
  const height = width === 360 ? 740 : 960;
  const page = await browser.newPage({viewport: {width, height}, serviceWorkers: 'block'});
  page.setDefaultTimeout(20000);
  await page.route(url => url.protocol.startsWith('http') && url.origin !== origin, route => route.abort());
  const posts = [];
  page.on('request', req => {
    if (req.method() === 'POST' && req.url().startsWith(writes)) posts.push(req.url());
  });

  const button = name => page.getByRole('button', {name, exact: typeof name === 'string', disabled: false});
  // Flutter merges some child text into the enclosing accessibility label.
  const label = text => page.getByText(text).or(page.locator('[aria-label*="' + text + '"]')).first().waitFor();
  const response = (url, method) => page.waitForResponse(
    res => res.url() === url && res.request().method() === method);
  async function click(name, url, method = 'POST') {
    const [res] = await Promise.all([response(url, method), button(name).click()]);
    assert.equal(res.status(), 200, name + ' HTTP ' + res.status());
    return {body: method === 'POST' ? res.request().postDataJSON() : null, result: await res.json()};
  }

  async function enter() {
    stage = width + ' sign in and select the waiting Codex session';
    const fragment = '#' + new URLSearchParams({hub: origin, token});
    if (page.url() === 'about:blank') {
      await page.goto(origin + '/' + fragment);
    } else {
      await page.evaluate(hash => history.replaceState(null, '', hash), fragment);
      await page.reload();
    }
    await page.locator('flt-semantics-placeholder').evaluate(el => el.click());
    await button('连接 Hub').click();
    await page.getByRole('button',{name:'新会话',exact:true}).first().waitFor();
    assert.equal(page.url(), origin + '/');
    if (width === 360) await button(/Open navigation menu/).click();
    await button(/alpha · codex · 等待中/).click();
    await label('普通消息只读');
    stage = width + ' load write history';
    const {result} = await click('单次写入', list, 'GET');
    await button(/^刷新写入状态/).waitFor();
    return result.tasks;
  }

  async function propose(action) {
    const prompt = 'browser ' + width + ' ' + action;
    stage = prompt + ' enter scope';
    for (const [name, value] of [['已跟踪文件的相对路径', 'test.py'], ['模型 ID', 'gpt-5.4'], ['本次修改指令', prompt]]) {
      // Flutter adds an editing textbox when a field receives focus.
      stage = prompt + ' enter ' + name;
      const field = page.getByRole('textbox', {name, exact: true, disabled: false}).last();
      await enterField(page, field, value);
    }
    stage = prompt + ' prepare and request without execution';
    await button('核对授权范围').waitFor();
    const [prepared, created] = await Promise.all([
      response(writes + '/prepare', 'POST'),
      click('核对授权范围', writes),
    ]);
    assert.equal(prepared.status(), 200);
    assert.deepEqual(prepared.request().postDataJSON(), {thread, path: 'test.py', model: 'gpt-5.4', prompt});
    const {scope, dirty} = await prepared.json();
    assert.equal(dirty, true);
    assert.equal(scope.machine, 'alpha');
    assert.equal(scope.workspace, 'default');
    assert.equal(created.result.state, 'requested');
    assert.deepEqual(created.body, {id: created.result.id, scope});
    assert.deepEqual(created.result.scope, scope);
    await label('基线包含未提交修改');
    return created.result;
  }

  async function review(task) {
    stage = width + ' review ' + task.id;
    const {result} = await click('查看差异', writes + '/' + task.id + '/diff', 'GET');
    assert.equal(result.copyId, task.id);
    assert.equal(result.path, 'test.py');
    assert.equal(result.drift, false);
    assert.match(result.diff, /-answer = 41/);
    assert.match(result.diff, /\+answer = 42/);
    await button(/^刷新写入状态/).waitFor();
    if (task.state !== 'kept') {
      // Flutter scrolls the rendered canvas itself, including at 360px.
      await page.mouse.move(width / 2, height / 2);
      await page.mouse.wheel(0, height);
      await button('保留副本').waitFor();
    }
  }

  try {
    const initial = await enter();
    const cancelled = await propose('cancel');
    const stop = await click('撤销申请', writes + '/' + cancelled.id + '/stop');
    assert.deepEqual(stop.body, {generation: cancelled.generation});
    assert.equal(stop.result.state, 'cancelled');
    await label('已撤销，未执行');
    await button(/^返回写入记录/).click();

    const completed = [];
    for (const action of ['discard', 'keep']) {
      const task = await propose(action);
      const url = writes + '/' + task.id;
      stage = width + ' approve ' + action;
      const approved = await click('仅批准这一次', url + '/approve');
      assert.deepEqual(approved.body, {generation: task.generation, scope: task.scope});
      assert.equal(approved.result.state, 'approved');
      await button('查看差异').waitFor({timeout: 80000});

      // A fresh page must recover this exact generation without another approval.
      const rows = await enter();
      assert.equal(rows[0].id, task.id);
      assert.equal(rows[0].state, 'review');
      assert.equal(rows[0].generation, task.generation);
      await button(new RegExp(task.scope.prompt)).click();
      await review(task);
      stage = width + ' ' + action + ' reviewed copy';
      if (action === 'discard') await button('丢弃副本').click();
      const resolved = await click(action === 'discard' ? '确认丢弃' : '保留副本', url + '/resolve');
      assert.deepEqual(resolved.body, {generation: task.generation, action});
      assert.equal(resolved.result.state, action === 'discard' ? 'discarded' : 'kept');
      await label(action === 'discard' ? '已丢弃副本' : '已保留副本');
      completed.unshift(resolved.result);
      await button(/^返回写入记录/).click();
    }
    const rows = await enter();
    assert.equal(rows.length, initial.length + 3);
    assert.deepEqual(rows.slice(0, 3), [...completed, stop.result]);
    assert.equal(posts.filter(url => url === writes).length, 3);
    assert.equal(posts.filter(url => url.endsWith('/approve')).length, 2);
    assert.equal(posts.filter(url => url.endsWith('/resolve')).length, 2);
    await button(new RegExp(completed[0].scope.prompt)).click();
    await review(completed[0]);
    assert.equal(await page.getByRole('button', {name: /丢弃副本|保留副本/}).count(), 0);
    console.log('Chromium', width, 'cancelled', cancelled.id, 'discarded', completed[1].id, 'kept', completed[0].id);
  } catch (error) {
    const snapshot = await page.locator('body').ariaSnapshot().catch(() => '');
    console.error(snapshot.replaceAll(token, '[redacted]').slice(0, 2400));
    throw error;
  } finally {
    await page.close();
  }
}

async function check() {
  assert.ok(thread && token);
  const args = ['--no-proxy-server'];
  if (process.env.FUNFLEET_SPKI) {
    assert.equal(origin, 'https://funfleet.test:8443');
    args.push('--ignore-certificate-errors-spki-list=' + process.env.FUNFLEET_SPKI);
  } else {
    assert.equal(origin, 'http://127.0.0.1:7310');
  }
  const browser = await chromium.launch({executablePath: process.env.CHROME_BIN, args});
  try {
    for (const width of [1440, 360]) await verify(browser, width);
  } finally {
    await browser.close();
  }
}
check().catch(error => {
  console.error('Failed at', stage, String(error).replaceAll(token, '[redacted]'));
  process.exitCode = 1;
});
