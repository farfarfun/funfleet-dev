import type { SqliteStorageUsageResponse } from '@hapi/protocol/apiTypes'
import { fileSize } from '../core/fileSize'

type StorageResult =
    | { status: 200, body: SqliteStorageUsageResponse }
    | { status: 403 | 500, body: { error: string } }

export async function storageUsage(
    namespace: string,
    dbPath: string,
    measure: typeof fileSize = fileSize,
): Promise<StorageResult> {
    if (namespace !== 'default') {
        return { status: 403, body: { error: 'Storage usage is only available to the hub owner' } }
    }

    try {
        const [databaseBytes, walBytes, shmBytes] = await Promise.all([
            measure(dbPath, 'error'),
            measure(dbPath + '-wal', 'zero'),
            measure(dbPath + '-shm', 'zero'),
        ])
        return {
            status: 200,
            body: {
                path: dbPath,
                databaseBytes,
                walBytes,
                shmBytes,
                totalBytes: databaseBytes + walBytes + shmBytes,
            },
        }
    } catch (error) {
        return {
            status: 500,
            body: { error: error instanceof Error ? error.message : 'Failed to read SQLite storage usage' },
        }
    }
}
