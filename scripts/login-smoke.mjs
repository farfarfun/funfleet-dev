// Isolated Rust identity API fixture. No real accounts or OIDC secrets.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { once } from 'node:events'
import { mkdtemp, rm } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { createServer } from 'node:http'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const { io } = createRequire(new URL('../hapi/web/package.json', import.meta.url))('socket.io-client')
const { chromium } = createRequire(new URL('../hapi/package.json', import.meta.url))('playwright')
const home = await mkdtemp(join(tmpdir(), 'fleet-check-'))
const machine = randomUUID()
const web = randomUUID()
const local = '127.0.0.1'
const portServer = createServer().listen(0, local)
await once(portServer, 'listening')
const port = String(portServer.address().port)
const origin = 'http://' + local + ':' + port
await new Promise(resolve => portServer.close(resolve))
let binding = true
let owner = true
let live = false
let offline = false
let body
const issuer = createServer(async (req, res) => {
    const json = (value, status = 200) => {
        res.writeHead(status, { 'content-type': 'application/json' })
        res.end(JSON.stringify(value))
    }
    if (offline) return json({}, 503)
    assert.equal(req.headers.authorization, undefined)
    if (req.url === '/api/v2/capabilities') return json({ login: 'casdoor', bindingRequired: binding, origin })
    if (req.url === '/api/v2/auth/oidc/start') {
        assert.equal(req.headers.origin, origin)
        let data = ''
        for await (const chunk of req) data += chunk
        body = JSON.parse(data)
        res.setHeader('Set-Cookie', 'ff_team_flow=state; HttpOnly; Path=/')
        return json({ url: origin + '/api/v2/auth/oidc/callback?code=fixture&state=ok' })
    }
    if (req.url === '/api/v2/auth/oidc/callback?code=fixture&state=ok') {
        assert.match(req.headers.cookie || '', /ff_team_flow=state/)
        binding = false
        live = true
        res.writeHead(302, { location: '/', 'set-cookie': [
            'ff_team=fixture; HttpOnly; Path=/', 'ff_team_flow=; Max-Age=0; HttpOnly; Path=/'
        ] })
        return res.end()
    }
    if (req.url === '/api/v2/me') {
        if (!live || !req.headers.cookie?.includes('ff_team=fixture')) return json({}, 401)
        return json({ id: 'user', session: 'one', role: 'owner', space: 'default', console: owner, server_time: 100, expires_at: 10000 })
    }
    if (req.url === '/api/v2/auth/logout') {
        assert.equal(req.headers['x-funfleet-session'], 'one')
        live = false
        res.setHeader('Set-Cookie', 'ff_team=; Max-Age=0; HttpOnly; Path=/')
        return json({ ok: true })
    }
    json({}, 404)
}).listen(0, local)
await once(issuer, 'listening')
const env = {
    HOME: home, PATH: process.env.PATH, FUNFLEET_PORT: port, FUNFLEET_TOKEN: web,
    FUNFLEET_RUNNERS: JSON.stringify({ local: machine }), FUNFLEET_LOGIN: 'casdoor',
    FUNFLEET_IDENTITY_URL: 'http://' + local + ':' + issuer.address().port, FUNFLEET_TEAM_ORIGIN: origin
}
let hub, browser, runner, terminal
async function stop(child) {
    if (!child || child.exitCode !== null || child.signalCode !== null) return
    const exit = once(child, 'exit')
    child.kill('SIGTERM')
    const timer = setTimeout(() => child.kill('SIGKILL'), 5000)
    await exit
    clearTimeout(timer)
}
async function start(config) {
    hub = spawn('./funfleet', ['hub'], { env: config, stdio: ['ignore', 'ignore', 'inherit'] })
    for (let n = 0; n < 100; n++) {
        assert.equal(hub.exitCode, null)
        if (await fetch(origin + '/health').then(r => r.ok, () => false)) return
        await delay(100)
    }
    assert.fail('Hub startup timeout')
}
const auth = (data, headers = {}) => fetch(origin + '/api/auth', {
    method: 'POST', headers: { origin, 'content-type': 'application/json', ...headers }, body: JSON.stringify(data)
})
try {
    await start(env)
    assert.equal((await auth({ accessToken: web })).status, 401)
    assert.equal((await auth({ accessToken: machine })).status, 401)
    assert.equal((await auth({ casdoor: 'one' }, { origin: 'https://other.example' })).status, 403)
    assert.equal((await fetch(origin + '/api/v2/members')).status, 404)
    assert.equal((await fetch(origin + '/cli/features', { headers: { authorization: 'Bearer ' + machine } })).status, 200)
    browser = await chromium.launch({ executablePath: process.env.CHROME_BIN })
    const page = await browser.newPage()
    page.setDefaultTimeout(10000)
    await page.route(url => url.origin !== origin, route => route.abort())
    await page.goto(origin)
    await page.getByPlaceholder('一次性绑定码').fill('bind-test')
    const signIn = () => page.getByRole('button', { name: '使用 Casdoor 登录' }).click()
    const login = page.waitForResponse(origin + '/api/auth')
    await signIn()
    const response = await login
    assert.equal(response.status(), 200)
    assert.deepEqual(body, { bootstrap: 'bind-test' })
    const { token } = await response.json()
    const access = (cookie = 'ff_team=fixture') => fetch(origin + '/api/storage/sqlite', {
        headers: { authorization: 'Bearer ' + token, cookie }
    })
    assert.equal((await access()).status, 200)
    assert.equal((await access('')).status, 401)
    assert.equal((await auth({ casdoor: 'wrong' }, { cookie: 'ff_team=fixture' })).status, 401)
    terminal = io(origin + '/terminal', {
        transports: ['websocket'], auth: { token }, extraHeaders: { cookie: 'ff_team=fixture' }, reconnection: false
    })
    await Promise.race([
        once(terminal, 'connect'),
        once(terminal, 'connect_error').then(([error]) => { throw error })
    ])
    const closed = once(terminal, 'disconnect')
    const stream = await fetch(origin + '/api/events', {
        headers: { authorization: 'Bearer ' + token, cookie: 'ff_team=fixture' },
        signal: AbortSignal.timeout(22000)
    })
    assert.equal(stream.status, 200)
    const reader = stream.body.getReader()
    assert.equal((await reader.read()).done, false)
    owner = false
    assert.equal((await access()).status, 403)
    await Promise.race([closed, delay(19000, null, { ref: false }).then(() => assert.fail('Revocation timeout'))])
    while (!(await reader.read()).done) { /* drain any pending heartbeat before close */ }
    await page.getByText('此账号没有控制台权限。').waitFor()
    owner = true
    offline = true
    assert.equal((await access()).status, 503)
    offline = false
    await page.goto(origin + '/settings/storage')
    await page.getByTestId('storage-pie-path').waitFor()
    await page.getByText('退出登录').first().click()
    await page.getByText('使用 Casdoor 登录').waitFor()
    assert.equal((await access()).status, 401)
    await page.goto(origin + '/?join=1')
    await page.getByPlaceholder('邀请码').fill('invite-test')
    owner = false
    await signIn()
    await page.getByText('此账号没有控制台权限。').waitFor()
    assert.deepEqual(body, { invite: 'invite-test' })
    await browser.close()
    await stop(hub)
    const personal = { ...env }
    delete personal.FUNFLEET_LOGIN
    delete personal.FUNFLEET_TEAM_ORIGIN
    delete personal.FUNFLEET_IDENTITY_URL
    await start(personal)
    assert.equal((await access()).status, 401)
    assert.equal((await auth({ accessToken: machine })).status, 401)
    const session = await auth({ accessToken: web })
    assert.equal(session.status, 200)
    const personalJwt = (await session.json()).token
    runner = spawn('./funfleet', ['runner', 'start', home], {
        env: { HOME: home, PATH: env.PATH, FUNFLEET_PORT: port, FUNFLEET_RUNNER_TOKEN: machine },
        stdio: ['ignore', 'ignore', 'inherit']
    })
    for (let n = 0; n < 100; n++) {
        const devices = await fetch(origin + '/api/machines', { headers: { authorization: 'Bearer ' + personalJwt } })
        if ((await devices.json()).machines?.length > 0) break
        assert.equal(runner.exitCode, null)
        if (n === 99) assert.fail('Runner registration timeout')
        await delay(150)
    }
    console.log('FunFleet login, binding, invitation, grant, logout, restart and Runner registration passed')
} finally {
    terminal?.disconnect()
    await browser?.close().catch(() => {})
    await stop(runner)
    await stop(hub)
    issuer.close()
    await rm(home, { recursive: true, force: true })
}
