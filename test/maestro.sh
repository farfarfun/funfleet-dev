#!/usr/bin/env bash
set -euo pipefail
curl -fsSL --retry 3 https://github.com/mobile-dev-inc/Maestro/releases/download/cli-2.14.0/maestro.zip -o "$RUNNER_TEMP/maestro.zip"
echo "8ec4d45b57d8fe1cabac5063fba93fe8badd1b0768a01918be2c192b28b96500  $RUNNER_TEMP/maestro.zip" | shasum -a 256 -c -
unzip -q "$RUNNER_TEMP/maestro.zip" -d "$RUNNER_TEMP"
export MAESTRO_CLI_NO_ANALYTICS=1
