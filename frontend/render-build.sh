#!/usr/bin/env bash
set -euo pipefail

: "${SELLEROS_API_HOST:?SELLEROS_API_HOST must be provided by Render}"
VITE_API_BASE_URL="https://${SELLEROS_API_HOST}/api/v1/" npm run build
