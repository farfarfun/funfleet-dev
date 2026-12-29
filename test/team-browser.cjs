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

async function reopen(page) {
  stage = 'recover cookie session';
  await page.reload();
  await semantics(page);
  await button(page, /^我的账号/).waitFor();
}

async function selectSkill(alice, bob) {
  stage = 'draft a team skill';
  const skill = await fixture(alice, '/skills', {
    name: 'Ocean review', category: 'Review', scope: 'space', content: '# Review exactly the requested scope',
  });
  assert.equal(skill.status, 'draft');
  assert.ok(!(await fixture(bob, '/skills')).skills.some(row => row.id === skill.id));
  await go(alice, 'AI 与技能');
  stage = 'review the exact skill revision';
  await alice.getByText('技能', {exact: true}).or(alice.locator('[aria-label="技能"]')).first().click();
  await label(alice, 'Ocean review').click();
  await label(alice, 'Review exactly the requested scope').waitFor();
  await button(alice, '审核并发布').click();
  const published = await action(alice, '审核并发布', '/skills/' + skill.id + '/action');
  assert.equal(published.published_version, skill.version);
  assert.ok((await fixture(bob, '/skills')).skills.some(row => row.id === skill.id));
  const agent = await fixture(alice, '/agents', {
    name: 'Reviewer', model: 'codex-test', scope: 'space',
    skills: [{id:skill.id, version:skill.version, policy:'always'}],
  });
  return agent.id;
}

async function verifyChat(alice, bob, room, agent) {
  const path = '/conversations/' + room.id;
  await reopen(alice);
  await go(bob, '消息');
  stage = 'open the same room in two browsers';
  for (const page of [alice, bob]) {
    await label(page, room.name).click();
    await button(page, /^会话设置/).waitFor();
  }
  stage = 'recover one missing acknowledgement';
  const url = origin + '/api/v2' + path + '/messages';
  const sent = [];
  await bob.route(url, async route => {
    if (route.request().method() !== 'POST') return route.continue();
    sent.push(route.request().postDataJSON());
    if (sent.length !== 1) return route.continue();
    // The Hub has committed the first request. Drop only its browser response.
    const reply = await route.fetch();
    if (!reply.ok()) return route.fulfill({response: reply});
    return route.abort('failed');
  });
  await field(bob, '发送消息', 'Please review the receipt flow');
  await button(bob, '发送').click();
  const source = await action(bob, '重试发送', path + '/messages');
  assert.equal(sent.length, 2);
  assert.deepEqual(sent[0], sent[1]);
  await bob.unroute(url);
  await label(alice, 'Please review the receipt flow').waitFor({timeout:30000});
  assert.equal((await fixture(alice, path + '/messages')).messages.length, 1);
  stage = 'mention a pinned role in the isolated model fixture';
  const preview = await fixture(alice, path + '/agents/' + agent + '/preview', {text:'Review', skills:[]});
  assert.equal(preview.skills[0].loaded, true);
  assert.equal(preview.skills[0].version, 1);
  await fixture(alice, path + '/messages', {
    text:'Review', mentions:[agent], client_msg_id:'browser-mention', generation:room.generation,
  });
  await label(bob, 'Reply once @codex').waitFor({timeout:30000});
  await label(alice, 'Reply once @codex').waitFor({timeout:30000});
  assert.equal((await fixture(alice, '/tasks')).tasks.length, 0);
  return source;
}

