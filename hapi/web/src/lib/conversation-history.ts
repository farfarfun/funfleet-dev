import type { MessagesResponse } from '@/types/api'

type Page = MessagesResponse
type Metadata = { key: string; scope: string; size: number; time: number; version: string }
const budget = 64 * 1024 * 1024
let database: Promise<IDBDatabase> | undefined

function openDatabase() {
    if (!database) {
        database = new Promise<IDBDatabase>((resolve, reject) => {
            const request = indexedDB.open('funfleet-history', 1)
            request.onupgradeneeded = () => {
                request.result.createObjectStore('pages')
                request.result.createObjectStore('metadata', { keyPath: 'key' })
            }
            request.onerror = request.onblocked = () => reject(new Error('History unavailable'))
            request.onsuccess = () => {
                const db = request.result
                db.onversionchange = () => { db.close(); database = undefined }
                resolve(db)
            }
        }).catch(error => { database = undefined; throw error })
    }
    return database
}

async function read(key: string): Promise<Page | undefined> {
    const db = await openDatabase()
    return new Promise((resolve, reject) => {
        const request = db.transaction('pages').objectStore('pages').get(key)
        request.onerror = () => reject(request.error)
        request.onsuccess = () => resolve(request.result)
    })
}

// Serialize accounting and eviction with writes, including across browser tabs.
// Only the small metadata records are read into memory during eviction.
async function write(scope: string, key?: string, page?: Page): Promise<void> {
    const size = page ? new Blob([JSON.stringify(page)]).size : 0
    if (size > budget) throw new Error('History page too large')
    const db = await openDatabase()
    return new Promise((resolve, reject) => {
        const tx = db.transaction(['pages', 'metadata'], 'readwrite')
        tx.oncomplete = () => resolve()
        tx.onabort = () => reject(tx.error ?? new Error('History write failed'))
        const pages = tx.objectStore('pages')
        const meta = tx.objectStore('metadata')
        const request = meta.getAll()
        request.onsuccess = () => {
            const rows: Metadata[] = request.result
            let bytes = size
            let count = 1
            for (const row of rows.sort((a, b) => b.time - a.time)) {
                const expired = row.scope === scope && (!page || row.version !== page.page.windowVersion)
                if (expired || row.key === key || bytes + row.size > budget || count >= 2048) {
                    if (!expired && row.key !== key && row.scope === scope) {
                        tx.abort()
                        return
                    }
                    meta.delete(row.key)
                    pages.delete(row.key)
                } else {
                    bytes += row.size
                    count++
                }
            }
            if (key && page) {
                pages.put(page, key)
                meta.put({ key, scope, time: Date.now(), size, version: page.page.windowVersion })
            }
        }
    })
}

export type Cursor = { beforeAt: number; beforeSeq: number }
export function previousPage({ page }: Page): Cursor | undefined {
    return page.hasMore && page.nextBeforeAt != null && page.nextBeforeSeq != null
        ? { beforeAt: page.nextBeforeAt, beforeSeq: page.nextBeforeSeq } : undefined
}

type FetchPage = (id: string, params: URLSearchParams, signal?: AbortSignal) => Promise<Page | null>

export class ConversationHistory extends EventTarget {
    private disposed = false
    private generation = new Map<string, number>()
    private pending = new Map<string, Promise<Page>>()
    private prefetching = false
    private prefetch?: ReturnType<typeof setTimeout>
    private authorized = new Map<string, { version: string; until: number }>()

    constructor(private origin: string, private fetchPage: FetchPage) {
        super()
        // Start the connection during authentication, before the first route mounts.
        if (typeof indexedDB !== 'undefined') void openDatabase().catch(() => {})
    }

    private scope(id: string) { return JSON.stringify([this.origin, id]) }

    invalidate(id: string, denied = false) {
        this.generation.set(id, (this.generation.get(id) ?? 0) + 1)
        this.authorized.delete(id)
        if (denied) this.dispatchEvent(new CustomEvent('denied', { detail: id }))
        this.dispatchEvent(new CustomEvent('invalidated', { detail: id }))
    }

    dispose() {
        this.disposed = true
        clearTimeout(this.prefetch)
        this.authorized.clear()
    }

    async clear(id: string) {
        this.invalidate(id)
        await write(this.scope(id))
    }

    async revalidate(id: string, limit: number, version: string) {
        const generation = this.generation.get(id)
        const params = new URLSearchParams({ limit: String(limit), window: version })
        const page = await this.fetchPage(id, params)
        if (generation !== this.generation.get(id)) throw new Error('Session changed')
        this.remember(id, page ? page.page.windowVersion : version)
        if (page?.page.windowVersion) void write(this.scope(id), this.key(id, limit), page).catch(() => {})
        return page
    }

