const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {randomUUID} = require('node:crypto');
const {mkdtempSync, rmSync, symlinkSync} = require('node:fs');
const {tmpdir} = require('node:os');
const {join, resolve} = require('node:path');
const {setTimeout: delay} = require('node:timers/promises');
const {chromium} = require('playwright-core');

const origin = 'http://127.0.0.1:7310';
const owner = {token: randomUUID(), runner: randomUUID(), machine: 'alpha'};
const team = {token: randomUUID(), runner: randomUUID(), machine: 'beta'};
let stage = 'start Hub';

async function api(path, token, body, status = 200) {
  const response = await fetch(origin + '/api/' + path, {
    method: body ? 'POST' : 'GET',
    headers: {authorization: 'Bearer ' + token, 'content-type': 'application/json'},
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(10000),
  });
  assert.equal(response.status, status, path + ' HTTP ' + response.status);
  if (response.ok) return response.json();
}

// A scripted Runner reports to the real Hub, which owns queue, approval and completion events.
async function start(space, id, title) {
  const poll = data => api('v1/poll', space.runner, {agents: ['codex'], busy: false, ...data});
  assert.equal(await poll(), null);
  await api('v1/sessions', space.token, {id, machine: space.machine, agent: 'codex',
    title, prompt: title + ' private prompt'});
  assert.equal((await poll()).id, id);
  const key = randomUUID(), resume = randomUUID();
  const ask = {key, question: false, details: JSON.stringify({title: title + ' private tool'})};
  const progress = {id, output: title + ' private progress', ask};
  return {
    id, title, resume,
    async request() {
      const pending = await poll({busy: true, progress});
      assert.equal(pending.key, key);
      assert.equal(pending.allow, null);
    },
    async deny() {
      await api('v1/sessions/' + id + '/decision', space.token, {key, allow: false});
      assert.equal((await poll({busy: true, progress})).allow, false);
    },
    async finish() {
      const report = {id, success: true, resume, output: title + ' private result'};
      assert.equal(await poll({report}), null);
    },
  };
}

async function activity(space, task, other, running) {
  // Hub timestamps have second precision. Include turns created in the current second.
  const until = Date.now() + 1000, since = until - 31 * 86400000;
  const result = await api('activity?until=' + until + '&since=' + since, space.token);
  assert.equal(result.sessions.length, 1);
  const [row] = result.sessions;
  assert.deepEqual([row.id, row.machineId, row.title], [task.id, space.machine, task.title]);
  assert.equal(row.turns.length, 1);
  assert.equal(row.turns[0].endReason, running ? null : 'done');
  assert.equal(row.agentSessionId, running ? null : task.resume);
  assert.ok(!JSON.stringify(result).includes(other.title));
  await api('activity?until=' + until + '&since=' + (since - 1), space.token, undefined, 400);
  return row;
}

