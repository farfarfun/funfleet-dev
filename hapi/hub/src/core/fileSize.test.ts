import { expect, it } from 'bun:test'
import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileSize } from './fileSize'

it('measures bytes and only tolerates ENOENT when requested', async () => {
    const dir = await mkdtemp(join(tmpdir(), 'file-size-'))
    try {
        const path = join(dir, 'example')
        expect(await fileSize(path, 'zero')).toBe(0)
        await expect(fileSize(path, 'error')).rejects.toMatchObject({ code: 'ENOENT' })
        await writeFile(path, '文')
        expect(await fileSize(path, 'error')).toBe(3)
        await expect(fileSize(join(path, 'invalid'), 'zero')).rejects.toThrow()
    } finally {
        await rm(dir, { recursive: true, force: true })
    }
})