    private remember(id: string, version?: string) {
        if (version) this.authorized.set(id, { version, until: Date.now() + 60_000 })
        else this.authorized.delete(id)
    }

    private key(id: string, limit: number, cursor?: Cursor) {
        return JSON.stringify([this.scope(id), limit, cursor?.beforeAt, cursor?.beforeSeq])
    }

    load(id: string, limit: number, cursor?: Cursor) {
        const generation = this.generation.get(id)
        const key = this.key(id, limit, cursor) + '/' + generation
        const pending = this.pending.get(key)
        if (pending) return pending
        const task = this.page(id, limit, cursor).then(page => {
            if (!cursor && limit === 20 && page.page.windowVersion && typeof indexedDB !== 'undefined') {
                const before = previousPage(page)
                clearTimeout(this.prefetch)
                if (before && !this.disposed) this.prefetch = setTimeout(async () => {
                    if (generation !== this.generation.get(id) || document.hidden || !navigator.onLine) return
                    if (this.prefetching) return
                    this.prefetching = true
                    try {
                        const cached = await read(this.key(id, 200, before))
                        if (cached?.page.windowVersion !== page.page.windowVersion
                            && !this.disposed && generation === this.generation.get(id)) await this.load(id, 200, before)
                    } catch {
                        // Prefetch is opportunistic. Foreground paging can retry.
                    } finally {
                        this.prefetching = false
                    }
                }, 1200)
            }
            return page
        }).finally(() => this.pending.delete(key))
        this.pending.set(key, task)
        return task
    }

    private async page(id: string, limit: number, cursor?: Cursor, signal?: AbortSignal) {
        const generation = this.generation.get(id)
        const key = this.key(id, limit, cursor)
        // A blocked or disabled browser store must never hold up opening a session.
        const cached = typeof indexedDB === 'undefined' ? undefined : await Promise.race([
            read(key).catch(() => undefined),
            new Promise<undefined>(resolve => setTimeout(resolve, 500))
        ])
        const params = new URLSearchParams({ limit: String(limit) })
        if (cursor) {
            params.set('beforeAt', String(cursor.beforeAt))
            params.set('beforeSeq', String(cursor.beforeSeq))
        }
        params.set('window', cached?.page.windowVersion ?? 'new')
        signal?.throwIfAborted()
        const result = await this.fetchPage(id, params, signal)
        signal?.throwIfAborted()
        const page = result ?? cached
        if (!page || generation !== this.generation.get(id)) throw new Error('Session changed')
        if (!cursor) this.remember(id, page.page.windowVersion)
        if (result?.page.windowVersion && typeof indexedDB !== 'undefined') {
            const saving = write(this.scope(id), key, result)
            if (signal) await saving
            else void saving.catch(() => {})
        }
        return page
    }

    // Only the dialogue may browse a previously authorized snapshot offline.
    // Each online opening and each downloaded page goes through the Hub guard.
    async *browse(id: string, mode: 'sync' | 'open' | 'search', signal: AbortSignal) {
        const generation = this.generation.get(id)
        if (typeof indexedDB === 'undefined') throw new Error('Storage unavailable')
        clearTimeout(this.prefetch)
        const sync = mode === 'sync'
        const access = this.authorized.get(id)
        const offline = (mode === 'search' && access && access.until > Date.now()) || (!navigator.onLine && !sync)
        if (offline && (!access || access.until <= Date.now())) throw new Error('Please reopen history')
        let page = offline
            ? await read(this.key(id, 20))
            : await this.page(id, 20, undefined, signal)
        const version = page?.page.windowVersion
        if (!version || (offline && version !== access?.version)) throw new Error('History unavailable')
        const visited = new Set<string>()
        while (page) {
            signal.throwIfAborted()
            if (generation !== this.generation.get(id) || page.page.windowVersion !== version
                || (offline && Date.now() >= (access?.until ?? 0))) throw new Error('History changed')
            yield page
            const cursor = previousPage(page)
            if (!cursor) {
                if (page.page.hasMore) throw new Error('Missing history cursor')
                if (sync) {
                    const params = new URLSearchParams({ limit: '20', window: version })
                    const changed = await this.fetchPage(id, params, signal)
                    if (changed || generation !== this.generation.get(id)) throw new Error('History changed')
                    this.remember(id, version)
                }
                return
            }
            const key = this.key(id, 200, cursor)
            if (visited.has(key)) throw new Error('History cursor repeated')
            visited.add(key)
            page = await read(key)
            if (page?.page.windowVersion !== version) {
                if (!sync) return
                page = await this.page(id, 200, cursor, signal)
            }
        }
    }
}
