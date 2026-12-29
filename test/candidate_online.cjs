const assert = require('node:assert/strict');
const enterField = require('./browser-input.cjs');
const { chromium } = require('playwright-core');

const origin = process.env.FUNFLEET_URL;
const prompts = JSON.parse(process.env.PROMPTS);
const answers = JSON.parse(process.env.ANSWERS);
let stage = 'start Chromium';

async function verify() {
  assert.equal(origin, 'https://funfleet.test:8443');
  assert.ok(!prompts[1].includes(answers[0]));
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_BIN,
    args: [
      '--ignore-certificate-errors-spki-list=' + process.env.FUNFLEET_SPKI,
      '--host-resolver-rules=MAP funfleet.test 127.0.0.1, MAP * ~NOTFOUND',
      '--no-proxy-server',
    ],
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 960 },
      serviceWorkers: 'block',
    });
    page.setDefaultTimeout(20000);
    await page.route(url => url.origin !== origin, route => route.abort());
    const ids = [];
    const done = page.getByRole('group', { name: 'done', exact: true });
    const send = page.getByRole('button', { name: '发送', exact: true, disabled: false });
    const refresh = page.getByRole('button', { name: /^刷新/ });
    const fleet = url => url.pathname === '/api/v1/fleet' && url.searchParams.get('thread') === ids[0];

    async function connect() {
      // 令牌只放在片段中，由同源 Flutter 入口读取并清除。
      const fragment = '#' + new URLSearchParams({ hub: origin, token: process.env.FUNFLEET_TOKEN });
      if (ids.length === 0) {
        await page.goto(origin + '/' + fragment);
      } else {
        await page.evaluate(value => history.replaceState(null, '', value), fragment);
        await page.reload();
      }
      await page.locator('flt-semantics-placeholder').evaluate(el => el.click());
      await page.getByRole('button', { name: '连接 Hub' }).click();
      await page.getByText('会话控制台').first().waitFor();
      assert.equal(page.url(), origin + '/');
    }

    async function snapshot(button) {
      const [response] = await Promise.all([
        page.waitForResponse(res => fleet(new URL(res.url())) && res.ok()),
        button.click(),
      ]);
      const rows = (await response.json()).messages.reverse();
      assert.deepEqual(rows.map(row => row.id), ids);
      for (const [i, row] of rows.entries()) {
        assert.equal(row.state, 'done');
        assert.equal(row.prompt, prompts[i]);
        assert.equal(row.output, answers[i]);
      }
      await done.nth(ids.length - 1).waitFor();
      assert.equal(await done.count(), ids.length);
    }

    stage = 'HTTPS sign-in';
    await connect();
    for (let i = 0; i < 2; i++) {
      stage = 'compose turn ' + (i + 1);
      await send.waitFor();
      await enterField(page, page.getByRole('textbox', { disabled: false }).last(), prompts[i]);
      stage = 'send turn ' + (i + 1);
      const [response] = await Promise.all([
        page.waitForResponse(res => res.url() === origin + '/api/v1/sessions' && res.request().method() === 'POST'),
        send.click(),
      ]);
      assert.equal(response.status(), 200);
      const body = response.request().postDataJSON();
      const result = await response.json();
      assert.equal(body.agent, 'codex');
      assert.equal(body.prompt, prompts[i]);
      assert.equal(body.thread, ids[0]);
      assert.ok(result.id && !ids.includes(result.id));
      ids.push(result.id);
      assert.equal(result.thread, ids[0]);
      stage = 'receive turn ' + (i + 1);
      await page.getByRole('group', { name: /^(done|failed)$/ }).nth(i).waitFor({ timeout: 80000 });
      await snapshot(refresh);
      if (i === 0) {
        stage = 'reload and reopen the first turn';
        await connect();
        await snapshot(page.getByRole('button', { name: new RegExp(answers[0]) }));
      }
    }
    stage = 'lose and restore the browser connection';
    await page.route(fleet, route => route.abort('internetdisconnected'));
    await Promise.all([
      page.waitForEvent('requestfailed', request => fleet(new URL(request.url()))),
      refresh.click(),
    ]);
    await page.getByRole('button', { name: '发送', exact: true, disabled: true }).waitFor();
    await page.unroute(fleet);
    await snapshot(refresh);
    await send.waitFor();
    console.log('Chromium HTTPS verified two unique turns, reload, continuation and snapshot recovery');
  } finally {
    await browser.close();
  }
}

// Playwright 的诊断可能包含完整 URL、页面或请求正文。
verify().catch(error => {
  console.log('Chromium failed at ' + stage, error.name);
  process.exitCode = 1;
});
