#!/usr/bin/env bash
set -euo pipefail

: "${SELLEROS_API_HOST:?SELLEROS_API_HOST must be provided by Render}"

# Render's `fromService.property: host` value may be the service slug
# (for example, `selleros-api-kbc3`) rather than its public DNS name.  The
# frontend must always receive an absolute API origin; append Render's public
# suffix only when the value is not already a hostname.
api_host="${SELLEROS_API_HOST}"
if [[ "${api_host}" != *.* ]]; then
  api_host="${api_host}.onrender.com"
fi

release_sha="${RENDER_GIT_COMMIT:-${GIT_COMMIT_SHA:-unknown}}"
if [[ ! "${release_sha}" =~ ^[0-9a-fA-F]{7,64}$ ]]; then
  release_sha="unknown"
fi

VITE_API_BASE_URL="https://${api_host}/api/v1/" \
VITE_RELEASE_SHA="${release_sha}" \
npm run build

# This public diagnostic contains only the service name and provider commit;
# it never includes API origins, credentials or private record identifiers.
printf '{"service":"selleros-frontend","release_sha":"%s"}\n' "${release_sha}" > dist/version.json
