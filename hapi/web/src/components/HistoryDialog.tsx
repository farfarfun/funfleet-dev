import { useEffect, useRef, useState } from 'react'
import { extractSearchableMessageText } from '@hapi/protocol/messages'
import type { ConversationHistory } from '@/lib/conversation-history'
import { useTranslation } from '@/lib/use-translation'
import { Button } from './ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from './ui/dialog'

type Props = { id: string; history: ConversationHistory; close: () => void }
type Hit = { id: string; text: string; at: number; user: boolean }

export function HistoryDialog({ id, history, close }: Props) {
    const zh = useTranslation().locale === 'zh-CN'
    const [query, setQuery] = useState('')
    const [hits, setHits] = useState<Hit[]>([])
    const [count, setCount] = useState(0)
    const [state, setState] = useState<'busy' | 'complete' | 'partial' | 'failed'>('busy')
    const controller = useRef<AbortController | null>(null)

    async function run(mode: 'sync' | 'open' | 'search' | 'clear') {
        controller.current?.abort()
        const task = new AbortController()
        controller.current = task
        setState('busy')
        setCount(0)
        setHits([])
        try {
            if (mode === 'clear') {
                await history.clear(id)
                close()
                return
            }
            const needle = query.trim().toLowerCase()
            const seen = new Set<string>()
            let complete = false
            const rows: Hit[] = []
            for await (const page of history.browse(id, mode, task.signal)) {
                complete = !page.page.hasMore
                for (const message of [...page.messages].reverse()) {
                    if (seen.has(message.id)) continue
                    seen.add(message.id)
                    if (rows.length >= 100) continue
                    const content = extractSearchableMessageText(message.content)
                    if (!content) continue
                    const index = content.text.toLowerCase().indexOf(needle)
                    if (index < 0) continue
                    const start = Math.max(0, index - 100)
                    rows.push({ id: message.id, at: message.createdAt, user: content.role === 'user',
                        text: (start ? '…' : '') + content.text.slice(start, start + 1200)
                            + (content.text.length > start + 1200 ? '…' : '') })
                }
                setCount(seen.size)
            }
            task.signal.throwIfAborted()
            setHits(rows)
            setState(complete ? 'complete' : 'partial')
        } catch {
            if (!task.signal.aborted) setState('failed')
        }
    }

    useEffect(() => {
        function invalidated(event: Event) {
            if ((event as CustomEvent<string>).detail !== id) return
            controller.current?.abort()
            setHits([])
            setState('failed')
        }
        history.addEventListener('invalidated', invalidated)
        void run('open')
        return () => {
            controller.current?.abort()
            history.removeEventListener('invalidated', invalidated)
        }
    }, [history, id])

    const busy = state === 'busy'
    return <Dialog open onOpenChange={open => { if (!open) close() }}>
        <DialogContent className="flex max-h-[85dvh] flex-col gap-3">
            <DialogHeader>
                <DialogTitle>{zh ? '本地历史' : 'Local history'}</DialogTitle>
                <DialogDescription>{zh
                    ? '仅保存在此浏览器，所有会话共用 64 MiB。搜索显示最新 100 条匹配摘要。'
                    : 'Stored in this browser, up to 64 MiB across sessions. Shows the latest 100 matching excerpts.'}</DialogDescription>
            </DialogHeader>
            <form className="flex gap-2" onSubmit={event => { event.preventDefault(); void run('search') }}>
                <input className="min-w-0 flex-1 rounded-lg border border-[var(--app-divider)] bg-transparent px-3"
                    type="search" placeholder={zh ? '搜索本地正文' : 'Search local text'} value={query}
                    onChange={event => setQuery(event.target.value)} />
                <Button disabled={busy} type="submit">{zh ? '搜索' : 'Search'}</Button>
            </form>
            <div role="status" className="text-sm text-[var(--app-hint)]">
                {count} {zh ? '条消息' : 'messages'} · {state === 'failed'
                    ? (zh ? '读取中断，请检查网络、权限或存储空间后重试' : 'Check access, connection or storage and retry')
                    : busy ? (zh ? '读取中…' : 'Loading…')
                    : state === 'complete' ? (zh ? '快照完整' : 'Complete snapshot') : (zh ? '部分缓存' : 'Partial snapshot')}
            </div>
            <div className="min-h-0 overflow-y-auto">
                {hits.map(hit => <div key={hit.id} className="border-t border-[var(--app-divider)] py-2 text-sm">
                    <div className="mb-1 text-xs text-[var(--app-hint)]">
                        {hit.user ? (zh ? '用户' : 'User') : (zh ? '助手' : 'Assistant')} · {new Date(hit.at).toLocaleString()}
                    </div>
                    <p className="whitespace-pre-wrap break-words">{hit.text}</p>
                </div>)}
            </div>
            <div className="flex justify-between">
                <Button variant="outline" disabled={busy} onClick={() => void run('clear')}>{zh ? '清除此会话缓存' : 'Clear local copy'}</Button>
                {busy ? <Button onClick={() => { controller.current?.abort(); setState('partial') }}>
                    {zh ? '取消' : 'Cancel'}
                </Button> : <Button onClick={() => void run('sync')}>{zh ? '完整同步' : 'Sync all'}</Button>}
            </div>
        </DialogContent>
    </Dialog>
}
