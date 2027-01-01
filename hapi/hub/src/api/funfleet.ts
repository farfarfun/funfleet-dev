import { z } from 'zod'

// Rust owns OIDC, durable account bindings, workspace membership and revocation.
// The Hub only grants the HAPI default namespace to an authorized console owner.
const profile = z.object({
    id: z.string().min(1), session: z.string().min(1), space: z.string(),
    role: z.string(), console: z.boolean(), expires_at: z.number().int(),
    server_time: z.number().int(),
})

export function identityConfig(env = process.env) {
    if (env.FUNFLEET_LOGIN === undefined) return null
    if (env.FUNFLEET_LOGIN !== 'casdoor') throw new Error('Unknown FUNFLEET_LOGIN')
    const origin = env.FUNFLEET_TEAM_ORIGIN
    const service = env.FUNFLEET_IDENTITY_URL
    if (!origin || !service || !/^http:\/\/127\.0\.0\.1:\d+$/.test(service) || new URL(service).origin !== service) {
        throw new Error('Set FUNFLEET_TEAM_ORIGIN and a private loopback FUNFLEET_IDENTITY_URL')
    }
    if (new URL(origin).origin !== origin || (!origin.startsWith('https://') && !/^http:\/\/127\.0\.0\.1:\d+$/.test(origin))) {
        throw new Error('FUNFLEET_TEAM_ORIGIN must be an HTTPS origin or local loopback')
    }
    return { origin, service }
}

export const identity = identityConfig()

export function identityRequest(path: string, cookie?: string, init: RequestInit = {}) {
    if (!identity) throw new Error('Casdoor is disabled')
    const headers = new Headers(init.headers)
    const cookies = cookie?.split(/;\s*/).filter(pair => /^(?:__Host-)?ff_team(?:_flow)?=/.test(pair))
    if (cookies?.length) headers.set('cookie', cookies.join('; '))
    return fetch(identity.service + '/api/v2/' + path, {
        ...init, headers, redirect: 'manual', signal: AbortSignal.timeout(8000)
    })
}

export async function consoleSession(cookie: string | undefined, expected: string) {
    if (!cookie || !expected) return { status: 401 } as const
    try {
        const res = await identityRequest('me', cookie, { headers: { 'X-FunFleet-Session': expected } })
        if (!res.ok) return { status: res.status === 403 ? 403 : res.status === 401 ? 401 : 503 } as const
        const me = profile.parse(await res.json())
        if (me.session !== expected || me.expires_at <= me.server_time) return { status: 401 } as const
        if (!me.console || me.space !== 'default' || me.role !== 'owner') return { status: 403 } as const
        return { status: 200, me } as const
    } catch {
        return { status: 503 } as const
    }
}

export async function checkWebSession(cookie: string | undefined, session: unknown) {
    if (!identity) return session === undefined ? 200 : 401
    if (typeof session !== 'string') return 401
    return (await consoleSession(cookie, session)).status
}

// Reauthorize long-lived subscriptions, even when the browser never reconnects.
export function watchSession(cookie: string | undefined, session: unknown, close: () => void) {
    if (!identity) return () => {}
    const timer = setInterval(async () => {
        if (await checkWebSession(cookie, session) !== 200) {
            clearInterval(timer)
            close()
        }
    }, 15000)
    return () => clearInterval(timer)
}
