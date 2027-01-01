import type { MessagesResponse } from '@hapi/protocol/apiTypes'
import { expect, test } from 'bun:test'
import type { Database } from 'bun:sqlite'
import { Store } from '../../store'
import { MessageService } from '../../sync/messageService'
import type { SyncEngine } from '../../sync/syncEngine'
import { createMessagesRoutes } from './messages'

test('Hub reads history without a Runner and checks access before validating a snapshot', async () => {
    const store = new Store(':memory:')
    const session = store.sessions.getOrCreateSession('history', { path: '/tmp' }, null, 'default')
    const id = session.id
    const messages = store.messages
    const service = new MessageService(store, {} as never, {} as never)
    let allowed = true
    let reads = 0
    let validations = 0
    const app = createMessagesRoutes(() => ({
        resolveSessionAccess: () => allowed ? { ok: true, sessionId: id, session } : { ok: false, reason: 'access-denied' },
        getMessageWindowVersion: () => { validations++; return messages.getWindowVersion(id) },
        getMessagesPage: (key: string, options: { limit: number }) => {
            reads++
            return service.getMessagesPage(key, options)
        }
    } as unknown as SyncEngine))
    const get = (query = '') => app.request('/sessions/' + id + '/messages?limit=20' + query)
    const page = async (query = '') => await (await get(query)).json() as MessagesResponse
    const row = messages.addMessage(id, { role: 'user', content: 'hello' }, 'test')
    expect((await page()).page.windowVersion).toBeUndefined()
    const first = await page('&window=new')
    expect(first.messages[0].id).toBe(row.id)
    const version = first.page.windowVersion
    if (!version) throw new Error("Missing version")
    const query = '&window=' + version
    expect(await (await get(query)).json()).toEqual({ unchanged: true })
    expect(reads).toBe(2)
    allowed = false
    expect((await get(query)).status).toBe(403)
    expect(validations).toBe(2)
    allowed = true
    const other = store.sessions.getOrCreateSession('other', { path: '/tmp' }, null, 'default')
    messages.addMessage(other.id, {}, 'other')
    const db = (store as unknown as { db: Database }).db
    db.exec('BEGIN; UPDATE messages SET content=content; ROLLBACK')
    expect(messages.getWindowVersion(id)).toBe(version)
    messages.markMessagesInvoked(id, ['test'], Date.now())
    const updated = (await page(query)).page.windowVersion
    expect(updated).not.toBe(version)
    messages.addMessage(id, {}, 'second')
    const appended = messages.getWindowVersion(id)
    expect(appended).not.toBe(updated)
    const otherVersion = messages.getWindowVersion(other.id)
    db.query('UPDATE messages SET session_id=? WHERE id=?').run(other.id, row.id)
    expect(messages.getWindowVersion(id)).not.toBe(appended)
    expect(messages.getWindowVersion(other.id)).not.toBe(otherVersion)
    const moved = messages.getWindowVersion(id)
    db.query('DELETE FROM messages WHERE session_id=?').run(id)
    expect(messages.getWindowVersion(id)).not.toBe(moved)
    db.close()
})
