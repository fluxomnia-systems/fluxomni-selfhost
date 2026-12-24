#!/usr/bin/env bash
# Type check the Python helpers and their tests with ty, using the test requirements.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
installer=(scripts/external-nodes.py tests/test_external_nodes.py scripts/capacity-upgrade.py tests/test_capacity_upgrade.py scripts/node-credentials.py tests/test_node_credentials.py)
cli=(scripts/fluxomnictl.py scripts/cli_*.py tests/test_fluxomnictl.py tests/test_cli_release.py)
case "${1:-all}" in
  cli) set -- "${cli[@]}" ;;
  installer) set -- "${installer[@]}" ;;
  all) set -- "${installer[@]}" "${cli[@]}" ;;
  *) exit 2 ;;
esac
exec uv run --no-project --with-requirements scripts/requirements-test.txt --with ty sh -c '
  site="$(python -c "import os, pytest; print(os.path.dirname(os.path.dirname(pytest.__file__)))")"
  exec ty check --extra-search-path scripts --extra-search-path "$site" "$@"
' sh "$@"