async function verifyTask(alice, bob, project, source, destination) {
  stage = 'register an isolated resource';
  const worker = {machine:'browser-fixture', root:'/srv/isolated'};
  const resource = await fixture(alice, '/projects/' + project.id + '/resources', {...worker, actions:['read']});
  stage = 'choose a message and prepare a task';
  await button(alice, new RegExp('^消息操作 ' + source.seq)).click();
  await label(alice, '生成任务建议').click();
  await field(alice, '仓库内相对路径', 'src/main.rs');
  await field(alice, '操作说明', 'Review only the receipt flow');
  const preview = await action(alice, '生成预览', '/proposals');
  assert.deepEqual(preview.sources.map(row => row.id), [source.id]);
  assert.equal((await fixture(alice, '/tasks')).tasks.length, 0);
  const confirmed = await action(alice, '确认创建任务', '/proposals/' + preview.id + '/confirm');
  const task = '/tasks/' + confirmed.task_id;
  await label(alice, '排队中').waitFor();
  stage = 'prepare a single fake model approval';
  async function runner(path, body) {
    const response = await fetch(origin + '/api/v2/runner/team/' + path, {
      method:'POST', redirect:'error', body:JSON.stringify(body),
      headers:{'Content-Type':'application/json', Authorization:'Bearer ' + resource.token},
    });
    assert.equal(response.status, 200);
    return response.json();
  }
  const claimed = await runner('claim', worker);
  assert.equal(claimed.id, confirmed.task_id);
  assert.equal(claimed.context, undefined);
  const report = (state, extra = {}) => runner(claimed.id + '/report', {
    generation:claimed.generation, lease:claimed.lease, state, ...extra,
  });
  const checksum = '2'.repeat(64);
  const {approval} = await report('prepare', {
    head:'1'.repeat(40), file_digest:checksum, dirty:false, provider:origin,
  });
  await label(alice, checksum).waitFor({timeout:25000});
  assert.equal((await fixture(bob, task)).approval, undefined);
  await button(alice, '核对并批准').click();
  await action(alice, '批准一次', task + '/approve');
  const admitted = await report('begin', {approval:approval.id, digest:approval.digest});
  assert.deepEqual(admitted.context.sources.map(row => row.id), [source.id]);
  await report('completed', {result:'Internal review result'});
  stage = 'inspect a live task card and publish only reviewed text';
  await label(alice, 'Internal review result').waitFor({timeout:30000});
  await button(bob, /任务 · 已完成/).waitFor({timeout:30000});
  await button(alice, '审阅并发布摘要').click();
  await label(alice, '接收群').click();
  await label(alice, destination.name).click();
  await field(alice, '审阅后的摘要', 'Reviewed receipt summary');
  const publication = await action(alice, '预览发布', task + '/preview');
  assert.equal(publication.room, destination.id);
  const summary = await action(alice, '确认发布', task + '/publish');
  assert.equal(summary.text, 'Reviewed receipt summary');
  assert.equal(summary.task_id, null);
  const delivered = await fixture(bob, '/conversations/' + destination.id + '/messages');
  assert.deepEqual(delivered.messages.map(m => m.text), [summary.text]);
  assert.ok(!JSON.stringify(delivered).includes('Internal review result'));
}

async function verifyPairing(alice) {
  await reopen(alice);
  await go(alice, '渠道');
  stage = 'verify a one-time local platform challenge';
  const ticket = await fixture(alice, '/channels/pair/start', {app:'wx', code:'web-local-pair'});
  await button(alice, '绑定渠道').click();
  await field(alice, '一次性配对码', ticket.code);
  const preview = await action(alice, '核对身份', '/channels/pair/preview');
  assert.equal(preview.account, ticket.account);
  await label(alice, ticket.account).waitFor();
  await action(alice, '批准配对', '/channels/pair/approve');
  const device = await fixture(alice, '/channels/pair/finish', {proof:ticket.proof, confirm:true});
  const links = (await fixture(alice, '/channels')).connections;
  assert.deepEqual(links.find(row => row.id === device.connection_id).subscriptions, []);
  await button(alice, /^刷新团队资料/).click();
  await button(alice, '解绑').click();
  await action(alice, '解除绑定', '/channels/unlink');
  assert.equal((await fixture(alice, '/channels')).connections.length, 0);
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

  await alice.setViewportSize({width:1320, height:1450});
  await fixture(alice, endpoint, {user:member.id, role:'developer'});
  const agent = await selectSkill(alice, bob);
  const human = {kind:'user', id:member.id};
  const room = await fixture(alice, '/conversations', {
    kind:'group', name:'Ocean engineering', project_id:project.id, allow_model:true,
    members:[human, {kind:'agent',id:agent}],
  });
  const destination = await fixture(alice, '/conversations', {
    kind:'group', name:'Ocean customer', members:[human],
  });
  const source = await verifyChat(alice, bob, room, agent);
  await verifyTask(alice, bob, project, source, destination);
  stage = 'drop access to open history and task cards on role downgrade';
  await fixture(alice, endpoint, {user:member.id, role:'viewer'});
  await label(bob, '搜索会话').waitFor({timeout:30000});
  assert.equal(await button(bob, /任务 · 已完成/).count(), 0);
  await verifyPairing(alice);
  console.log('Verified skill review, two-browser IM replay, fake model, task approval, reviewed delivery and channel pairing');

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
