// Run after "cd hapi && bun run build". No real account, runner or agent is used.
import { seedHistory, checkHistory } from './history-smoke.mjs'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { once } from 'node:events'
import { mkdtemp, rm } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const { chromium } = createRequire(new URL('../hapi/package.json', import.meta.url))('playwright')
const server = createServer().listen(0, '127.0.0.1')
await once(server, 'listening')
const port = String(server.address().port)
const origin = 'http://127.0.0.1:' + port
await new Promise(resolve => server.close(resolve))
const home = await mkdtemp(join(tmpdir(), 'hapi-contract-'))
const secret = randomUUID()
const sessionId = seedHistory(home)
const hub = spawn('bun', ['hub/dist/index.js'], {
    cwd: new URL('../hapi/', import.meta.url),
    env: {
        PATH: process.env.PATH, HOME: home, HAPI_HOME: home, CLI_API_TOKEN: secret,
        HAPI_LISTEN_HOST: '127.0.0.1', HAPI_LISTEN_PORT: port, HAPI_PUBLIC_URL: origin,
    },
    stdio: 'ignore',
})
const exit = once(hub, 'exit')
let browser
try {
    const endpoint = origin + '/api/storage/sqlite'
    for (let i = 0; i < 100; i++) {
        if (hub.exitCode !== null) throw new Error('Hub exited before accepting requests')
        if (await fetch(endpoint).then(r => r.status === 401, () => false)) break
        await delay(100)
    }
    assert.equal((await fetch(endpoint)).status, 401)
    const auth = await fetch(origin + '/api/auth', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ accessToken: secret + ':tenant' }),
    })
    assert.equal(auth.status, 200)
    const tenant = await auth.json()
    assert.equal((await fetch(endpoint, { headers: { authorization: 'Bearer ' + tenant.token } })).status, 403)
    browser = await chromium.launch({ executablePath: process.env.CHROME_BIN })
    const page = await browser.newPage()
    page.setDefaultTimeout(15000)
    await page.route(url => url.origin !== origin, route => route.abort())
    await page.goto(origin)
    await page.locator('input[type=password]').fill(secret)
    await page.locator('button[type=submit]').click()
    await page.locator('input[type=password]').waitFor({ state: 'hidden' })
    const response = page.waitForResponse(endpoint)
    await page.goto(origin + '/settings/storage')
    const usage = await response
    assert.equal(usage.status(), 200)
    assert.equal(usage.headers()['cache-control'], 'no-store')
    const data = await usage.json()
    assert.equal(data.totalBytes, data.databaseBytes + data.walBytes + data.shmBytes)
    assert.ok(data.databaseBytes > 0)
    assert.ok((await page.getByTestId('storage-pie-path').textContent()).includes(data.path))
    await checkHistory(page, origin, sessionId, tenant)
    console.log('Storage smoke passed: anonymous 401, tenant 403, owner 200 and chart')
} finally {
    await browser?.close().catch(() => {})
    if (hub.exitCode === null) hub.kill('SIGTERM')
    const timer = setTimeout(() => hub.kill('SIGKILL'), 5000)
    await exit
    clearTimeout(timer)
    await rm(home, { recursive: true, force: true })
}
