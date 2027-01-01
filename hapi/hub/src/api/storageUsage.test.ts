import { expect, it, mock } from 'bun:test'
import { storageUsage } from './storageUsage'

it('denies non-owners without invoking the core', async () => {
    const measure = mock(async () => 42)
    for (const namespace of ['', 'tenant', 'Default']) {
        expect((await storageUsage(namespace, 'private', measure)).status).toBe(403)
    }
    expect(measure).not.toHaveBeenCalled()
})

it('owns the choice of required and optional files and combines their sizes', async () => {
    const measure = mock(async (path: string, _missing: 'error' | 'zero') => path.length)
    const result = await storageUsage('default', 'db', measure)
    expect(measure.mock.calls).toEqual([['db', 'error'], ['db-wal', 'zero'], ['db-shm', 'zero']])
    expect(result).toEqual({
        status: 200,
        body: { path: 'db', databaseBytes: 2, walBytes: 6, shmBytes: 6, totalBytes: 14 },
    })
})

it('does not publish a partial total when a sidecar read fails', async () => {
    const result = await storageUsage('default', 'db', async path => {
        if (path === 'db-wal') throw new Error('read failed')
        return 12
    })
    expect(result).toEqual({ status: 500, body: { error: 'read failed' } })
    expect(await storageUsage('default', 'db', async () => Promise.reject(null))).toEqual({
        status: 500, body: { error: 'Failed to read SQLite storage usage' },
    })
})
