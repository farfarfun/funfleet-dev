import { Hono } from 'hono'
import { bodyLimit } from 'hono/body-limit'
import { SignJWT } from 'jose'
import { consoleSession, identity, identityRequest } from '../../api/funfleet'
import { getOrCreateOwnerId } from '../../config/ownerId'
import type { WebAppEnv } from '../middleware/auth'

const endpoints = new Map([
    ['capabilities', 'GET'], ['me', 'GET'], ['auth/oidc/start', 'POST'],
    ['auth/oidc/callback', 'GET'], ['auth/oidc/backchannel-logout', 'POST'], ['auth/logout', 'POST']
])

export function funfleetRoutes(secret: Uint8Array) {
    const app = new Hono<WebAppEnv>()
    const origin = identity!.origin
    app.use('/auth', bodyLimit({ maxSize: 32768 }))
    app.use('/v2/*', bodyLimit({ maxSize: 32768 }))
    app.use('*', async (c, next) => {
        if (c.req.path !== '/api/auth' && !c.req.path.startsWith('/api/v2/')) return next()
        c.header('Cache-Control', 'no-store')
        c.header('Referrer-Policy', 'no-referrer')
        if (c.req.method === 'POST' && c.req.path !== '/api/v2/auth/oidc/backchannel-logout'
            && c.req.header('origin') !== origin) return c.json({ error: 'Origin rejected' }, 403)
        await next()
    })
    app.all('/v2/*', async c => {
        const path = c.req.path.slice('/api/v2/'.length)
        if (endpoints.get(path) !== c.req.method) return c.notFound()
        const headers = new Headers()
        for (const name of ['origin', 'content-type', 'x-funfleet-session']) {
            const value = c.req.header(name)
            if (value) headers.set(name, value)
        }
        const search = path === 'auth/oidc/callback' ? new URL(c.req.url).search : ''
        try {
            const result = await identityRequest(path + search, c.req.header('cookie'), {
                method: c.req.method, headers,
                body: c.req.method === 'POST' ? await c.req.arrayBuffer() : undefined
            })
            for (const cookie of result.headers.getSetCookie()) c.header('Set-Cookie', cookie, { append: true })
            for (const name of ['location', 'content-type', 'retry-after']) {
                const value = result.headers.get(name)
                if (value) c.header(name, value)
            }
            return new Response(result.body, { status: result.status, headers: c.res.headers })
        } catch {
            return c.json({ error: 'Identity unavailable' }, 503)
        }
    })
    app.post('/auth', async c => {
        const body = await c.req.json().catch(() => null)
        if (typeof body?.casdoor !== 'string') return c.json({ error: 'Casdoor required' }, 401)
        const result = await consoleSession(c.req.header('cookie'), body.casdoor)
        if (result.status !== 200) return c.json({ error: 'Console unavailable' }, result.status)
        const { me } = result
        const uid = await getOrCreateOwnerId()
        const token = await new SignJWT({ uid, ns: 'default', ff: me.session })
            .setProtectedHeader({ alg: 'HS256' }).setIssuedAt()
            .setExpirationTime(Math.floor(Date.now() / 1000) + Math.min(14400, me.expires_at - me.server_time))
            .sign(secret)
        return c.json({ token, user: { id: uid, firstName: 'FunFleet' } })
    })
    return app
}
