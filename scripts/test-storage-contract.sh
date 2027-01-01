#!/bin/sh
# Run at the workspace root. Keep the upstream handler outside the working source.
set -eu
baseline=18fa0a322e53527b2d501270c01bdd8f7091fd44
routes=hapi/hub/src/web/routes
scratch=$(mktemp -d hapi/hub/storage-check.XXXXXX)
trap 'rm -rf "$scratch"' EXIT
git show "$baseline:$routes/storage.ts" > "$scratch/storage.ts"
cp "$routes/storage.test.ts" "$routes/storage.contract.test.ts" "$scratch/"
bun test "./$scratch/storage.test.ts" "./$scratch/storage.contract.test.ts"
(cd hapi &&
bun test hub/src/web/routes/storage hub/src/api/storageUsage hub/src/core/fileSize)
