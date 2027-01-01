#!/usr/bin/env bash
# Fluxomni release launcher. Keep installer code and assets on the same ref.
set -euo pipefail

arguments=()
target="${FLUXOMNI_INSTALL_TARGET:-full}"
external_nodes=""
gpu=""
observability=""
capacity_upgrade=0
admin_input=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --admin-password-stdin|--admin-password-file)
      [ -z "$admin_input" ] || { echo 'Error: choose one password source.' >&2; exit 1; }
      if [ "$1" = --admin-password-stdin ]; then
        [ -n "${BASH_SOURCE[0]:-}" ] || { echo 'Error: download install.sh before using password stdin.' >&2; exit 1; }
        admin_input=stdin
        exec 9<&0 </dev/null
      else
        [[ "${2:-}" = /* ]] || { echo 'Error: supply an absolute private file path.' >&2; exit 1; }
        admin_input="$2"
      fi
      arguments+=("$1")
      if [ "$admin_input" != stdin ]; then arguments+=("$2"); shift; fi
      shift
      continue
      ;;
    full|media-node) target="$1" ;;
    --install-target)
      [ "$#" -ge 2 ] || { echo 'Error: --install-target requires a value.' >&2; exit 1; }
      target="$2"
      arguments+=("$1")
      shift
      ;;
    --capacity-upgrade) capacity_upgrade=1 ;;
    --external-nodes)
      # The launcher owns this option. Release installers do not know it.
      case "${2:-}" in on|off) external_nodes="$2" ;; *) echo 'Error: --external-nodes requires on or off.' >&2; exit 1 ;; esac
      shift 2
      continue
      ;;
    --observability)
      case "${2:-}" in on|off) observability="$2" ;; *) echo 'Error: --observability requires on or off.' >&2; exit 1 ;; esac
      shift 2
      continue
      ;;
    --gpu)
      case "${2:-}" in on|off) gpu="$2" ;; *) echo 'Error: --gpu requires on or off.' >&2; exit 1 ;; esac
      shift 2
      continue
      ;;
    --help|-h)
      cat <<'USAGE'
Usage:
  install.sh [full|media-node]
  install.sh full [--admin-password-file /private/file | --admin-password-stdin]
    For supported new installations only. Use stdin with a downloaded script.
  install.sh --install-target <full|media-node>
  install.sh full --capacity-upgrade initial --confirm-execution-stopped
  install.sh full --capacity-upgrade drained
  install.sh media-node --capacity-upgrade node --confirm-control-plane-ready
  install.sh full --external-nodes <on|off>
  install.sh <full|media-node> --gpu <on|off>
  install.sh <full|media-node> --observability <on|off>

Private storage metrics:
  - Off by default. Enable local storage metrics at http://127.0.0.1:9817/metrics.
  - Upgrades keep the current setting unless you explicitly change it.
  - Existing installs change only the monitoring project.

Defaults:
  - No argument installs the full single-host stack.
  - The launcher accepts FLUXOMNI_INSTALL_MODE=server or personal.
  - Unattended setup uses server for root and personal for a regular user.
  - media-node installs a standalone remote media node.
  - The control port 50052 listens on localhost only.

External media nodes:
  - --external-nodes on opens the control port, so nodes on other machines can join.
  - It works for a new install and for an existing one. An existing install
    keeps its version. Stop all routes first: the control plane restarts.

GPU encoding:
  - --gpu on lets the media node encode vertical outputs on an NVIDIA GPU.
  - Install the NVIDIA driver and the NVIDIA Container Toolkit first.
  - For an existing install add it to the upgrade command.

Node forwarding port:
  - FLUXOMNI_MEDIA_NODE_FORWARDING_PORT=<port> opens one TCP port that receives
    routes from other media nodes. It is closed by default; "off" closes it.

Existing installs:
  - Updating needs one --capacity-upgrade mode (see the capacity upgrade guide).
  - Check preparation host requirements with: fluxomnictl preparation check
    (run "install.sh tools" first when the command is missing).
  - Changing preparation budgets on an existing install still needs that mode.
  - A new install turns preparation limits on when the host can enforce them.
USAGE
      exit 0
      ;;
  esac
  arguments+=("$1")
  shift
done
if [ -n "$admin_input" ]; then
  [ "$target" = full ] && [ "$capacity_upgrade" = 0 ] && [ -z "$external_nodes" ] ||
    { echo 'Error: password input needs a new full install.' >&2; exit 1; }
fi
case "$target" in full|media-node) ;; *) echo 'Error: unsupported install target.' >&2; exit 1 ;; esac
if [ -n "$external_nodes" ]; then
  [ "$target" = full ] || { echo 'Error: --external-nodes belongs to the full install, not to a media node.' >&2; exit 1; }
  [ "$capacity_upgrade" = 0 ] || { echo 'Error: run --external-nodes and --capacity-upgrade as separate commands.' >&2; exit 1; }
fi

if [ -n "$gpu" ]; then
  [ -z "$external_nodes" ] || { echo 'Error: run --gpu and --external-nodes as separate commands.' >&2; exit 1; }
  export FLUXOMNI_MEDIA_NODE_GPU="$gpu"
fi

home_dir="${HOME:-}"
if [ -z "$home_dir" ]; then
  home_dir=$(getent passwd "$(id -u)" 2>/dev/null | cut -d: -f6 || true)
  if [ -z "$home_dir" ] && [ "$(id -u)" -eq 0 ]; then home_dir=/root; fi
  home_dir="${home_dir:-/tmp}"
fi
repo="${FLUXOMNI_SELFHOST_REPO:-fluxomnia-systems/fluxomni-selfhost}"
raw_root="https://raw.githubusercontent.com/$repo"
temporary=$(mktemp -d)
trap 'rm -rf "$temporary"' EXIT

# "tools" installs fluxomnictl and the doctor.sh wrapper for existing installs.
# It never pulls images, restarts services, or touches capacity state.
install_tools() {
  local tool_root bin_dir dir found=() checked=()
  tool_root="${FLUXOMNI_REPO_RAW:-$raw_root/main}"
  if [ -n "${FLUXOMNI_DIR:-}" ]; then
    checked=("$FLUXOMNI_DIR")
  else
    checked=("$home_dir/fluxomni" "$home_dir/fluxomni-media-node" /opt/fluxomni /opt/fluxomni-media-node)
  fi
  for dir in "${checked[@]}"; do
    if [ -f "$dir/.env" ] && [ -f "$dir/docker-compose.yml" ]; then found+=("$dir"); fi
  done
  if [ "${#found[@]}" -eq 0 ]; then
    echo "Error: no existing install found. Checked: ${checked[*]}. Set FLUXOMNI_DIR to the install folder." >&2
    return 1
  fi
  command -v python3 >/dev/null 2>&1 || { echo 'Error: python3 is required for fluxomnictl.' >&2; return 1; }
  case "$tool_root" in
    https://*) ;;
    *) [ -n "${FLUXOMNI_REPO_RAW:-}" ] || { echo 'Error: tools needs an https download source.' >&2; return 1; } ;;
  esac
  curl -fsSL "$tool_root/scripts/cli_release.py" -o "$temporary/cli_release.py" || { echo 'Error: cannot download fluxomnictl installer. No files were changed.' >&2; return 1; }
  curl -fsSL "$tool_root/cli/stable" -o "$temporary/stable" || { echo 'Error: cannot download the CLI version.' >&2; return 1; }
  curl -fsSL "$tool_root/doctor.sh" -o "$temporary/doctor.sh" || { echo 'Error: cannot download doctor.sh. No files were changed.' >&2; return 1; }
  bash -n "$temporary/doctor.sh" || return 1
  if [ "$(id -u)" -eq 0 ]; then bin_dir=/usr/local/bin; else bin_dir="$home_dir/.local/bin"; fi
  bin_dir="${FLUXOMNI_CTL_BIN_DIR:-$bin_dir}"
  if [ -L "$bin_dir" ] || [ -L "$bin_dir/fluxomnictl" ]; then
    echo "Error: $bin_dir or its fluxomnictl is a symlink. No files were changed." >&2
    return 1
  fi
  python3 -I "$temporary/cli_release.py" "$bin_dir/fluxomnictl" "$temporary/stable" "${found[@]}" || return 1
  for dir in "${found[@]}"; do
    install -m 0755 "$temporary/doctor.sh" "$dir/doctor.sh" || { echo "Error: cannot update $dir/doctor.sh. fluxomnictl is installed; rerun after fixing permissions." >&2; return 1; }
    echo "Updated $dir/doctor.sh"
  done
  case ":$PATH:" in *":$bin_dir:"*) ;; *) echo "Warning: $bin_dir is not on PATH. Add it to PATH, or run $bin_dir/fluxomnictl directly." >&2 ;; esac
}

if [ "${arguments[0]:-}" = tools ]; then
  [ -z "$observability" ] || { echo "Error: tools cannot configure monitoring." >&2; exit 1; }
  [ "${#arguments[@]}" -eq 1 ] || { echo 'Error: "tools" takes no other arguments.' >&2; exit 1; }
  install_tools || exit 1
  exit 0
fi

fail() { echo "Error: $*" >&2; exit 1; }

# A piped installer reads its program from stdin. Ask on the terminal only.
choose_mode() {
  if [ -t 2 ] && { exec 3<>/dev/tty; } 2>/dev/null; then
    printf 'Install mode (server or personal): ' >&3
    IFS= read -r mode <&3 || fail 'No install mode selected.'
    exec 3>&-
  elif [ "$(id -u)" -eq 0 ]; then
    mode=server
  else
    mode=personal
  fi
}

mode=${FLUXOMNI_INSTALL_MODE:-}
case "$mode" in ''|server|personal) ;; *) fail 'FLUXOMNI_INSTALL_MODE must be server or personal.' ;; esac
folder=fluxomni
if [ "$target" = media-node ]; then folder=fluxomni-media-node; fi
personal_dir="$home_dir/$folder"
server_dir="/opt/$folder"
install_dir=${FLUXOMNI_DIR:-}
if [ -z "$install_dir" ]; then
  for candidate in "$personal_dir" "$server_dir"; do
    if [ -f "$candidate/.env" ] || [ -f "$candidate/.install-mode" ]; then
      if [ -n "$install_dir" ] && [ "$install_dir" != "$candidate" ]; then
        fail 'Multiple installations found. Set FLUXOMNI_DIR.'
      fi
      install_dir=$candidate
    fi
  done
fi

if [ -n "$install_dir" ] && [ -f "$install_dir/.install-mode" ]; then
  saved=$(cat "$install_dir/.install-mode")
  case "$saved" in server|personal) ;; *) fail 'Invalid saved installation mode.' ;; esac
  [ -z "$mode" ] || [ "$mode" = "$saved" ] || fail 'Changing installation mode requires migration.'
  mode=$saved
elif [ -n "$install_dir" ] && [ -f "$install_dir/.env" ]; then
  # Older installs retain their original location and ownership.
  [ -z "$mode" ] || fail 'Existing installation has no saved mode. Migrate before setting one.'
else
  if [ -z "$mode" ]; then choose_mode; fi
fi
case "$mode" in
  server)
    [ "$(id -u)" -eq 0 ] || fail 'Run server provisioning as root.'
    install_dir=${install_dir:-$server_dir}
    ;;
  personal)
    [ "$(id -u)" -ne 0 ] || fail 'Run personal setup as your regular user.'
    install_dir=${install_dir:-$personal_dir}
    ;;
  '') [ -n "$install_dir" ] && [ -f "$install_dir/.env" ] || fail 'No install mode selected.' ;;
  *) fail 'Choose server or personal.' ;;
esac

# The launcher owns this optional bundle. Never mix collector assets from
# different revisions or change the application's release to enable it.
prepare_observability() {
  local source="${FLUXOMNI_REPO_RAW:-$raw_root/main}" file
  local files=(run.py collector.py compose.yaml full.yaml media-node.yaml nginx.conf)
  local digest bundle_sha256=b5b19e43a2e02c72dc5491469d6e4fdf3efa30d9479a228a6824e1cc93334086
  [[ "$source" == https://* ]] || fail 'Observability needs an HTTPS asset source.'
  for file in "${files[@]}"; do
    curl -q -fsSL --proto '=https' --connect-timeout 10 --max-time 60 "$source/observability/$file" -o "$temporary/$file" ||
      fail "Cannot download observability/$file."
  done
  digest=$(cd "$temporary" && sha256sum "${files[@]}" | sha256sum)
  [ "${digest%% *}" = "$bundle_sha256" ] || fail 'Collector assets do not match this launcher.'
}

# Off must work with a saved launcher even when main has moved or is offline.
# Never execute Python from the installation or use the app's environment for down.
stop_observability() {
  (cd "$install_dir" && python3 -I - "$target" "$@" <<'PY'
import fcntl, hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

def require(ok):
    if not ok:
        sys.exit("Cannot verify the installed monitoring project. No services stopped.")

def owned(path):
    info = path.lstat()
    return info.st_uid == os.geteuid() and not (info.st_mode & 0o022) and not path.is_symlink()

fcntl.flock(os.open(".", os.O_DIRECTORY), fcntl.LOCK_EX | fcntl.LOCK_NB)
state = Path(".observability")
active = state / "active.json"
require(owned(state) and not state.stat().st_mode & 0o077 and owned(active))
record = json.loads(active.read_bytes())
target = sys.argv[1]
values = record["values"]
require(values["INSTALL_TARGET"] == target and re.fullmatch(r"tmp[a-z0-9_]+", record["revision"]))
revision = state / record["revision"]
require(owned(revision) and revision.is_dir())
files = [revision / name for name in ("compose.yaml", "full.yaml", "media-node.yaml")]
require(all(owned(file) and file.is_file() for file in files))
require(hashlib.sha256(b"".join(hashlib.sha256(f.read_bytes()).digest() for f in files)).hexdigest() ==
        record.get("compose_sha256"))
require(set(values) <= {"INSTALL_TARGET", "COLLECTOR_USER", "HLS_DIR", "DVR_DIR",
                        "CACHE_DIR", "CACHE_VOLUME", "RELAY_DIR"})
docker = [*sys.argv[2:], "docker"]
require(not os.getenv("DOCKER_HOST"))
endpoint = subprocess.check_output([*docker, "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"])
require(endpoint.startswith(b"unix://"))
config = json.loads(subprocess.check_output([*docker, "compose", "config", "--format", "json"]))
project = config["name"] + "-observability"
require(record["project"] == project and ("control-plane" in config["services"]) == (target == "full"))
env = {k: v for k, v in os.environ.items() if not k.startswith("COMPOSE_")}
if docker[0] == "sudo":
    docker.insert(1, "--preserve-env=" + ",".join(values))
subprocess.run([*docker, "compose", "--env-file", "/dev/null", "-p", project,
                "-f", str(files[0]), "-f", str(revision / (target + ".yaml")),
                "--profile", "observability", "down"], env={**env, **values}, check=True)
active.unlink()
shutil.rmtree(revision, ignore_errors=True)
PY
  )
}

configure_observability() {
  local privilege=()
  local options=("$observability" --target "$target")
  command -v python3 >/dev/null || fail 'Observability requires python3.'
  [ -z "${DOCKER_HOST:-}" ] && [[ "$(docker context inspect --format '{{.Endpoints.docker.Host}}')" == unix://* ]] ||
    fail 'Observability requires the local Docker daemon.'
  if ! docker info >/dev/null 2>&1; then
    command -v sudo >/dev/null && [[ "$(sudo docker context inspect --format '{{.Endpoints.docker.Host}}')" == unix://* ]] &&
      sudo docker info >/dev/null 2>&1 || fail 'Cannot access local Docker.'
    options+=(--sudo)
    privilege+=(sudo)
  fi
  if [ "$observability" = off ]; then
    stop_observability "${privilege[@]}"
    return
  fi
  (cd "$install_dir" && python3 -I "$temporary/run.py" "${options[@]}")
}

if [ -n "$observability" ]; then
  [ -z "$external_nodes" ] || fail 'Change external nodes separately from monitoring.'
  if [ -f "$install_dir/.env" ] && [ "$capacity_upgrade" = 0 ] &&
    { [ ! -e "$install_dir/.install-pending" ] || [ "$observability" = off ]; }; then
    [ -z "$gpu$admin_input" ] || fail 'Change observability separately on existing installs.'
    case "${arguments[*]-}" in ""|"$target"|"--install-target $target") ;; *) fail 'Unexpected observability arguments.' ;; esac
    [ -f "$install_dir/docker-compose.yml" ] || fail 'Missing installed Compose project.'
    if [ "$observability" = off ] && [ ! -e "$install_dir/.observability/active.json" ]; then exit 0; fi
    if [ "$observability" = on ]; then prepare_observability; fi
    configure_observability
    exit 0
  fi
elif [ -z "$external_nodes" ] && [ -f "$install_dir/.observability/active.json" ]; then
  observability=on
fi
if [ "$observability" = on ]; then
  prepare_observability
elif [ ! -f "$install_dir/.observability/active.json" ]; then
  observability=""
fi

# Change only the control port of an existing install. The version stays the same.
# @lat: [[installation#External media nodes]]
change_external_nodes() {
  local source="${FLUXOMNI_REPO_RAW:-$raw_root/${FLUXOMNI_SELFHOST_REF:-main}}" file
  local -a docker_command=(docker)
  command -v python3 >/dev/null 2>&1 || fail 'python3 is required.'
  command -v openssl >/dev/null 2>&1 || fail 'openssl is required.'
  if ! docker info >/dev/null 2>&1; then
    # A personal install can need sudo for Docker, same as in the runtime installer.
    command -v sudo >/dev/null 2>&1 && sudo docker info >/dev/null 2>&1 || fail 'Docker is not running or this user cannot use it.'
    docker_command=(sudo docker)
  fi
  for file in external-nodes.py capacity-upgrade.py; do
    curl -fsSL "$source/scripts/$file" -o "$temporary/$file" || fail "cannot download $file. No files were changed."
  done
  (cd "$install_dir" && python3 -I "$temporary/external-nodes.py" "$external_nodes" --capacity-helper "$temporary/capacity-upgrade.py" --docker "${docker_command[@]}")
}

if [ -n "$external_nodes" ]; then
  if [ -f "$install_dir/.env" ] && [ ! -e "$install_dir/.install-pending" ]; then
    change_external_nodes || exit 1
    exit 0
  fi
  # A new install saves this setting. The certificate is created for FLUXOMNI_PUBLIC_HOST.
  control_port="${FLUXOMNI_CONTROL_PLANE_RPC_PORT:-50052}"
  control_port="${control_port##*:}"
  if [ "$external_nodes" = on ]; then
    case "${FLUXOMNI_PUBLIC_HOST:-}" in
      127.0.0.1|localhost|::1) fail 'Set FLUXOMNI_PUBLIC_HOST to an address the nodes can reach.' ;;
    esac
    export FLUXOMNI_CONTROL_PLANE_RPC_PORT="0.0.0.0:$control_port"
    echo "External media nodes are on. Allow TCP port $control_port in your firewall for your nodes."
  else
    export FLUXOMNI_CONTROL_PLANE_RPC_PORT="127.0.0.1:$control_port"
  fi
fi

prepare_server() {
  local path entry uid gid shell comment home login
  # Never let the service account edit the files used by root to run Compose.
  [[ "$install_dir" = /* && "$install_dir" != / ]] || fail 'Use an absolute server directory.'
  [[ "/$install_dir/" != */../* && "/$install_dir/" != */./* ]] || fail 'Use a canonical server path.'
  path=$install_dir
  while [ "$path" != / ]; do
    [ ! -L "$path" ] || fail "Server path contains a symlink: $path"
    if [ -e "$path" ]; then
      [ -d "$path" ] && [ "$(stat -c %u "$path")" = 0 ] &&
        (( (8#$(stat -c %a "$path") & 0022) == 0 )) || fail "Use a root-owned server path without group or public write access: $path"
    fi
    path=$(dirname "$path")
  done
  [ ! -L "$install_dir/.install-mode" ] && [ ! -L "$install_dir/.env" ] || fail 'Server configuration cannot be a symlink.'
  if [ "${1:-}" != migrate ] && [ ! -f "$install_dir/.install-mode" ] && [ -d "$install_dir" ]; then
    if [ -n "$(ls -A "$install_dir")" ]; then
      [ "$target" = full ] || fail "Use an empty directory for a fresh server."
      # configure-s3 may stage exactly one private file before provisioning.
      python3 - "$install_dir" <<'PYTHON' || fail 'Use an empty directory or a private configure-s3 setup for a fresh server.'
import os, stat, sys
from pathlib import Path
root = Path(sys.argv[1])
storage = root / "object-storage"
config = storage / "external.env"
if list(root.iterdir()) != [storage]:
    sys.exit(1)
info = storage.lstat()
if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077 or list(storage.iterdir()) != [config]:
    sys.exit(1)
info = config.lstat()
if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077 or info.st_nlink != 1:
    sys.exit(1)
PYTHON
    fi
  fi
  command -v getent >/dev/null || fail 'Server mode needs getent.'
  shell=$(command -v nologin) || fail 'Server mode needs nologin.'
  if ! entry=$(getent passwd fluxomni); then
    [ ! -f "$install_dir/.install-mode" ] || fail 'Restore the missing fluxomni account before upgrading.'
    useradd --system --user-group --no-create-home --home-dir /nonexistent \
      --shell "$shell" --comment 'Fluxomni service' fluxomni
    entry=$(getent passwd fluxomni)
  fi
  IFS=: read -r _ _ uid gid comment home login <<< "$entry"
  [[ "$uid" =~ ^[1-9][0-9]*$ && "$gid" =~ ^[1-9][0-9]*$ &&
     "$comment" = 'Fluxomni service' && "$home" = /nonexistent &&
     "$login" = "$shell" && "$(id -Gn fluxomni)" = fluxomni ]] ||
    fail 'The existing fluxomni account does not match the dedicated service account.'
  if [ "${1:-}" != migrate ] && [ ! -f "$install_dir/.install-mode" ]; then
    install -d -m 0710 -o root -g fluxomni "$install_dir"
    install -d -m 0700 -o fluxomni -g fluxomni "$install_dir/data" "$install_dir/data/"{videos,dvr,srs-http}
    printf '%s\n' server > "$install_dir/.install-mode"
  fi
}

saved_version=""
if [ -f "$install_dir/.env" ]; then
  saved_version=$(grep '^FLUXOMNI_VERSION=' "$install_dir/.env" | tail -n1 | cut -d= -f2- || true)
fi
version="${FLUXOMNI_VERSION:-${saved_version:-latest}}"

load_version_map() {
  curl -fsSL "$raw_root/main/scripts/generated-version-map.sh" -o "$temporary/version-map.sh" || {
    echo 'Error: cannot resolve the stable installer release.' >&2; return 1;
  }
  bash -n "$temporary/version-map.sh"
  # shellcheck source=/dev/null
  source "$temporary/version-map.sh"
}

ref="${FLUXOMNI_SELFHOST_REF:-}"
if [ -n "${FLUXOMNI_REPO_RAW:-}" ]; then
  asset_root="$FLUXOMNI_REPO_RAW"
else
  load_version_map
  if [ -z "$ref" ]; then
    case "$version" in
      latest)
        ref=$(generated_latest_public_release)
        [[ "$ref" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo 'Error: invalid stable release ref.' >&2; exit 1; }
        ;;
      edge|main) ref=main ;;
      *) ref="v${version#v}" ;;
    esac
  fi
  if [ -z "${FLUXOMNI_SELFHOST_REF:-}" ]; then ref=$(generated_installer_bundle_ref "$ref"); fi
  asset_root="$raw_root/$ref"
fi

# The release map declares historical installers. Unknown and development refs
# must provide the current implementation; missing files never fall back to main.
installer_path=scripts/install-runtime.sh
if [ -n "$ref" ] && [ -z "${FLUXOMNI_REPO_RAW:-}" ]; then installer_path=$(generated_installer_path "$ref"); fi
status=$(curl -sSL --write-out '%{http_code}' "$asset_root/$installer_path" -o "$temporary/install.sh")
if [ "$status" = 404 ] && [ "$installer_path" = install.sh ] && [ -z "${FLUXOMNI_SELFHOST_REF:-}" ]; then
  alias_ref=$(generated_public_release_alias "$ref" || true)
  if [ -n "$alias_ref" ] && [ "$alias_ref" != "$ref" ]; then
    ref="$alias_ref"
    version="$alias_ref"
    asset_root="$raw_root/$ref"
    installer_path=$(generated_installer_path "$ref")
    status=$(curl -sSL --write-out '%{http_code}' "$asset_root/$installer_path" -o "$temporary/install.sh")
  fi
fi
if [ "$status" != 200 ] || grep -q '^# Fluxomni release launcher\.' "$temporary/install.sh"; then
  echo "Error: matching installer is not published at $asset_root. No installation files were changed." >&2
  exit 1
fi
if [ "$installer_path" = install.sh ] && { [ -n "${FLUXOMNI_ENROLLMENT_CODE:-}${FLUXOMNI_ENROLLMENT_URL:-}${FLUXOMNI_CREDENTIAL_MODE:-}" ] || [ -f "$install_dir/node-secrets/credential" ]; }; then
  echo 'Error: this release predates Fleet enrollment. Select a matching enrollment-capable release in Fleet; use edge while the feature is unreleased.' >&2
  exit 1
fi
bash -n "$temporary/install.sh"
if [ -n "$admin_input" ] && ! grep -q -- '--admin-password-stdin' "$temporary/install.sh"; then
  fail 'The selected installer does not support offline password setup.'
fi
if [ "$gpu" = on ] && ! grep -q docker-compose.gpu.yml "$temporary/install.sh"; then
  echo 'Error: this release has no GPU option. No installation files were changed.' >&2
  exit 1
fi
if [ -z "$mode" ] && [ "$(id -u)" = 0 ] && grep -q scripts/migrate-installation.py "$temporary/install.sh"; then
  case " ${arguments[*]} " in
    *" --capacity-upgrade drained "*|*" --capacity-upgrade node "*) ;;
    *) fail 'Use drained maintenance or the standalone node upgrade for server migration.' ;;
  esac
  umask 077
  prepare_server migrate
fi
if [ -n "$mode" ]; then
  umask 077
  export FLUXOMNI_INSTALL_MODE="$mode"
  if [ "$mode" = server ]; then prepare_server; fi
fi
export FLUXOMNI_VERSION="$version"
export FLUXOMNI_DIR="$install_dir"
if [ -n "$ref" ]; then export FLUXOMNI_SELFHOST_REF="$ref"; fi
# Keep historical installers from overwriting the independently installed tool.
if [ "$admin_input" = stdin ]; then exec 0<&9 9<&-; fi
FLUXOMNI_CTL_BIN_DIR="$temporary/legacy-bin" bash "$temporary/install.sh" ${arguments[@]+"${arguments[@]}"}
tool_bin="$home_dir/.local/bin"
if [ "$(id -u)" = 0 ]; then tool_bin=/usr/local/bin; fi
tool_bin="${FLUXOMNI_CTL_BIN_DIR:-$tool_bin}"
if [ -f "$install_dir/docker-compose.yml" ] && [ -f "$install_dir/.env" ] && [ ! -e "$tool_bin/fluxomnictl" ]; then
  install_tools || echo "Warning: fluxomnictl is not published for this release or installation failed. Retry with install.sh tools." >&2
fi
if [ "$mode" = personal ] && [ -f "$install_dir/.env" ] && [ ! -e "$install_dir/.install-mode" ]; then
  printf '%s\n' personal > "$install_dir/.install-mode"
fi
if [ -n "$observability" ]; then
  configure_observability || fail "Fluxomni installed. Fix monitoring and retry --observability $observability."
fi
