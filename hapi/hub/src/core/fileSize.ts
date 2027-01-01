import { stat } from 'node:fs/promises'

/** A missing optional file is distinct from a permission or I/O failure. */
export async function fileSize(path: string, missing: 'error' | 'zero'): Promise<number> {
    try {
        return (await stat(path)).size
    } catch (error) {
        if (missing === 'zero' && error instanceof Error && 'code' in error && error.code === 'ENOENT') {
            return 0
        }
        throw error
    }
}
