// Run in the isolated Actions job with the local OIDC fixture only.
const assert = require('node:assert/strict');
const {readFile} = require('node:fs/promises');
const {chromium} = require('playwright-core');
const enterField = require('./browser-input.cjs');
const origin = new URL(process.env.TEAM_URL).origin;
const bootstrap = process.env.TEAM_BOOTSTRAP;
assert.equal(new URL(origin).hostname, '127.0.0.1');
assert.ok(bootstrap);

let stage = 'start';
const button = (page, name) => page.getByRole('button', {name, exact: typeof name === 'string', disabled: false}).first();
const label = (page, text) => page.getByText(text).or(page.locator('[aria-label*="' + text + '"]')).first();
const field = async (page, name, value) => {
  stage = 'enter ' + name;
  await enterField(page, page.getByLabel(name).last(), value);
};
const semantics = page => page.locator('flt-semantics-placeholder').evaluate(el => el.click());

// SelectableText can be a read-only field, where Chromium stores the rendered
// string in the value property instead of a DOM text node.
async function displayed(page, text, step) {
  stage = step;
  // Playwright locators pierce open Flutter shadow roots. A query on
  // document alone cannot see the descendants of the semantics host.
  const elements = page.locator('flt-semantics, input, textarea, [aria-label], [aria-valuetext]');
  const until = Date.now() + 25000;
  do {
    if (await elements.evaluateAll((items, expected) => items.some(item => {
      if (!item.getClientRects().length || item.getAttribute('aria-hidden') === 'true') return false;
      const values = [item.textContent, item.getAttribute('aria-label'), item.getAttribute('aria-valuetext'), item.value];
      return values.some(value => value && value.includes(expected));
    }), text)) return;
    await page.waitForTimeout(120);
  } while (Date.now() < until);
  throw new Error('Expected content unavailable in the accessibility tree');
}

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

