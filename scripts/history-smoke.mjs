import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'

export function seedHistory(home) {
    const script = `
        import { Store } from './hub/src/store'
        const store = new Store(process.env.HAPI_HOME + '/hapi.db')
        const session = store.sessions.getOrCreateSession('history',
            { path: '/tmp', host: 'history', name: 'History fixture' }, null, 'default')
        for (let i = 1; i <= 425; i++) {
            store.messages.addMessage(session.id, {
                role: 'user', content: { type: 'text', text: 'fixture-row-' + i + '.' }
            }, undefined, null, Date.now() - 10000 + i)
        }
        console.log(session.id)
    `
    return execFileSync('bun', ['-e', script], {
        cwd: new URL('../hapi/', import.meta.url),
        env: { PATH: process.env.PATH, HOME: home, HAPI_HOME: home },
        encoding: 'utf8'
    }).trim().split('\n').at(-1)
}

export async function checkHistory(page, origin, id, tenant) {
    const endpoint = origin + '/api/sessions/' + id + '/messages'
    const tail = response => response.url().startsWith(endpoint + '?') &&
        new URL(response.url()).searchParams.get('limit') === '20'
    await page.evaluate(() => localStorage.setItem('hapi-lang', 'zh-CN'))
    const detail = origin + '/api/sessions/' + id
    // Stall only the detail request. The message page should still arrive.
    await page.addInitScript(detail => {
        const original = window.fetch.bind(window)
        window.fetch = (url, init) => {
            const href = new URL(url instanceof Request ? url.url : url, location.href)
            if (href.origin + href.pathname !== detail || sessionStorage.getItem('detail-ready')) {
                return original(url, init)
            }
            return new Promise((_, reject) => {
                init.signal.addEventListener('abort', () => reject(init.signal.reason), { once: true })
            })
        }
    }, detail)
    const first = page.waitForResponse(tail)
    await page.goto(origin + '/sessions/' + id)
    const latest = await (await first).json()
    assert.equal(latest.messages.length, 20)
    const retry = page.getByRole('button', { name: 'Retry', exact: true })
    await retry.waitFor({ timeout: 16_000 })
    await page.evaluate(() => sessionStorage.setItem('detail-ready', '1'))
    await retry.click()
    const version = latest.page.windowVersion
    assert.ok(version)
    assert.equal((await fetch(endpoint + '?window=' + version, {
        headers: { authorization: 'Bearer ' + tenant.token }
    })).status, 403)
    async function open() {
        await page.getByTitle('更多操作', { exact: true }).last().click()
        await page.getByRole('menuitem', { name: '本地历史' }).click()
    }
    await open()
    const dialog = page.getByRole('dialog', { name: '本地历史' })
    // Interleave a new version with the older pages. Never claim a mixed
    // snapshot is complete, and allow an immediate retry.
    const older = url => url.pathname.endsWith('/messages') && url.searchParams.has('beforeAt')
    await page.route(older, async route => {
        const response = await route.fetch()
        const json = await response.json()
        json.page.windowVersion = 'changed'
        await route.fulfill({ response, json })
    }, { times: 1 })
    await dialog.getByRole('button', { name: '完整同步' }).click()
    await dialog.getByText(/读取中断/).waitFor()
    await dialog.getByRole('button', { name: '完整同步' }).click()
    await dialog.getByText('425 条消息 · 快照完整').waitFor()
    const second = page.waitForResponse(tail)
    await page.reload()
    const response = await second
    const params = new URL(response.url()).searchParams
    const refreshed = await response.json()
    assert.equal(params.get('window'), version, 'Reload should validate the stored tail')
    assert.equal(refreshed.unchanged, true, 'Unexpected replacement version ' + refreshed.page?.windowVersion)
    assert.equal(refreshed.messages, undefined)
    await open()
    await dialog.getByText('425 条消息 · 快照完整').waitFor()
    await page.context().setOffline(true)
    await dialog.getByRole('searchbox').fill('fixture-row-1.')
    await dialog.getByRole('searchbox').press('Enter')
    await dialog.getByText('fixture-row-1.', { exact: true }).waitFor()
    await page.context().setOffline(false)
    await page.route(endpoint + '?*', route => route.fulfill({ status: 403, json: { error: 'denied' } }))
    await dialog.getByRole('button', { name: '完整同步' }).click()
    await dialog.getByText(/读取中断/).waitFor()
    await dialog.getByRole('searchbox').press('Enter')
    await dialog.getByText(/读取中断/).waitFor()
    assert.equal(await dialog.getByText('fixture-row-1.', { exact: true }).count(), 0)
    await dialog.getByRole('button', { name: '清除此会话缓存' }).click()
    await dialog.waitFor({ state: 'hidden' })
    await page.waitForFunction(async () => {
        const db = await new Promise(resolve => {
            const request = indexedDB.open('funfleet-history')
            request.onsuccess = () => resolve(request.result)
        })
        const count = db.transaction('pages').objectStore('pages').count()
        db.close()
        return new Promise(resolve => { count.onsuccess = () => resolve(count.result === 0) })
    })
    console.log('History smoke passed: 425 rows, denied tenant, validated reload, offline search, clear')
}
