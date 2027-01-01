// Run from the workspace root with Bun and full Git history.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createRequire } from 'node:module'

const git = (...args) => execFileSync('git', args, { encoding: 'utf8' })
const baseline = '18fa0a322e53527b2d501270c01bdd8f7091fd44'
assert.equal(git('rev-parse', baseline + ':hapi').trim(), '360b40b660b2e6c02024636e3ba5e0cbf0181f25')

const modules = {
    'hub/src/api/funfleet.ts': ['zod'],
    'hub/src/web/routes/funfleet.ts': ['hono', 'hono/body-limit', 'jose', '../../api/funfleet', '../../config/ownerId', '../middleware/auth'],
    'hub/src/web/routes/storage.ts': ['hono', '../../api/storageUsage', '../middleware/auth'],
    'hub/src/api/storageUsage.ts': ['@hapi/protocol/apiTypes', '../core/fileSize'],
    'hub/src/core/fileSize.ts': ['node:fs/promises'],
}
const allowed = new Set([
    ...Object.keys(modules),
    'hub/src/store/messageStore.ts',
    'hub/src/sync/syncEngine.ts',
    'hub/src/web/routes/messages.ts',
    'hub/src/web/routes/history.test.ts',
    'shared/src/apiTypes.ts',
    'web/src/components/HistoryDialog.tsx',
    'web/src/components/SessionActionMenu.tsx',
    'web/src/components/SessionHeader.tsx',
    'web/src/hooks/queries/useMessages.test.tsx',
    'web/src/hooks/queries/useMessages.ts',
    'web/src/hooks/queries/useSession.ts',
    'web/src/lib/conversation-history.ts',
    'web/src/lib/message-window-store.test.ts',
    'web/src/lib/message-window-store.ts',
    'web/src/router.tsx',
    'hub/src/socket/server.ts',
    'hub/src/web/server.ts',
    'hub/src/web/middleware/auth.ts',
    'hub/src/web/routes/auth.ts',
    'hub/src/web/routes/bind.ts',
    'hub/src/web/routes/passkey.ts',
    'hub/src/web/routes/events.ts',
    'web/src/App.tsx',
    'web/src/api/client.ts',
    'web/src/components/FunFleetLogin.tsx',
    'web/src/components/settings/SettingsNav.tsx',
    'web/src/hooks/useAuth.ts',
    'web/src/hooks/useAuthSource.ts',
    'web/src/routes/settings/general.tsx',
    'hub/src/api/storageUsage.test.ts',
    'hub/src/core/fileSize.test.ts',
    'hub/src/web/routes/storage.contract.test.ts',
    'cli/src/opencode/utils/opencodeBackend.test.ts',
    'cli/src/runner/run.intentionalStop.test.ts',
].map(path => 'hapi/' + path))
const changed = git('diff', '--no-renames', '--name-only', '-z', baseline, '--', 'hapi/')
    + git('ls-files', '-z', '--others', '--exclude-standard', '--', 'hapi/')
for (const path of changed.split('\0').filter(Boolean)) {
    assert(allowed.has(path), 'Outside reviewed migration scope: ' + path)
}
assert.equal(git('diff', '--no-renames', '--name-only', '--diff-filter=DT', baseline, '--', 'hapi/'), '')
const ts = createRequire(new URL('../hapi/hub/package.json', import.meta.url))('typescript')
for (const [path, dependencies] of Object.entries(modules)) {
    const source = ts.createSourceFile(path, await Bun.file('hapi/' + path).text(), ts.ScriptTarget.Latest)
    const imports = []
    function visit(node) {
        if (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) {
            if (node.moduleSpecifier) imports.push(node.moduleSpecifier.text)
        }
        if (ts.isCallExpression(node)) {
            assert(node.expression.kind !== ts.SyntaxKind.ImportKeyword && node.expression.getText(source) !== 'require',
                'Unexpected runtime import in ' + path)
        }
        ts.forEachChild(node, visit)
    }
    visit(source)
    assert.deepEqual(imports.sort(), dependencies.sort(), path)
}
console.log('Pinned HAPI tree, migration scope and storage/login dependencies checked')
