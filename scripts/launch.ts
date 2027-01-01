import { isAbsolute, resolve } from 'node:path'
import { homedir } from 'node:os'
import { statSync } from 'node:fs'

function fail(message: string): never {
    console.error('FunFleet: ' + message)
    process.exit(2)
}

const [command, action, directory, ...rest] = Bun.argv.slice(2)
const env = process.env
const port = env.FUNFLEET_PORT ?? '7310'
if (!/^[1-9]\d{0,4}$/.test(port) || Number(port) > 65535) fail('invalid FUNFLEET_PORT')
const local = 'http://127.0.0.1:' + port
const home = resolve(env.FUNFLEET_HOME || homedir() + '/.funfleet-hapi')
const root = resolve(import.meta.dir, '../hapi')
const machine = env.FUNFLEET_RUNNER_TOKEN
const consoleToken = env.FUNFLEET_TOKEN
// Never inherit a host HAPI session's database, credentials or endpoint.
delete env.DB_PATH
delete env.CLI_API_TOKEN
delete env.HAPI_API_URL
for (const key of Object.keys(env)) {
    if (key.startsWith('FUNFLEET_OIDC_') || key === 'FUNFLEET_TEAM_BOOTSTRAP') delete env[key]
}
if (command === 'hub' && !action) {
    let token = machine
    if (env.FUNFLEET_RUNNERS) {
        let runners
        try { runners = JSON.parse(env.FUNFLEET_RUNNERS) } catch { fail('invalid FUNFLEET_RUNNERS JSON') }
        if (!runners || typeof runners !== 'object' || Array.isArray(runners) || Object.keys(runners).length !== 1) {
            fail('this HAPI adapter requires exactly one Runner credential')
        }
        const [value] = Object.values(runners)
        if (typeof value !== 'string' || (token && token !== value)) fail('invalid or conflicting Runner credentials')
        token = value
    }
    if (!token || token.length < 16 || token.includes(':') || token === consoleToken) fail('provide an independent Runner token')
    if (env.FUNFLEET_LOGIN === undefined && (!consoleToken || consoleToken.length < 16 || consoleToken.includes(':'))) {
        fail('set FUNFLEET_TOKEN or enable FUNFLEET_LOGIN=casdoor')
    }
    if (env.FUNFLEET_LOGIN !== undefined) {
        if (env.FUNFLEET_LOGIN !== 'casdoor') fail('unknown FUNFLEET_LOGIN')
        const { identity, identityRequest } = await import('../hapi/hub/src/api/funfleet')
        if (!identity || identity.service === local) fail('identity service and Hub need different ports')
        try {
            const res = await identityRequest('capabilities')
            const config = await res.json()
            if (!res.ok || config.login !== 'casdoor' || config.origin !== identity.origin) fail('identity mode or public origin mismatch')
        } catch {
            fail('private FunFleet identity API unavailable')
        }
        delete env.FUNFLEET_TOKEN
    }
    env.CLI_API_TOKEN = token
    env.HAPI_HOME = resolve(home, 'hub')
    env.HAPI_LISTEN_HOST = '127.0.0.1'
    env.HAPI_LISTEN_PORT = port
    env.HAPI_PUBLIC_URL = env.FUNFLEET_TEAM_ORIGIN || local
    process.chdir(root)
    if (!await Bun.file('hub/dist/index.js').exists()) fail('run bun run build inside hapi first')
    delete env.FUNFLEET_RUNNERS
    delete env.FUNFLEET_RUNNER_TOKEN
    process.execve(process.execPath, [process.execPath, 'hub/dist/index.js'], env)
} else if (command === 'runner' && action === 'start' && directory && !rest.length) {
    if (!machine || machine.length < 16 || machine.includes(':') || machine === consoleToken) fail('set independent FUNFLEET_RUNNER_TOKEN')
    if (!isAbsolute(directory) || !statSync(directory, { throwIfNoEntry: false })?.isDirectory()) fail('expected an absolute workspace directory')
    const url = env.FUNFLEET_URL || local
    if (new URL(url).origin !== url || (!url.startsWith('https://') && !/^http:\/\/127\.0\.0\.1:\d+$/.test(url))) fail('use HTTPS or loopback for FUNFLEET_URL')
    for (const key of Object.keys(env)) if (key.startsWith('FUNFLEET_')) delete env[key]
    env.HAPI_API_URL = url
    env.HAPI_HOME = resolve(home, 'runner')
    env.CLI_API_TOKEN = machine
    process.chdir(resolve(root, 'cli'))
    process.execve(process.execPath, [process.execPath, resolve(root, 'cli/src/index.ts'), 'runner', 'start-sync', '--workspace-root', directory], env)
} else {
    fail('usage: ./funfleet hub | ./funfleet runner start /absolute/workspace')
}
