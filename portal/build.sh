#!/usr/bin/env bash
# Run from portal/ in a clean checkout. Only the production job sets DOCS_SITE.
set -euo pipefail
export ASTRO_TELEMETRY_DISABLED=1
python3 ../scripts/build-versioned-docs.py --output book
npm ci --no-audit --no-fund
npm run build
# Keep the original error page, print views, redirects and downloads.
cp book/404.html dist/
node -e "require('node:fs').cpSync('book', 'dist', {recursive:true, force:false})"
if [[ ${DOCS_SITE:-} != https://docs.fluxomni.io ]]; then
  printf '/*\n  X-Robots-Tag: noindex, nofollow\n' > dist/_headers
fi
python3 check.py
