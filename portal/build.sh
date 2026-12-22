#!/usr/bin/env bash
# Run from portal/ on the isolated preview project.
set -euo pipefail
export ASTRO_TELEMETRY_DISABLED=1
python3 ../scripts/build-versioned-docs.py --output book
npm ci --no-audit --no-fund
npm run build
# Keep the original error page and all paths outside the six-page sample.
cp book/404.html dist/
node -e "require('node:fs').cpSync('book', 'dist', {recursive:true, force:false})"
printf '/*\n  X-Robots-Tag: noindex, nofollow\n' > dist/_headers
python3 check.py
