import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'

const Session = createContext('')
export const useFleetSession = () => useContext(Session)
const query = () => new URLSearchParams(window.location.search)

async function request(path: string, session = '', body?: object) {
    return fetch('/api/v2/' + path, {
        cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(10000),
        method: body ? 'POST' : 'GET',
        headers: {
            ...(session ? { 'X-FunFleet-Session': session } : {}),
            ...(body ? { 'Content-Type': 'application/json' } : {})
        },
        body: body ? JSON.stringify(body) : undefined
    })
}

export function FleetLogout() {
    const session = useFleetSession()
    const [failed, setFailed] = useState(false)
    if (!session) return null
    async function logout() {
        try {
            const response = await request('auth/logout', session, {})
            if (!response.ok && response.status !== 401) throw new Error()
            window.location.replace('/')
        } catch {
            setFailed(true)
        }
    }
    return <button className="w-full p-3 text-left text-[var(--app-link)]" onClick={logout}>
        {failed ? '退出失败，点击重试' : '退出登录'}
    </button>
}

export function FunFleetLogin({ children }: { children: ReactNode }) {
    const [state, setState] = useState<'loading' | 'login' | 'offline' | 'denied' | 'ready'>('loading')
    const [session, setSession] = useState('')
    const [binding, setBinding] = useState(false)
    const [code, setCode] = useState('')
    const [busy, setBusy] = useState(false)
    const [error, setError] = useState(() => {
        switch (query().get('error')) {
            case 'FORBIDDEN': return '这个 Casdoor 账号尚未绑定，请使用已绑定的账号。'
            case 'UNAVAILABLE': return '认证服务暂不可用，请稍后再试。'
            case 'AUTH_REQUIRED': return '认证未完成，请重新登录。'
            default: return ''
        }
    })
    const joining = !binding && query().get('join') === '1'
    useEffect(() => {
        let active = true
        let timer: ReturnType<typeof setTimeout>
        let validUntil = 0
        let expiry: ReturnType<typeof setTimeout>
        async function check(expected = '') {
            try {
                if (!expected) {
                    const capabilities = await request('capabilities')
                    const data = await capabilities.json()
                    if (!capabilities.ok || data.login !== 'casdoor' || data.origin !== window.location.origin) throw new Error()
                    if (!active) return
                    setBinding(data.bindingRequired === true)
                }
                const response = await request('me', expected)
                if (!active) return
                if (expected && [401, 403].includes(response.status)) return window.location.replace('/')
                if (response.status === 401) return setState('login')
                if (!response.ok) throw new Error()
                const me = await response.json()
                if (!active) return
                clearTimeout(expiry)
                if (!me.session || (expected && expected !== me.session) || !(me.expires_at > me.server_time)) {
                    return setState('login')
                }
                setSession(me.session)
                if (!me.console) return setState('denied')
                // A disconnected tab can keep reading for at most one minute.
                // HTTP denials and identity-service errors remain fail-closed.
                const grace = Math.min(60_000, (me.expires_at - me.server_time) * 1000)
                validUntil = Date.now() + grace
                expiry = setTimeout(() => { if (active) setState('offline') }, grace)
                setState('ready')
                timer = setTimeout(() => check(me.session), Math.min(15000, (me.expires_at - me.server_time) * 1000))
            } catch {
                if (!active) return
                if (expected && !navigator.onLine && Date.now() < validUntil) {
                    timer = setTimeout(() => check(expected), 3000)
                    return
                }
                clearTimeout(expiry)
                setState('offline')
            }
        }
        void check()
        return () => { active = false; clearTimeout(timer); clearTimeout(expiry) }
    }, [])

    async function signIn() {
        if (busy) return
        if ((binding || joining) && !code.trim()) return setError(binding ? '请输入一次性绑定码。' : '请输入邀请码。')
        setBusy(true)
        try {
            const response = await request('auth/oidc/start', '', binding ? { bootstrap: code.trim() } : joining ? { invite: code.trim() } : {})
            if (!response.ok) {
                setError(response.status === 403 ? '绑定码或邀请码无效，请刷新后重试。' : '暂时无法登录，请稍后再试。')
                setBusy(false)
                return
            }
            const url = new URL((await response.json()).url)
            const local = location.hostname === '127.0.0.1' && url.hostname === '127.0.0.1' && url.protocol === 'http:'
            if (url.username || url.password || (url.protocol !== 'https:' && !local)) throw new Error()
            setCode('')
            window.location.assign(url.href)
        } catch {
            setError('无法连接认证服务，请稍后重试。')
            setBusy(false)
        }
    }

    return <Session.Provider value={session}>
        {state === 'ready' ? children : <main className="flex h-full items-center justify-center p-6">
            <form className="flex w-full max-w-sm flex-col gap-4 text-center" onSubmit={event => {
                event.preventDefault()
                if (state === 'login') void signIn()
            }}>
                <h1 className="text-2xl font-semibold tracking-tight">FunFleet</h1>
                {state === 'loading' && <p>正在检查登录状态…</p>}
                {state === 'offline' && <><p>身份服务不可用或站点地址不匹配。</p>
                    <Button type="button" onClick={() => window.location.reload()}>重新连接</Button></>}
                {state === 'denied' && <><p>此账号没有控制台权限。</p><FleetLogout /></>}
                {state === 'login' && <>
                    <p className="text-sm text-[var(--app-hint)]">{binding ? '首次登录需要绑定现有的 FunFleet 账号' : joining ? '使用邀请码加入团队' : '登录后继续使用你的工作区'}</p>
                    {(binding || joining) && <input type="password" autoComplete="off" disabled={busy}
                        className="rounded-xl border border-[var(--app-divider)] bg-transparent p-3"
                        placeholder={binding ? '一次性绑定码' : '邀请码'} value={code} onChange={event => setCode(event.target.value)} />}
                    <Button type="submit" disabled={busy}>{busy ? '正在跳转…' : '使用 Casdoor 登录'}</Button>
                    {error && <p role="alert" className="text-sm text-red-500">{error}</p>}
                </>}
            </form>
        </main>}
    </Session.Provider>
}