async function verify(context, page) {
  const id = randomUUID();
  const first = await start(owner, id, 'owner-fixture');
  const isolated = await start(team, id, 'team-fixture');
  const other = await context.newPage();
  await page.bringToFront();
  await context.grantPermissions(['notifications'], {origin});
  const cdp = await context.newCDPSession(page);
  await cdp.send('Emulation.setFocusEmulationEnabled', {enabled: false});
  page.setDefaultTimeout(25000);
  const button = name => page.getByRole('button', {name, exact: typeof name === 'string', disabled: false});
  const toggle = page.getByText('网页后台通知').or(page.locator('[aria-label*="网页后台通知"]')).first();
  stage = 'sign in to the Web console and wait for its Service Worker';
  await page.goto(origin + '/#' + new URLSearchParams({hub: origin, token: owner.token}));
  await page.locator('flt-semantics-placeholder').evaluate(el => el.click());
  await button('连接 Hub').click();
  await button(/owner-fixture/).waitFor();
  assert.equal(page.url(), origin + '/');
  await page.waitForFunction(() => navigator.serviceWorker.controller?.state === 'activated');
  // Observe every attempted display, including transient or replaced notices. Keep the
  // native API and also read the actual browser notification store below.
  await page.evaluate(() => {
    window.noticeCalls = [];
    const show = ServiceWorkerRegistration.prototype.showNotification;
    ServiceWorkerRegistration.prototype.showNotification = function (...args) {
      window.noticeCalls.push([document.hidden, ...structuredClone(args)]);
      return show.apply(this, args);
    };
  });
  let simulated = false;
  async function background() {
    await other.bringToFront();
    if (!simulated) {
      await page.waitForFunction(() => document.hidden, null, {polling: 50, timeout: 1500})
        .catch(error => {
          if (error.name !== 'TimeoutError') throw error;
          simulated = true;
        });
    }
    if (simulated) {
      // Some headless Chrome versions force all attached targets to remain visible.
      await page.evaluate(() => {
        Object.defineProperty(document, 'hidden', {value: true, configurable: true});
        Object.defineProperty(document, 'visibilityState', {value: 'hidden', configurable: true});
        document.dispatchEvent(new Event('visibilitychange'));
      });
    }
    assert.equal(await page.evaluate(() => document.hidden), true);
    console.log('Background mode', simulated ? 'simulated document visibility' : 'real Chromium tab switch');
  }
  async function foreground() {
    await page.bringToFront();
    if (simulated) await page.evaluate(() => {
      delete document.hidden;
      delete document.visibilityState;
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await page.waitForFunction(() => !document.hidden, null, {polling: 50});
  }
  async function notifications(enabled) {
    await toggle.click();
    // Wait for the real asynchronous permission and worker handshake in share.js.
    await page.waitForFunction(on => Boolean(activityTag) === on, enabled);
  }
  const tag = await page.evaluate(async () => {
    const channel = new MessageChannel();
    const client = new Promise((resolve, reject) => {
      const timeout = setTimeout(() => reject(Error('No Service Worker client ID')), 5000);
      channel.port1.onmessage = e => {
        clearTimeout(timeout);
        resolve(e.data);
      };
    });
    navigator.serviceWorker.controller.postMessage('funfleet-activity-client', [channel.port2]);
    const id = await client;
    channel.port1.close();
    return 'funfleet-activity:' + id;
  });
  const expected = [];
  const snapshot = match => page.waitForResponse(async res =>
    res.ok() && new URL(res.url()).pathname === '/api/v1/fleet' && match(await res.json()));
  async function notice(body) {
    // Poll from Node so a hidden tab cannot throttle the timer. Resolve the native
    // notification list before testing it and keep the exact snapshot that matched.
    const deadline = Date.now() + 25000;
    let displayed;
    do {
      displayed = await page.evaluate(async () => {
        const registration = await navigator.serviceWorker.ready;
        const notices = await registration.getNotifications();
        return notices.map(n => [n.title, n.tag, n.body]);
      });
      if (body ? displayed.some(n => n[2] === body) : displayed.length === 0) break;
      await delay(40);
    } while (Date.now() < deadline);
    if (body) expected.push([true, 'FunFleet', {body, tag}]);
    assert.deepEqual(await page.evaluate(() => window.noticeCalls), expected);
    assert.deepEqual(displayed, body ? [['FunFleet', tag, body]] : []);
  }

  stage = 'same-ID namespace isolation and background approval';
  await notifications(true);
  await background();
  await isolated.finish();
  await first.request();
  await notice('待处理请求 1');
  const pending = await activity(owner, first, isolated, true);
  assert.equal(pending.waits.length, 1);
  assert.equal(pending.waits[0].end, null);
  await activity(team, isolated, first, false);
  stage = 'completion replaces the approval with counts only';
  await first.deny();
  await first.finish();
  await notice('已结束任务 1');
  const done = await activity(owner, first, isolated, false);
  assert.equal(done.waits.length, 1);
  assert.ok(done.waits[0].end >= done.waits[0].start);
  console.log('Same-ID activity isolated across namespaces. Pending and finished alerts contained counts only.');

  stage = 'disable in Flutter, clear the displayed notice, then receive another approval';
  await foreground();
  await notifications(false);
  await notice(null);
  const second = await start(owner, randomUUID(), 'second-fixture');
  await button(/second-fixture/).waitFor();
  await background();
  // Wait for a second snapshot with the same pending decision. Flutter serializes refreshes,
  // so it must have consumed the first while still in the background.
  for (let i = 0; i < 2; i++) {
    await Promise.all([snapshot(data => data.approvals.some(a => a.task === second.id)), second.request()]);
  }
  await notice(null);
  await foreground();
  await button(/待审批 1/).waitFor();

  stage = 'revoke browser permission while the Flutter switch is enabled';
  await notifications(true);
  await context.clearPermissions();
  await page.waitForFunction(() => Notification.permission !== 'granted');
  await background();
  await second.deny();
  for (let i = 0; i < 2; i++) {
    await Promise.all([
      snapshot(data => data.sessions.some(s => s.thread === second.id && s.state === 'done')),
      second.finish(),
    ]);
  }
  await foreground();
  await button(/待审批 1/).waitFor({state: 'hidden'});
  await notifications(false);
  await context.grantPermissions(['notifications'], {origin});
  await page.waitForFunction(() => Notification.permission === 'granted');
  await notice(null);
  console.log('No new notices after disabling in Flutter or revoking Chromium permission.');

  stage = 're-enable, receive completion and log out with a notice still displayed';
  const last = await start(owner, randomUUID(), 'last-fixture');
  await button(/last-fixture/).waitFor();
  await notifications(true);
  await background();
  await last.finish();
  await notice('已结束任务 1');
  await foreground();
  await button('退出').click();
  await button('连接 Hub').waitFor();
  await notice(null);
  await background();
  const later = await start(owner, randomUUID(), 'after-logout');
  await later.request();
  await later.deny();
  await later.finish();
  await foreground();
  await button('连接 Hub').waitFor();
  await notice(null);
  assert.doesNotMatch(await page.locator('body').ariaSnapshot(), /owner-fixture|second-fixture|last-fixture|after-logout|待审批/);
  console.log('Flutter switch cleared notices and suppressed new approvals. Logout cleared the notice and console.');
}

async function check() {
  const directory = mkdtempSync(join(tmpdir(), 'fleet-notices-'));
  symlinkSync(resolve('web'), join(directory, 'web'), 'dir');
  const hub = spawn(resolve('target/debug/funfleet'), ['hub'], {cwd: directory, stdio: 'inherit', env: {
    FUNFLEET_TOKEN: owner.token, FUNFLEET_CODEX_ONLY: '1',
    FUNFLEET_RUNNERS: JSON.stringify({[owner.machine]: owner.runner}),
    FUNFLEET_NAMESPACES: JSON.stringify({team: {token: team.token, runners: {[team.machine]: team.runner}}}),
  }});
  let context, page;
  try {
    for (let i = 0; ; i++) {
      assert.equal(hub.exitCode, null, 'Hub stopped during startup');
      if ((await fetch(origin + '/health').catch(() => null))?.ok) break;
      assert.ok(i < 100, 'Hub did not become ready');
      await delay(100);
    }
    context = await chromium.launchPersistentContext('', {
      executablePath: process.env.CHROME_BIN, viewport: {width: 1440, height: 1400},
    });
    page = await context.newPage();
    await verify(context, page);
  } catch (error) {
    const snapshot = page && await page.locator('body').ariaSnapshot().catch(() => '');
    if (snapshot) console.error(snapshot.replaceAll(owner.token, '[redacted]').slice(0, 2000));
    throw error;
  } finally {
    await context?.close();
    hub.kill();
    rmSync(directory, {recursive: true, force: true});
  }
}
check().catch(error => {
  console.error('Failed at', stage, String(error).replaceAll(owner.token, '[redacted]'));
  process.exitCode = 1;
});
