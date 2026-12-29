// Run in the isolated Actions job with the local OIDC fixture only.
const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');
const enterField = require('./browser-input.cjs');
const origin = new URL(process.env.TEAM_URL).origin;
const bootstrap = process.env.TEAM_BOOTSTRAP;
assert.equal(new URL(origin).hostname, '127.0.0.1');
assert.ok(bootstrap);

let stage = 'start';
const button = (page, name) => page.getByRole('button', {name, exact: typeof name === 'string', disabled: false}).first();
const label = (page, text) => page.getByText(text).or(page.locator('[aria-label*="' + text + '"]')).first();
const field = (page, name, value) => enterField(page, page.getByLabel(name, {exact: true}).last(), value);
const semantics = page => page.locator('flt-semantics-placeholder').evaluate(el => el.click());

async function action(page, name, route, method = 'POST') {
  stage = name;
  const [response] = await Promise.all([
    page.waitForResponse(res => new URL(res.url()).pathname === '/api/v2' + route && res.request().method() === method),
    button(page, name).click(),
  ]);
  assert.ok(response.ok(), method + ' ' + route + ' returned ' + response.status());
  return response.status() === 204 ? {} : response.json();
}

async function login(browser, sub, secret) {
  stage = 'sign in ' + sub;
  const page = await browser.newPage({
    viewport: {width: sub === 'alice' ? 1320 : 375, height: 840},
    serviceWorkers: 'block',
  });
  page.setDefaultTimeout(20000);
  await page.route(url => url.protocol.startsWith('http') && !['localhost','127.0.0.1'].includes(url.hostname),
    route => route.abort());
  await page.goto(origin);
  await semantics(page);
  if (sub === 'alice') await button(page, '首次部署，认领管理员').click();
  await field(page, sub === 'alice' ? '管理员认领码' : '邀请码', secret);
  await button(page, '使用 Casdoor 登录').click();
  await page.locator('input[name="sub"]').fill(sub);
  await Promise.all([
    page.waitForURL(url => url.origin === origin && url.searchParams.get('team') === '1'),
    page.locator('button[type="submit"]').click(),
  ]);
  await semantics(page);
  await button(page, /^我的账号/).waitFor();
  const stored = await page.evaluate(() => JSON.stringify([localStorage, sessionStorage]));
  assert.ok(!stored.includes(secret));
  return page;
}

async function fixture(page, path, body) {
  return page.evaluate(async ({path, body}) => {
    const response = await fetch('/api/v2' + path, {
      method: body ? 'POST' : 'GET',
      headers: {'Content-Type':'application/json'},
      body: body && JSON.stringify(body),
    });
    if (!response.ok) throw new Error(path + ' returned ' + response.status);
    return response.json();
  }, {path, body});
}

async function go(page, section) {
  stage = 'navigate ' + section;
  if (page.viewportSize().width < 840) await button(page, /Open navigation menu/).click();
  await button(page, section).click();
}

async function verify(browser) {
  const alice = await login(browser, 'alice', bootstrap);
  await go(alice, '项目');
  await button(alice, '新建项目').click();
  await field(alice, '项目名称', 'Ocean Lab');
  const project = await action(alice, '创建', '/projects');
  await label(alice, 'Ocean Lab').waitFor();
  await button(alice, /^我的账号/).click();
  await button(alice, '邀请成员').click();
  const invitation = await action(alice, '生成邀请', '/invitations');
  await button(alice, '完成').click();
  const bob = await login(browser, 'bob', invitation.invite);
  const member = await fixture(bob, '/me');
  await go(bob, '项目');
  await label(bob, '暂无可见项目').waitFor();
  assert.equal(await label(bob, 'Ocean Lab').count(), 0);
  stage = 'grant project membership';
  const endpoint = '/projects/' + project.id + '/members';
  await fixture(alice, endpoint, {user:member.id, role:'developer'});
  await button(bob, /^刷新团队资料/).click();
  await label(bob, 'Ocean Lab').click();
  await label(bob, '执行资源').waitFor();
  stage = 'remove while project is open';
  await fixture(alice, endpoint, {user:member.id, role:'remove'});
  await label(bob, '暂无可见项目').waitFor({timeout:30000});
  assert.equal(await label(bob, 'Ocean Lab').count(), 0);
  assert.equal(await label(bob, '执行资源').count(), 0);

  await button(bob, /^我的账号/).click();
  await button(bob, '退出登录').click();
  await action(bob, '确认退出', '/auth/logout');
  await label(bob, '登录团队空间').waitFor();
  assert.equal(await bob.evaluate(async () => (await fetch('/api/v2/me')).status), 401);
  assert.equal((await fixture(alice,'/me')).name, 'alice');
  console.log('Verified invited sign-in, project isolation, live removal and independent sign-out');
}

(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN});
  try { await verify(browser); }
  finally { await browser.close(); }
})().catch(error => {
  // Navigation errors may contain authorization URLs. Never log them.
  console.error('Team browser failed at', stage, error.name);
  process.exitCode = 1;
});
