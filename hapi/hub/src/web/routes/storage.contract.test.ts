import { afterEach, beforeEach, describe, expect, it } from 'bun:test'
import { mkdtemp, rm, stat, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { Hono } from 'hono'
import type { WebAppEnv } from '../middleware/auth'
import { createStorageRoutes } from './storage'

describe('SQLite usage HTTP contract captured from 6e73bb13', () => {
    let directory: string
    let path: string
    beforeEach(async () => {
        directory = await mkdtemp(join(tmpdir(), 'hapi-usage-'))
        path = join(directory, 'hub.db')
    })
    afterEach(async () => {
        await rm(directory, { recursive: true, force: true })
    })

    function read(namespace = 'default') {
        const app = new Hono<WebAppEnv>()
        app.use('*', async (c, next) => {
            c.set('namespace', namespace)
            await next()
        })
        app.route('/api', createStorageRoutes(path))
        return app.request('/api/storage/sqlite')
    }

    it('does not disclose the database path to a tenant even when the database is missing', async () => {
        const response = await read('tenant')
        expect(response.status).toBe(403)
        expect(response.headers.get('cache-control')).toBeNull()
        expect(await response.json()).toEqual({ error: 'Storage usage is only available to the hub owner' })
    })

    it('preserves the host error and no-store on a missing main file, then permits a retry', async () => {
        const message = await stat(path).then(() => 'unexpected success', error => error.message)
        const failed = await read()
        expect(failed.status).toBe(500)
        expect(failed.headers.get('cache-control')).toBe('no-store')
        expect(await failed.json()).toEqual({ error: message })
        await writeFile(path, '')
        const retried = await read()
        expect(retried.status).toBe(200)
        expect(await retried.json()).toEqual({ path, databaseBytes: 0, walBytes: 0, shmBytes: 0, totalBytes: 0 })
    })

    it('isolates simultaneous owner and tenant reads with both sidecars present', async () => {
        await Promise.all([writeFile(path, 'abc'), writeFile(path + '-wal', 'de'), writeFile(path + '-shm', 'f')])
        const [owner, tenant] = await Promise.all([read(), read('other')])
        expect(tenant.status).toBe(403)
        expect(owner.status).toBe(200)
        expect(owner.headers.get('cache-control')).toBe('no-store')
        expect(await owner.json()).toEqual({ path, databaseBytes: 3, walBytes: 2, shmBytes: 1, totalBytes: 6 })
    })
})
