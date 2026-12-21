#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "$(uname -sm)" in
  'Linux x86_64') arch=amd64 ;;
  'Linux aarch64') arch=arm64 ;;
  *) echo "Unsupported build host" >&2; exit 1 ;;
esac
uv sync --locked --group build
version=$(.venv/bin/fluxomnictl --version | cut -d' ' -f2)
name="fluxomnictl-v$version-linux-$arch"
.venv/bin/pyinstaller --noconfirm --clean --onefile --specpath build --name "$name" \
  --collect-data botocore --collect-data boto3 --hidden-import cli_main scripts/cli_main.py
test "$(dist/"$name" --version)" = "fluxomnictl $version"
dist/"$name" completion bash | bash -n
