import { Hono } from 'hono'
import { storageUsage } from '../../api/storageUsage'
import type { WebAppEnv } from '../middleware/auth'

export function createStorageRoutes(dbPath: string): Hono<WebAppEnv> {
    const app = new Hono<WebAppEnv>()

    app.get('/storage/sqlite', async (c) => {
        const result = await storageUsage(c.get('namespace'), dbPath)
        if (result.status !== 403) c.header('Cache-Control', 'no-store')
        return c.json(result.body, result.status)
    })

    return app
}