async function fixture(page, path, body, method = body ? 'POST' : 'GET') {
  return page.evaluate(async ({path, body, method}) => {
    const response = await fetch('/api/v2' + path, {
      method,
      headers: {'Content-Type':'application/json'},
      body: body && JSON.stringify(body),
    });
    if (!response.ok) throw new Error(path + ' returned ' + response.status);
    return response.json();
  }, {path, body, method});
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

async function verifyChatRole(alice, project) {
  const name = 'Chat facilitator';
  const guestPersona = 'Summarize the public agenda for guests.';
  stage = 'create a discussion-only role using the enabled gateway';
  assert.ok((await fixture(alice, '/capabilities')).engines.includes('chat'));
  await go(alice, 'AI 与技能');
  await button(alice, '新建AI 角色').click();
  await field(alice, /^名称/, name);
  // The review note also mentions the field label. Open the dropdown by
  // its current value so the note cannot swallow the click.
  stage = 'open the role scope dropdown';
  await label(alice, '个人').click();
  stage = 'choose the whole space for the role';
  await label(alice, '整个空间').click();
  stage = 'open the engine dropdown';
  await label(alice, 'Codex').click();
  stage = 'choose Chat Completions for the role';
  await label(alice, 'Chat Completions · 仅讨论').click();
  await field(alice, /^访客说明/, guestPersona);
  stage = 'approve the separate guest-facing description';
  await label(alice, '确认此说明可以用于含访客的群聊').click();
  const agent = await action(alice, '保存', '/agents');
  assert.equal(agent.name, name);
  assert.equal(agent.engine, 'chat');
  assert.equal(agent.scope, 'space');
  assert.equal(agent.guest_persona, guestPersona);
  await button(alice, '导出文件').waitFor();
  await displayed(alice, 'Chat Completions · 仅讨论', 'verify the role engine in the catalog');
  await displayed(alice, guestPersona, 'verify the approved guest description in role details');
  console.log('Verified explicit guest persona consent and the saved role description');
  await reopen(alice);
  await go(alice, '项目');
  await label(alice, 'Ocean Lab').click();
  await button(alice, '项目 AI 权限').click();
  await displayed(alice, name, 'find the newly created role in project permissions');
  const path = '/projects/' + project.id + '/agents';
  const {agents} = await fixture(alice, path);
  const index = agents.findIndex(row => row.agent_id === agent.id);
  assert.ok(index >= 0);
  assert.deepEqual(agents[index].actions, ['mention', 'host', 'active']);
  const roleAction = text => alice.getByRole('button', {name:text, exact:true}).nth(index);
  stage = 'remove proactive speaking without granting execution';
  await roleAction('配置权限').click();
  await displayed(alice, '设置「' + name + '」的项目权限', 'confirm the role being edited');
  await label(alice, '主动参与').click();
  const configured = await action(alice, '保存项目权限', path);
  assert.equal(configured.agent_id, agent.id);
  assert.deepEqual(configured.actions, ['mention', 'host']);
  await displayed(alice, '配置 v1', 'wait for the updated assignment before revoking it');
  await roleAction('在此项目停用').click();
  await displayed(alice, '停用「' + name + '」', 'confirm the same project role is being revoked');
  const revoked = await action(alice, '确认停用', path);
  assert.equal(revoked.agent_id, agent.id);
  assert.equal(revoked.version, configured.version + 1);
  assert.deepEqual(revoked.actions, []);
  await displayed(alice, '本项目已停用', 'verify the same user revoked the project assignment');
  assert.equal((await fixture(alice, '/agents/' + agent.id)).enabled, true);
  console.log('Verified Chat Completions role creation, restricted permissions and project-only revocation');
  await reopen(alice);
}

async function selectSkill(alice, bob) {
  stage = 'draft a team skill';
  const skill = await fixture(alice, '/skills', {
    name: 'Ocean review', category: 'Review', scope: 'space', content: '# Review exactly the requested scope',
  });
  assert.equal(skill.status, 'draft');
  assert.ok(!(await fixture(bob, '/skills')).skills.some(row => row.id === skill.id));
  await go(alice, 'AI 与技能');
  stage = 'switch to skill list';
  await alice.getByText('技能', {exact: true}).or(alice.locator('[aria-label^="技能"]')).first().click();
  stage = 'open the draft skill';
  await label(alice, 'Ocean review').click();
  stage = 'find the skill preview';
  await label(alice, 'SKILL.md 预览').waitFor();
  await displayed(alice, 'Review exactly the requested scope', 'read the displayed skill text');
  stage = 'start the publication review';
  await button(alice, '审核并发布').click();
  const published = await action(alice, '审核并发布', '/skills/' + skill.id + '/action');
  assert.equal(published.published_version, skill.version);
  assert.ok((await fixture(bob, '/skills')).skills.some(row => row.id === skill.id));
  stage = 'export the published text as a standalone skill document';
  await button(alice, '导出文件').click();
  const [download, exported] = await Promise.all([
    alice.waitForEvent('download'),
    action(alice, '确认下载', '/skills/' + skill.id + '/export'),
  ]);
  try {
    assert.equal(exported.id, skill.id);
    assert.equal(exported.version, skill.version);
    assert.equal(download.suggestedFilename(), 'SKILL.md');
    assert.ok(await readFile(await download.path(), 'utf8') === '# Review exactly the requested scope');
  } finally {
    await download.delete();
  }
  console.log('Verified the owner downloaded only the reviewed SKILL.md');
  stage = 'prepare pinned manual and on-demand task skills';
  async function additional(name) {
    const draft = await fixture(alice, '/skills', {name, scope: 'space', content: '# ' + name});
    await fixture(alice, '/skills/' + draft.id + '/action', {action:'publish', version:draft.version});
    return draft;
  }
  const manual = await additional('Ocean checklist');
  const demand = await additional('Ocean receipt');
  const skipped = await additional('Ocean packaging');
  const agent = await fixture(alice, '/agents', {
    name: 'Reviewer', model: 'codex-test', scope: 'space',
    skills: [
      {id:skill.id, version:skill.version, policy:'always'},
      {id:manual.id, version:manual.version, policy:'manual'},
      {id:demand.id, version:demand.version, policy:'demand'},
      {id:skipped.id, version:skipped.version, policy:'manual'},
    ],
  });
  return {agent:agent.id, skill, manual, demand, skipped};
}

async function verifyChat(alice, bob, room, {agent, skill}) {
  const path = '/conversations/' + room.id;
  await reopen(alice);
  await go(bob, '消息');
  stage = 'review project membership and AI policy on the narrow invitation';
  await label(bob, room.name).waitFor();
  await button(bob, '查看并加入').click();
  await displayed(bob, '允许模型使用群内可见内容', 'read model policy before joining');
  await displayed(bob, '外部渠道 · 关闭', 'read external policy before joining');
  const accepted = await action(bob, '加入群聊', '/conversations/invites/respond');
  assert.equal(accepted.id, room.id);
  assert.ok(accepted.visible_from > 0);
  stage = 'open the same room in two browsers';
  await label(alice, room.name).click();
  for (const page of [alice, bob]) await button(page, /^会话设置/).waitFor();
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
  await displayed(alice, 'Please review the receipt flow', 'read the other browser message');
  assert.equal((await fixture(alice, path + '/messages')).messages.length, 1);
  stage = 'mention a pinned role in the isolated model fixture';
  const preview = await fixture(alice, path + '/agents/' + agent + '/preview', {text:'Review', skills:[]});
  assert.deepEqual(preview.skills.filter(row => row.loaded).map(row => row.id), [skill.id]);
  assert.equal(preview.skills.find(row => row.id === skill.id).version, skill.version);
  await fixture(alice, path + '/messages', {
    text:'Review', mentions:[agent], client_msg_id:'browser-mention', generation:room.generation,
  });
  await displayed(bob, 'Reply once @codex', 'read the assistant on the narrow view');
  await displayed(alice, 'Reply once @codex', 'read the assistant on the wide view');
  assert.equal((await fixture(alice, '/tasks')).tasks.length, 0);
  await verifyExport(bob, path, source);
  return source;
}

async function verifyExport(page, path, source) {
  stage = 'open the invited member export on a narrow screen';
  const current = await fixture(page, path);
  await button(page, new RegExp('^消息操作 ' + source.seq)).click();
  await label(page, '导出所选消息').click();
  await displayed(page, '副本无法撤回', 'warn about irreversible downloaded copies');
  stage = 'download selected messages through the authorized export API';
  const [download, response] = await Promise.all([
    page.waitForEvent('download'),
    page.waitForResponse(res => new URL(res.url()).pathname === '/api/v2' + path + '/export' &&
      res.request().method() === 'POST'),
    button(page, '确认下载 JSON').click(),
  ]);
  try {
    assert.equal(response.status(), 200);
    assert.deepEqual(response.request().postDataJSON(), {
      generation: current.generation, messages: [{id:source.id, version:source.version}],
    });
    stage = 'compare downloaded text with the reviewed selection and server response';
    const body = await response.json();
    assert.equal(body.schemaVersion, 1);
    assert.equal(body.room, current.id);
    assert.equal(download.suggestedFilename(), 'funfleet-messages-' + body.exportedAt + '.json');
    assert.deepEqual(JSON.parse(await readFile(await download.path(), 'utf8')), body);
    const {id, seq, version, author_name, author_kind, text, created} = source;
    assert.deepEqual(body.messages, [{id, seq, version, author_name, author_kind, text, created}]);
    stage = 'release the temporary browser download URL';
    assert.ok(download.url().startsWith('blob:'));
    await page.waitForFunction(async url => {
      try { return !(await fetch(url)).ok; }
      catch { return true; }
    }, download.url(), {polling:250, timeout:6000});
  } finally {
    await download.delete();
  }
  console.log('Verified a narrow invited member export downloaded only the reviewed message');
}

async function verifyTask(alice, bob, project, source, destination, {skill, manual, demand, skipped}) {
  stage = 'register an isolated resource';
  const worker = {machine:'browser-fixture', root:'/srv/isolated'};
  const resource = await fixture(alice, '/projects/' + project.id + '/resources', {...worker, actions:['read']});
  stage = 'choose a message and prepare a task';
  await button(alice, new RegExp('^消息操作 ' + source.seq)).click();
  stage = 'open the proposal form';
  await label(alice, '生成任务建议').click();
  stage = 'choose only one pinned manual skill';
  await label(alice, manual.name).click();
  await field(alice, '仓库内相对路径', 'src/main.rs');
  await field(alice, '操作说明', 'Review only the receipt flow');
  const preview = await action(alice, '生成预览', '/proposals');
  assert.deepEqual(preview.sources.map(row => row.id), [source.id]);
  const loaded = [skill.id, manual.id, demand.id].sort();
  assert.deepEqual(preview.agent.skills.filter(row => row.loaded).map(row => row.id).sort(), loaded);
  assert.equal(preview.agent.skills.find(row => row.id === skipped.id).loaded, false);
  const selected = manual.name + ' · v' + manual.version + ' · 手动编写 · 手动 · 已加载';
  await displayed(alice, selected, 'verify the selected manual skill in the proposal');
  await displayed(alice, skipped.name + ' · v' + skipped.version + ' · 手动编写 · 手动 · 未选用',
    'verify a skipped skill remains visible in the proposal');
  assert.equal((await fixture(alice, '/tasks')).tasks.length, 0);
  const confirmed = await action(alice, '确认创建任务', '/proposals/' + preview.id + '/confirm');
  const task = '/tasks/' + confirmed.task_id;
  await label(alice, '排队中').waitFor();
  assert.deepEqual((await fixture(alice, task)).agent_snapshot.skills, preview.agent.skills);
  await displayed(alice, selected, 'read the task skill snapshot');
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
  await displayed(alice, checksum, 'review the approved file checksum');
  assert.equal((await fixture(bob, task)).approval, undefined);
  await button(alice, '核对并批准').click();
  await displayed(alice, selected, 'verify approved skill version in the confirmation');
  await action(alice, '批准一次', task + '/approve');
  const admitted = await report('begin', {approval:approval.id, digest:approval.digest});
  assert.deepEqual(admitted.context.sources.map(row => row.id), [source.id]);
  assert.deepEqual(admitted.context.agent.skills.map(row => row.id).sort(), loaded);
  const pin = admitted.context.agent.skills.find(row => row.id === manual.id);
  assert.equal(pin.version, manual.version);
  assert.equal(pin.text, '# ' + manual.name);
  await report('completed', {result:'Internal review result'});
  stage = 'inspect a live task card and publish only reviewed text';
  await displayed(alice, 'Internal review result', 'read the private result');
  stage = 'see the completed card on the narrow view';
  await button(bob, /任务 · 已完成/).waitFor({timeout:30000});
  async function reviewSummary(text) {
    stage = 'open the summary form';
    await button(alice, '审阅并发布摘要').click();
    stage = 'select the summary destination';
    await label(alice, '接收群').click();
    stage = 'choose the independent group';
    await label(alice, destination.name).click();
    await field(alice, '审阅后的摘要', text);
    const preview = await action(alice, '预览发布', task + '/preview');
    await button(alice, '确认发布').waitFor();
    return preview;
  }
  const initial = await reviewSummary('Withdrawn audience preview');
  stage = 'invalidate the open publication when the destination allows notifications';
  const target = '/conversations/' + destination.id;
  assert.equal(initial.external, 'off');
  await fixture(alice, target, {version:initial.version, external:'notice'}, 'PATCH');
  await button(alice, '确认发布').waitFor({state:'hidden', timeout:30000});
  assert.equal((await fixture(bob, target + '/messages')).messages.length, 0);
  const publication = await reviewSummary('Reviewed receipt summary');
  assert.notEqual(publication.id, initial.id);
  assert.equal(publication.external, 'notice');
  await displayed(alice, '该群允许外部通知', 'review the widened audience before publishing');
  assert.equal(publication.room, destination.id);
  const summary = await action(alice, '确认发布', task + '/publish');
  assert.equal(summary.text, 'Reviewed receipt summary');
  assert.equal(summary.task_id, null);
  const delivered = await fixture(bob, '/conversations/' + destination.id + '/messages');
  assert.deepEqual(delivered.messages.map(m => m.text), [summary.text]);
  assert.ok(!JSON.stringify(delivered).includes('Internal review result'));
  console.log('Verified audience changes withdraw a pending review before a fresh publication');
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
  await displayed(alice, ticket.account, 'check the masked device identity');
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
  await verifyChatRole(alice, project);
  const setup = await selectSkill(alice, bob);
  stage = 'invite instead of adding a user to both groups';
  const contacts = await fixture(alice, '/conversations/contacts');
  assert.ok(contacts.users.find(user => user.id === member.id).projects.includes(project.id));
  const room = await fixture(alice, '/conversations', {
    kind:'group', name:'Ocean engineering', project_id:project.id, allow_model:true,
    members:[{kind:'agent',id:setup.agent}], invitees:[member.id],
  });
  assert.equal(room.members.some(user => user.id === member.id), false);
  const destination = await fixture(alice, '/conversations', {
    kind:'group', name:'Ocean customer', invitees:[member.id],
  });
  const pending = await fixture(bob, '/conversations');
  assert.equal(pending.conversations.length, 0);
  assert.equal(pending.invitations.length, 2);
  const customer = pending.invitations.find(item => item.id === destination.id);
  await fixture(bob, '/conversations/invites/respond', {
    invitation_id:customer.invitation_id, accept:true,
  });
  const source = await verifyChat(alice, bob, room, setup);
  await verifyTask(alice, bob, project, source, destination, setup);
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
