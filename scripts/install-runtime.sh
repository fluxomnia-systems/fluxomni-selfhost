#!/usr/bin/env bash
# Fluxomni self-host installer.
# Downloads compose assets from this repository and starts the stack.

set -euo pipefail

INSTALL_TARGET_ARG=""
CAPACITY_UPGRADE_MODE=""
FRESH_RETRY=0
EXECUTION_STOPPED_CONFIRMED=0
NODE_READY_CONFIRMED=0

usage() {
  cat <<'EOF'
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
EOF
}

capacity_mode_help() {
  local suggestion
  if [ "${INSTALL_TARGET_ARG:-${FLUXOMNI_INSTALL_TARGET:-full}}" = media-node ]; then
    suggestion='install.sh media-node --capacity-upgrade node --confirm-control-plane-ready'
  else
    suggestion='install.sh full --capacity-upgrade drained (or "initial --confirm-execution-stopped" for the first capacity upgrade)'
  fi
  echo "Error: --capacity-upgrade needs one mode: initial, drained, or node." >&2
  echo "For this install use: ${suggestion}" >&2
}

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
      if [ "$admin_input" != stdin ]; then shift; fi
      shift
      continue
      ;;
    full|media-node)
      if [ -n "$INSTALL_TARGET_ARG" ]; then
        echo "Error: install target was specified more than once." >&2
        usage
        exit 1
      fi
      INSTALL_TARGET_ARG="$1"
      shift
      ;;
    --install-target)
      if [ "$#" -lt 2 ]; then
        echo "Error: --install-target requires a value." >&2
        usage
        exit 1
      fi
      if [ -n "$INSTALL_TARGET_ARG" ]; then
        echo "Error: install target was specified more than once." >&2
        usage
        exit 1
      fi
      INSTALL_TARGET_ARG="$2"
      shift 2
      ;;
    --capacity-upgrade)
      if [ -n "$CAPACITY_UPGRADE_MODE" ]; then
        echo "Error: --capacity-upgrade was specified more than once." >&2
        usage
        exit 1
      fi
      case "${2:-}" in
        initial|drained|node) CAPACITY_UPGRADE_MODE="$2"; shift 2 ;;
        ''|-*|full|media-node)
          capacity_mode_help
          exit 1
          ;;
        *)
          echo "Error: unknown capacity upgrade mode '$2'. Use initial, drained, or node." >&2
          exit 1
          ;;
      esac
      ;;
    --confirm-execution-stopped)
      EXECUTION_STOPPED_CONFIRMED=1
      shift
      ;;
    --confirm-control-plane-ready)
      NODE_READY_CONFIRMED=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: unsupported argument '$1'." >&2
      usage
      exit 1
      ;;
  esac
done

resolve_home_dir() {
  if [ -n "${HOME:-}" ]; then
    printf '%s\n' "$HOME"
    return
  fi

  if command -v getent >/dev/null 2>&1; then
    local passwd_home
    passwd_home="$(getent passwd "$(id -u)" | cut -d: -f6 || true)"
    if [ -n "$passwd_home" ]; then
      printf '%s\n' "$passwd_home"
      return
    fi
  fi

  if [ "$(id -u)" -eq 0 ]; then
    printf '/root\n'
    return
  fi

  printf '/tmp\n'
}

HOME="${HOME:-$(resolve_home_dir)}"
export HOME

FLUXOMNI_INSTALL_TARGET="${INSTALL_TARGET_ARG:-${FLUXOMNI_INSTALL_TARGET:-full}}"

if [ -n "${FLUXOMNI_DIR:-}" ]; then
  FLUXOMNI_DIR="${FLUXOMNI_DIR}"
elif [ "$FLUXOMNI_INSTALL_TARGET" = "media-node" ]; then
  FLUXOMNI_DIR="$HOME/fluxomni-media-node"
else
  FLUXOMNI_DIR="$HOME/fluxomni"
fi

REQUESTED_FLUXOMNI_VERSION="${FLUXOMNI_VERSION:-}"
LEGACY_FLUXOMNI_IMAGE="${FLUXOMNI_IMAGE:-}"
FLUXOMNI_FRONTEND_IMAGE="${FLUXOMNI_FRONTEND_IMAGE:-}"
FLUXOMNI_CONTROL_PLANE_IMAGE="${FLUXOMNI_CONTROL_PLANE_IMAGE:-}"
FLUXOMNI_MEDIA_NODE_IMAGE="${FLUXOMNI_MEDIA_NODE_IMAGE:-}"
REQUESTED_PREPARATION_ENABLED="${FLUXOMNI_PREPARATION_CGROUP_ENABLED:-}"
REQUESTED_PREPARATION_CPU="${FLUXOMNI_PREPARATION_CPU_MILLICORES:-}"
REQUESTED_PREPARATION_MEMORY="${FLUXOMNI_PREPARATION_MEMORY_MIB:-}"
REQUESTED_PREPARATION_TASKS="${FLUXOMNI_PREPARATION_TASKS:-}"
REQUESTED_PUBLIC_URL="${FLUXOMNI_PUBLIC_URL:-}"
REQUESTED_PUBLIC_HOST="${FLUXOMNI_PUBLIC_HOST:-}"
REQUESTED_FRONTEND_HTTP_PORT="${FLUXOMNI_FRONTEND_HTTP_PORT:-}"
REQUESTED_CONTROL_PLANE_HTTP_PORT="${FLUXOMNI_CONTROL_PLANE_HTTP_PORT:-}"
REQUESTED_CONTROL_PLANE_RPC_PORT="${FLUXOMNI_CONTROL_PLANE_RPC_PORT:-}"
REQUESTED_MEDIA_NODE_PUBLIC_HOST="${FLUXOMNI_MEDIA_NODE_PUBLIC_HOST:-}"
REQUESTED_MEDIA_NODE_RTMP_PORT="${FLUXOMNI_MEDIA_NODE_RTMP_PORT:-}"
REQUESTED_MEDIA_NODE_HLS_PORT="${FLUXOMNI_MEDIA_NODE_HLS_PORT:-}"
REQUESTED_SRS_CANDIDATE="${FLUXOMNI_SRS_CANDIDATE:-}"
REQUESTED_SRS_RTC_PORT="${FLUXOMNI_SRS_RTC_PORT:-}"
REQUESTED_MEDIA_NODE_WHIP_PORT="${FLUXOMNI_MEDIA_NODE_WHIP_PORT:-}"
REQUESTED_MEDIA_NODE_SRT_PORT="${FLUXOMNI_MEDIA_NODE_SRT_PORT:-}"
REQUESTED_MEDIA_NODE_SRS_CALLBACK_PORT="${FLUXOMNI_MEDIA_NODE_SRS_CALLBACK_PORT:-}"
REQUESTED_MEDIA_NODE_ID="${FLUXOMNI_MEDIA_NODE_ID:-}"
REQUESTED_MEDIA_NODE_NAME="${FLUXOMNI_MEDIA_NODE_NAME:-}"
REQUESTED_MEDIA_NODE_LABELS="${FLUXOMNI_MEDIA_NODE_LABELS:-}"
REQUESTED_MEDIA_NODE_ZONE="${FLUXOMNI_MEDIA_NODE_ZONE:-}"
REQUESTED_MEDIA_NODE_CAPABILITIES="${FLUXOMNI_MEDIA_NODE_CAPABILITIES:-}"
REQUESTED_MEDIA_NODE_PRIVATE_NETWORK_ONLY="${FLUXOMNI_MEDIA_NODE_PRIVATE_NETWORK_ONLY:-}"
# "set" keeps an explicit empty value apart from no request.
REQUESTED_MEDIA_NODE_FORWARDING="${FLUXOMNI_MEDIA_NODE_FORWARDING_PORT+set}"
REQUESTED_FORWARDING_PRIVATE_IP="${FLUXOMNI_FORWARDING_PRIVATE_IP+set}"
REQUESTED_CONTROL_PLANE_DATA_DIR="${FLUXOMNI_CONTROL_PLANE_DATA_DIR:-}"
REQUESTED_MEDIA_NODE_DATA_DIR="${FLUXOMNI_MEDIA_NODE_DATA_DIR:-}"
REQUESTED_FRONTEND_CONTAINER_NAME="${FLUXOMNI_FRONTEND_CONTAINER_NAME:-}"
REQUESTED_CONTROL_PLANE_CONTAINER_NAME="${FLUXOMNI_CONTROL_PLANE_CONTAINER_NAME:-}"
REQUESTED_MEDIA_NODE_CONTAINER_NAME="${FLUXOMNI_MEDIA_NODE_CONTAINER_NAME:-}"
REQUESTED_WATCHTOWER_CONTAINER_NAME="${FLUXOMNI_WATCHTOWER_CONTAINER_NAME:-}"
REQUESTED_DVR_RETENTION_MAX_AGE_SECS="${FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS:-}"
REQUESTED_DVR_RETENTION_MAX_BYTES="${FLUXOMNI_DVR_RETENTION_MAX_BYTES:-}"
REQUESTED_DVR_RETENTION_INTERVAL_SECS="${FLUXOMNI_DVR_RETENTION_INTERVAL_SECS:-}"
WITH_INITIAL_UPGRADE="${WITH_INITIAL_UPGRADE:-0}"
WITH_FIREWALLD="${WITH_FIREWALLD:-0}"
WITH_UFW="${WITH_UFW:-0}"
WITH_AUTO_HTTPS="${WITH_AUTO_HTTPS:-0}"
ALLOWED_IPS="${ALLOWED_IPS:-*}"
SELFHOST_REPO="${FLUXOMNI_SELFHOST_REPO:-fluxomnia-systems/fluxomni-selfhost}"
SELFHOST_REF_OVERRIDE="${FLUXOMNI_SELFHOST_REF:-}"
REPO_RAW="${FLUXOMNI_REPO_RAW:-}"
DOCKER_CMD=(docker)
DOCKER_DISPLAY="docker"
VERSION_MAP_LOADED="0"

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Error: required command '$1' was not found."
    exit 1
  fi
}

validate_install_target() {
  case "$FLUXOMNI_INSTALL_TARGET" in
    full|media-node)
      ;;
    *)
      echo "Error: unsupported install target '${FLUXOMNI_INSTALL_TARGET}'." >&2
      usage
      exit 1
      ;;
  esac
}

compose_asset_name() {
  case "$FLUXOMNI_INSTALL_TARGET" in
    media-node)
      printf '%s\n' "docker-compose.media-node.yml"
      ;;
    *)
      printf '%s\n' "docker-compose.yml"
      ;;
  esac
}

derive_split_image_repo() {
  local base_repo="$1"
  local suffix="$2"

  if [[ "$base_repo" == */* ]]; then
    printf '%s/%s-%s\n' "${base_repo%/*}" "${base_repo##*/}" "$suffix"
    return
  fi

  printf '%s-%s\n' "$base_repo" "$suffix"
}

resolve_frontend_image() {
  local base_repo="${1:-${LEGACY_FLUXOMNI_IMAGE:-ghcr.io/fluxomnia-systems/fluxomni}}"

  if [ -n "$FLUXOMNI_FRONTEND_IMAGE" ]; then
    printf '%s\n' "$FLUXOMNI_FRONTEND_IMAGE"
    return
  fi

  derive_split_image_repo "$base_repo" "frontend"
}

resolve_control_plane_image() {
  local base_repo="${1:-${LEGACY_FLUXOMNI_IMAGE:-ghcr.io/fluxomnia-systems/fluxomni}}"

  if [ -n "$FLUXOMNI_CONTROL_PLANE_IMAGE" ]; then
    printf '%s\n' "$FLUXOMNI_CONTROL_PLANE_IMAGE"
    return
  fi

  derive_split_image_repo "$base_repo" "control-plane"
}

resolve_media_node_image() {
  local base_repo="${1:-${LEGACY_FLUXOMNI_IMAGE:-ghcr.io/fluxomnia-systems/fluxomni}}"

  if [ -n "$FLUXOMNI_MEDIA_NODE_IMAGE" ]; then
    printf '%s\n' "$FLUXOMNI_MEDIA_NODE_IMAGE"
    return
  fi

  derive_split_image_repo "$base_repo" "media-node"
}

repo_raw_for_ref() {
  local selfhost_ref="$1"
  printf 'https://raw.githubusercontent.com/%s/%s\n' "$SELFHOST_REPO" "$selfhost_ref"
}

load_generated_version_map() {
  local map_ref
  local map_url
  local map_file

  if [ "$VERSION_MAP_LOADED" = "1" ]; then
    return
  fi

  map_ref="${SELFHOST_REF_OVERRIDE:-main}"
  map_url="$(repo_raw_for_ref "$map_ref")/scripts/generated-version-map.sh"
  map_file="$(mktemp)"
  if curl -fsSL "$map_url" -o "$map_file" >/dev/null 2>&1; then
    # shellcheck source=/dev/null
    . "$map_file"
    VERSION_MAP_LOADED="1"
  fi
  rm -f "$map_file"
}

remote_asset_exists() {
  local asset_base="$1"
  local asset_path="$2"
  curl -fsSL "${asset_base}/${asset_path}" -o /dev/null >/dev/null 2>&1
}

run_privileged() {
  if [ "${EUID:-$(id -u)}" -eq 0 ]; then
    "$@"
    return
  fi

  if command -v sudo >/dev/null 2>&1; then
    sudo "$@"
    return
  fi

  echo "Error: Docker installation requires root or sudo access."
  exit 1
}

install_docker_if_missing() {
  if command -v docker >/dev/null 2>&1; then
    return
  fi

  if [ "$(uname -s)" != "Linux" ] || ! command -v apt-get >/dev/null 2>&1; then
    echo "Error: Docker is not installed."
    echo "Automatic Docker installation is only supported on Debian/Ubuntu hosts."
    echo "Manual install guide: https://docs.docker.com/engine/install/"
    exit 1
  fi

  echo "Docker not found. Installing Docker..."
  run_privileged apt-get -qy update
  curl -fsSL https://get.docker.com | run_privileged bash -s
  run_privileged systemctl enable --now docker || true
}

split_allowed_ips() {
  local input="$1"
  if [ "$input" = "*" ]; then
    printf '*\n'
    return
  fi
  echo "$input" | tr ',' ' ' | xargs -n1 echo
}

published_port() {
  printf '%s\n' "${1##*:}"
}

is_local_port_mapping() {
  case "$1" in
    127.0.0.1:*|localhost:*|\[::1\]:*)
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

configure_firewall() {
  local tcp_ports
  local udp_ports
  local ips

  tcp_ports=("$(published_port "$MEDIA_NODE_RTMP_PORT_DEFAULT")" "$(published_port "$MEDIA_NODE_HLS_PORT_DEFAULT")" "$(published_port "$MEDIA_NODE_WHIP_PORT_DEFAULT")")
  udp_ports=("$SRS_RTC_PORT_DEFAULT" "$(published_port "$MEDIA_NODE_SRT_PORT_DEFAULT")")
  case "$FLUXOMNI_INSTALL_TARGET" in
    media-node)
      if [ -z "$MEDIA_NODE_PUBLIC_HOST_DEFAULT" ]; then tcp_ports=(); udp_ports=(); fi
      if [ -n "$MEDIA_NODE_HTTP_HOST_DEFAULT" ]; then tcp_ports+=("$MEDIA_NODE_DVR_PORT_DEFAULT"); fi
      ;;
    *)
      if ! is_local_port_mapping "$FRONTEND_HTTP_PORT_DEFAULT"; then
        tcp_ports+=("$(published_port "$FRONTEND_HTTP_PORT_DEFAULT")" 443)
      fi
      if ! is_local_port_mapping "$CONTROL_PLANE_RPC_PORT_DEFAULT"; then
        tcp_ports+=("$(published_port "$CONTROL_PLANE_RPC_PORT_DEFAULT")")
      fi
      ;;
  esac

  if [ -n "$MEDIA_NODE_FORWARDING_PORT" ]; then tcp_ports+=("$MEDIA_NODE_FORWARDING_PORT"); fi

  ips="$(split_allowed_ips "$ALLOWED_IPS")"

  if [ "$WITH_FIREWALLD" = "1" ]; then
    run_privileged apt-get -qy update
    run_privileged apt-get -qy install firewalld
    run_privileged systemctl enable --now firewalld

    run_privileged firewall-cmd --zone=public --permanent --add-service=ssh

    if [ "$ips" = "*" ]; then
      for port in "${tcp_ports[@]}"; do
        run_privileged firewall-cmd --zone=public --permanent --add-port="${port}/tcp"
      done
      for port in "${udp_ports[@]}"; do
        run_privileged firewall-cmd --zone=public --permanent --add-port="${port}/udp"
      done
    else
      while IFS= read -r ip; do
        [ -z "$ip" ] && continue
        for port in "${tcp_ports[@]}"; do
          run_privileged firewall-cmd --permanent --zone=public --add-rich-rule="rule family='ipv4' source address='${ip}' port port='${port}' protocol='tcp' accept"
        done
        for port in "${udp_ports[@]}"; do
          run_privileged firewall-cmd --permanent --zone=public --add-rich-rule="rule family='ipv4' source address='${ip}' port port='${port}' protocol='udp' accept"
        done
      done <<< "$ips"
    fi

    run_privileged firewall-cmd --reload
    return
  fi

  run_privileged apt-get -qy update
  run_privileged apt-get -qy install ufw

  run_privileged ufw allow 22/tcp
  if [ "$ips" = "*" ]; then
    for port in "${tcp_ports[@]}"; do
      run_privileged ufw allow "${port}/tcp"
    done
    for port in "${udp_ports[@]}"; do
      run_privileged ufw allow "${port}/udp"
    done
  else
    while IFS= read -r ip; do
      [ -z "$ip" ] && continue
      for port in "${tcp_ports[@]}"; do
        run_privileged ufw allow from "$ip" to any port "$port" proto tcp
      done
      for port in "${udp_ports[@]}"; do
        run_privileged ufw allow from "$ip" to any port "$port" proto udp
      done
    done <<< "$ips"
  fi

  run_privileged ufw --force enable
}

configure_docker_access() {
  if docker info >/dev/null 2>&1; then
    DOCKER_CMD=(docker)
    DOCKER_DISPLAY="docker"
    return
  fi

  if command -v sudo >/dev/null 2>&1 && sudo docker info >/dev/null 2>&1; then
    DOCKER_CMD=(sudo docker)
    DOCKER_DISPLAY="sudo docker"
    return
  fi

  echo "Error: Docker is installed but cannot be used."
  echo "If Docker was just installed, re-run the installer or start a new shell session."
  exit 1
}

detect_host_ip() {
  local ip

  if command -v hostname >/dev/null 2>&1; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
  fi

  if [ -z "${ip:-}" ] && command -v ip >/dev/null 2>&1; then
    ip="$(ip route get 1 2>/dev/null | awk '/src/ {for (i=1; i<=NF; i++) if ($i == "src") {print $(i+1); exit}}')"
  fi

  if [ -z "${ip:-}" ]; then
    ip="127.0.0.1"
  fi

  printf '%s\n' "$ip"
}

generate_internal_auth_token() {
  if [ -r /proc/sys/kernel/random/uuid ]; then
    tr -d '-' < /proc/sys/kernel/random/uuid
    return
  fi

  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 24
    return
  fi

  # Fail closed: a timestamp token is predictable, so never write one.
  echo "Error: cannot generate a secure FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN on this host." >&2
  echo "Install openssl, or run on Linux (reads /proc/sys/kernel/random/uuid), then retry." >&2
  exit 1
}

read_env_file_value() {
  local key="$1"
  local env_file="$2"

  if [ ! -f "$env_file" ]; then
    return
  fi

  grep -E "^${key}=" "$env_file" | tail -n1 | cut -d= -f2- || true
}

require_retention_integer() {
  local name="$1"
  local value="$2"
  local normalized

  if [ -z "$value" ]; then
    return 0
  fi
  if [[ ! "$value" =~ ^[0-9]+$ ]] || [ "${#value}" -gt 20 ]; then
    echo "Error: ${name} must be a non-negative integer." >&2
    exit 1
  fi
  normalized="$value"
  while [ "${#normalized}" -gt 1 ] && [ "${normalized#0}" != "$normalized" ]; do
    normalized="${normalized#0}"
  done
  # Equal-length digit strings sort in numeric order. Bash -gt cannot hold a u64.
  # shellcheck disable=SC2071
  if [ "${#normalized}" -eq 20 ] && [[ "$normalized" > 18446744073709551615 ]]; then
    echo "Error: ${name} must be a non-negative integer." >&2
    exit 1
  fi
}

upsert_env_value() {
  local env_file="$1"
  local key="$2"
  local value="$3"
  local tmp_file

  tmp_file="$(mktemp)"

  if [ -f "$env_file" ]; then
    awk -F= -v key="$key" -v value="$value" '
      BEGIN { replaced=0 }
      $1 == key {
        if (!replaced) {
          print key "=" value
          replaced=1
        }
        next
      }
      { print }
      END {
        if (!replaced) {
          print key "=" value
        }
      }
    ' "$env_file" > "$tmp_file"
  else
    printf '%s=%s\n' "$key" "$value" > "$tmp_file"
  fi

  mv "$tmp_file" "$env_file"
}

format_host_for_url() {
  local host="$1"

  if [[ "$host" == *:* && "$host" != \[*\] ]]; then
    printf '[%s]' "$host"
    return
  fi

  printf '%s' "$host"
}

derive_http_endpoint() {
  local host="$1"
  local port="$2"

  printf 'http://%s:%s\n' "$(format_host_for_url "$host")" "$port"
}

derive_browser_http_url() {
  local host="$1"
  local port="$2"
  local published_port="${port##*:}"

  if [ "$published_port" = "80" ]; then
    printf 'http://%s\n' "$(format_host_for_url "$host")"
    return
  fi

  derive_http_endpoint "$host" "$published_port"
}

sanitize_identifier() {
  printf '%s' "$1" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//'
}

default_media_node_id() {
  local host_label

  host_label="$(hostname 2>/dev/null || true)"
  host_label="$(sanitize_identifier "${host_label:-node}")"

  if [ -z "$host_label" ]; then
    host_label="node"
  fi

  printf 'media-node-%s\n' "$host_label"
}

default_media_node_name() {
  local host_label

  host_label="$(hostname 2>/dev/null || true)"
  host_label="${host_label:-Node}"

  printf 'Media Node %s\n' "$host_label"
}


require_media_node_value() {
  local key="$1"
  local value="$2"

  if [ -n "$value" ]; then
    return
  fi

  echo "Error: ${key} is required when installing a standalone media node." >&2
  exit 1
}

canonical_version_ref() {
  local requested="$1"
  local requested_core="${requested#v}"

  case "$requested" in
    latest|edge|main)
      printf '%s\n' "$requested"
      return
      ;;
  esac

  if [[ "$requested_core" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] ||
    [[ "$requested_core" =~ ^[0-9]{4}\.[0-9]{2}\.[0-9]+$ ]]; then
    printf 'v%s\n' "$requested_core"
    return
  fi

  printf '%s\n' "$requested"
}

transition_version_alias() {
  local requested="$1"
  local requested_ref
  local requested_core

  load_generated_version_map

  requested_ref="$(canonical_version_ref "$requested")"
  requested_core="${requested_ref#v}"

  if command -v generated_public_release_alias >/dev/null 2>&1; then
    generated_public_release_alias "$requested_ref" && return
    generated_public_release_alias "$requested_core" && return
  fi

  return 1
}

normalize_fluxomni_version() {
  local requested="$1"
  local requested_ref
  local requested_core

  requested_ref="$(canonical_version_ref "$requested")"
  requested_core="${requested_ref#v}"

  # Public calendar releases map to the image tags published by the core release.
  # Keep retained v0.x.y core tags unchanged even though the alias map is bidirectional.
  if [[ "$requested_core" =~ ^[0-9]{4}\.[0-9]{2}\.[0-9]+$ ]] ||
    [[ "$requested_core" =~ ^[0-9]{2}\.[1-4]\.[0-9]+$ ]]; then
    local resolved
    resolved="$(transition_version_alias "$requested_ref" 2>/dev/null || true)"
    if [ -n "$resolved" ]; then
      printf '%s\n' "$resolved"
      return
    fi
  fi

  printf '%s\n' "$requested_ref"
}

resolve_selfhost_ref() {
  local requested_ref

  if [ -n "$SELFHOST_REF_OVERRIDE" ]; then
    printf '%s\n' "$SELFHOST_REF_OVERRIDE"
    return
  fi

  requested_ref="$(canonical_version_ref "${FLUXOMNI_VERSION_REQUESTED:-$FLUXOMNI_VERSION}")"

  case "$requested_ref" in
    latest|edge|main)
      printf '%s\n' "main"
      ;;
    *)
      printf '%s\n' "$requested_ref"
      ;;
  esac
}

resolve_repo_raw() {
  local selfhost_ref
  local alias_ref
  local candidate_repo_raw
  local fallback_repo_raw
  local requested_core

  if [ -n "$REPO_RAW" ]; then
    printf '%s\n' "$REPO_RAW"
    return
  fi

  selfhost_ref="$(resolve_selfhost_ref)"
  candidate_repo_raw="$(repo_raw_for_ref "$selfhost_ref")"

  if [ -n "$SELFHOST_REF_OVERRIDE" ] || [ "$selfhost_ref" = "main" ]; then
    printf '%s\n' "$candidate_repo_raw"
    return
  fi

  if remote_asset_exists "$candidate_repo_raw" "docker-compose.yml" &&
    remote_asset_exists "$candidate_repo_raw" ".env.example"; then
    printf '%s\n' "$candidate_repo_raw"
    return
  fi

  alias_ref="$(transition_version_alias "$selfhost_ref" || true)"
  if [ -n "$alias_ref" ] && [ "$alias_ref" != "$selfhost_ref" ]; then
    candidate_repo_raw="$(repo_raw_for_ref "$alias_ref")"
    if remote_asset_exists "$candidate_repo_raw" "docker-compose.yml" &&
      remote_asset_exists "$candidate_repo_raw" ".env.example"; then
      printf '%s\n' "$candidate_repo_raw"
      return
    fi
  fi

  requested_core="${selfhost_ref#v}"
  if [[ "$requested_core" =~ ^[0-9]{4}\.[0-9]{2}\.[0-9]+$ ]] ||
    [[ "$requested_core" =~ ^[0-9]{2}\.[1-4]\.[0-9]+$ ]]; then
    echo "Error: stable self-host assets for '${selfhost_ref}' were not found." >&2
    echo "Publish the matching self-host release tag or set FLUXOMNI_SELFHOST_REF/FLUXOMNI_REPO_RAW explicitly." >&2
    exit 1
  fi

  fallback_repo_raw="$(repo_raw_for_ref "main")"
  if remote_asset_exists "$fallback_repo_raw" "docker-compose.yml" &&
    remote_asset_exists "$fallback_repo_raw" ".env.example"; then
    if [ -n "$alias_ref" ] && [ "$alias_ref" != "$selfhost_ref" ]; then
      echo "Warning: self-host assets for '${selfhost_ref}' or '${alias_ref}' were not found." >&2
    else
      echo "Warning: self-host assets for '${selfhost_ref}' were not found." >&2
    fi
    echo "Falling back to self-host ref 'main'. Set FLUXOMNI_SELFHOST_REF to force a different ref." >&2
    printf '%s\n' "$fallback_repo_raw"
    return
  fi

  printf '%s\n' "$candidate_repo_raw"
}

download_asset() {
  local asset_path="$1"
  local destination="$2"

  if curl -fsSL "${REPO_RAW}/${asset_path}" -o "$destination" >/dev/null 2>&1; then
    return
  fi

  echo "Error: failed to download '${asset_path}' from '${REPO_RAW}'." >&2
  if [ -n "$SELFHOST_REF_OVERRIDE" ]; then
    echo "Check FLUXOMNI_SELFHOST_REF='${SELFHOST_REF_OVERRIDE}' or use FLUXOMNI_REPO_RAW." >&2
  elif [ "$FLUXOMNI_VERSION" != "latest" ] && [ "$FLUXOMNI_VERSION" != "edge" ]; then
    echo "Publish matching self-host assets for '${FLUXOMNI_VERSION}' or override with FLUXOMNI_SELFHOST_REF/FLUXOMNI_REPO_RAW." >&2
  fi
  exit 1
}

assert_install_assets_match_target() {
  local compose_file="$1"
  local env_example_file="$2"

  if ! grep -q 'FLUXOMNI_MEDIA_NODE_IMAGE' "$compose_file" ||
    ! grep -q 'FLUXOMNI_MEDIA_NODE_IMAGE' "$env_example_file"; then
    echo "Error: downloaded self-host assets from '${REPO_RAW}' do not match the split-runtime installer contract." >&2
    exit 1
  fi

  if [ "$FLUXOMNI_INSTALL_TARGET" = "media-node" ]; then
    if grep -q '^  control-plane:' "$compose_file" ||
      ! grep -q 'FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT' "$compose_file"; then
      echo "Error: downloaded self-host assets from '${REPO_RAW}' do not include the media-node-only install bundle." >&2
      echo "If you are testing a non-main installer ref, set FLUXOMNI_SELFHOST_REF to that same ref." >&2
      exit 1
    fi
    return
  fi

  if ! grep -q 'FLUXOMNI_FRONTEND_IMAGE' "$compose_file" ||
    ! grep -q 'FLUXOMNI_FRONTEND_IMAGE' "$env_example_file"; then
    echo "Error: downloaded self-host assets from '${REPO_RAW}' do not include the separated frontend image contract." >&2
    exit 1
  fi

  if ! grep -q '^  control-plane:' "$compose_file" ||
    ! grep -q '^  media-node:' "$compose_file" ||
    ! grep -q '^  frontend:' "$compose_file"; then
    echo "Error: downloaded self-host assets from '${REPO_RAW}' are missing the full frontend/control-plane/media-node install bundle." >&2
    exit 1
  fi
}

# @lat: [[installation#Preparation installation configuration]]
read_preparation_budget() {
  local key="$1" value
  value="$(read_env_file_value "$key" "$CANDIDATE_ENV_FILE")"
  if [ -z "$value" ] && [ -f "$CANDIDATE_ENV_FILE" ]; then
    value="$(sed -n "s/^# SAVED_${key}=//p" "$CANDIDATE_ENV_FILE" | tail -n1)"
  fi
  printf '%s' "$value"
}

# About 25% of CPU and RAM, with a floor and a ceiling, and 256 threads.
suggest_preparation_budgets() {
  local cpus mem_kib cpu memory
  cpus="${FLUXOMNI_PREPARATION_DETECT_CPUS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2)}"
  mem_kib="${FLUXOMNI_PREPARATION_DETECT_MEMORY_KIB:-}"
  if [ -z "$mem_kib" ] && [ -r /proc/meminfo ]; then
    mem_kib="$(awk '/MemTotal/ {print $2}' /proc/meminfo)"
  fi
  mem_kib="${mem_kib:-4194304}"
  cpu=$(( cpus * 250 ))
  cpu=$(( cpu / 50 * 50 ))
  [ "$cpu" -lt 250 ] && cpu=250
  [ "$cpu" -gt 64000 ] && cpu=64000
  memory=$(( mem_kib / 1024 * 25 / 100 ))
  [ "$memory" -lt 512 ] && memory=512
  [ "$memory" -gt 262144 ] && memory=262144
  PREPARATION_CPU="$cpu"
  PREPARATION_MEMORY="$memory"
  PREPARATION_TASKS=256
}

resolve_preparation_config() {
  local saved_enabled fresh=0
  saved_enabled="$(read_env_file_value FLUXOMNI_PREPARATION_CGROUP_ENABLED "$CANDIDATE_ENV_FILE")"
  if [ -n "$REQUESTED_PREPARATION_ENABLED" ]; then
    PREPARATION_ENABLED="$REQUESTED_PREPARATION_ENABLED"
    if [ "$PREPARATION_ENABLED" = 1 ] && [ ! -f "$CANDIDATE_ENV_FILE" ] &&
       [ -z "$REQUESTED_PREPARATION_CPU$REQUESTED_PREPARATION_MEMORY$REQUESTED_PREPARATION_TASKS" ]; then
      suggest_preparation_budgets
      REQUESTED_PREPARATION_CPU=$PREPARATION_CPU
      REQUESTED_PREPARATION_MEMORY=$PREPARATION_MEMORY
      REQUESTED_PREPARATION_TASKS=$PREPARATION_TASKS
    fi
  elif [ -n "$saved_enabled" ]; then
    PREPARATION_ENABLED="$saved_enabled"
  elif [ ! -f "$CANDIDATE_ENV_FILE" ]; then
    fresh=1
    PREPARATION_ENABLED=1
  else
    # An older install has no saved flag. Do not turn limits on during an upgrade.
    PREPARATION_ENABLED=0
  fi
  PREPARATION_CPU="${REQUESTED_PREPARATION_CPU:-$(read_preparation_budget FLUXOMNI_PREPARATION_CPU_MILLICORES)}"
  PREPARATION_MEMORY="${REQUESTED_PREPARATION_MEMORY:-$(read_preparation_budget FLUXOMNI_PREPARATION_MEMORY_MIB)}"
  PREPARATION_TASKS="${REQUESTED_PREPARATION_TASKS:-$(read_preparation_budget FLUXOMNI_PREPARATION_TASKS)}"
  case "$PREPARATION_ENABLED" in
    0|1) ;;
    *) echo 'Error: FLUXOMNI_PREPARATION_CGROUP_ENABLED must be 0 or 1.' >&2; exit 1 ;;
  esac
  if [ "$fresh" = 1 ] && [ "$PREPARATION_ENABLED" = 1 ]; then
    if ! preflight_preparation_host 0; then
      echo "Preparation limits stay off: ${PREPARATION_SKIP_REASON:-the host check failed}. Install continues." >&2
      echo 'Set FLUXOMNI_PREPARATION_CGROUP_ENABLED=1 after the host is ready. An existing install also needs a maintenance mode.' >&2
      PREPARATION_ENABLED=0
    else
      # Fill each empty budget. An explicit value still wins.
      keep_cpu="$PREPARATION_CPU"
      keep_memory="$PREPARATION_MEMORY"
      keep_tasks="$PREPARATION_TASKS"
      suggest_preparation_budgets
      [ -n "$keep_cpu" ] && PREPARATION_CPU="$keep_cpu"
      [ -n "$keep_memory" ] && PREPARATION_MEMORY="$keep_memory"
      [ -n "$keep_tasks" ] && PREPARATION_TASKS="$keep_tasks"
      echo "Preparation limits are on by default: ${PREPARATION_CPU} millicores, ${PREPARATION_MEMORY} MiB, ${PREPARATION_TASKS} threads."
      echo 'Set FLUXOMNI_PREPARATION_CGROUP_ENABLED=0 to install without them.'
    fi
  fi
  local value maximum label
  for label in CPU MEMORY TASKS; do
    case "$label" in
      CPU) value="$PREPARATION_CPU"; maximum=256000 ;;
      MEMORY) value="$PREPARATION_MEMORY"; maximum=1048576 ;;
      TASKS) value="$PREPARATION_TASKS"; maximum=4194304 ;;
    esac
    if [ -z "$value" ] && [ "$PREPARATION_ENABLED" = 0 ]; then continue; fi
    # Bound length before arithmetic to reject overflow and shell expressions.
    if [[ ! "$value" =~ ^[1-9][0-9]{0,6}$ ]] || [ "$value" -gt "$maximum" ]; then
      echo "Error: preparation ${label} requires an explicit positive integer no greater than ${maximum}." >&2
      exit 1
    fi
  done
  if [ "$PREPARATION_ENABLED" = 1 ] && [ "$fresh" != 1 ]; then
    preflight_preparation_host
  fi
}

preparation_refuse() {
  local strict="$1" message="$2"
  if [ "$strict" = 1 ]; then
    echo "Error: $message" >&2
    exit 1
  fi
  PREPARATION_SKIP_REASON="$message"
  return 1
}

preflight_preparation_host() {
  local strict="${1:-1}" endpoint info context controllers need
  [ "$(uname -s)" = Linux ] || preparation_refuse "$strict" 'preparation cgroups require a Linux host.' || return 1
  for tool in python3 systemctl stat; do
    command -v "$tool" >/dev/null 2>&1 || preparation_refuse "$strict" "required command '$tool' was not found." || return 1
  done
  [ -x /usr/bin/python3 ] || preparation_refuse "$strict" 'preparation boot provisioning requires /usr/bin/python3.' || return 1
  if [ -n "${DOCKER_CONTEXT:-}" ]; then
    context="$DOCKER_CONTEXT"
    endpoint="$("${DOCKER_CMD[@]}" context inspect "$context" --format '{{.Endpoints.docker.Host}}')"
  elif [ -n "${DOCKER_HOST:-}" ]; then
    endpoint="$DOCKER_HOST"
  else
    context="$("${DOCKER_CMD[@]}" context show)"
    endpoint="$("${DOCKER_CMD[@]}" context inspect "$context" --format '{{.Endpoints.docker.Host}}')"
  fi
  [[ "$endpoint" == unix://* ]] || preparation_refuse "$strict" 'preparation provisioning requires a local Unix Docker socket.' || return 1
  info="$("${DOCKER_CMD[@]}" info --format '{{.CgroupVersion}} {{.CgroupDriver}} {{json .SecurityOptions}}')"
  if [[ "$info" != 2\ systemd\ * || "$info" == *rootless* || "$info" == *userns* ]]; then
    preparation_refuse "$strict" 'preparation isolation requires rootful cgroup-v2 Docker with the systemd driver and without user namespace remapping.' || return 1
  fi
  [ "$(stat -fc %T /sys/fs/cgroup)" = cgroup2fs ] || preparation_refuse "$strict" 'host cgroup v2 is required.' || return 1
  docker_os="$("${DOCKER_CMD[@]}" info --format '{{.OperatingSystem}}')"
  if printf '%s' "$docker_os" | grep -q 'Docker Desktop'; then
    preparation_refuse "$strict" 'preparation limits need a Linux Docker Engine, not Docker Desktop.' || return 1
  fi
  kernel="$(uname -r 2>/dev/null || true)"
  if printf '%s' "$kernel" | grep -qi microsoft; then
    preparation_refuse "$strict" 'preparation limits need a Linux host, not WSL.' || return 1
  fi
  if ! controllers="$(python3 -c 'from pathlib import Path; p=Path("/sys/fs/cgroup/cgroup.subtree_control"); print(p.read_text() if p.is_file() else "")' 2>/dev/null)"; then
    preparation_refuse "$strict" 'python3 could not read cgroup controllers.' || return 1
  fi
  for need in cpu memory pids; do
    printf '%s' "$controllers" | grep -qw "$need" || preparation_refuse "$strict" 'cpu, memory, and pids controllers are not enabled.' || return 1
  done
  if [ "$strict" = 0 ]; then
    if [ "${EUID:-$(id -u)}" -eq 0 ]; then
      systemctl show-environment >/dev/null || preparation_refuse 0 'systemd did not accept the preparation check.' || return 1
    elif ! command -v sudo >/dev/null 2>&1; then
      preparation_refuse 0 'preparation provisioning requires root or sudo.' || return 1
    elif ! sudo -n systemctl show-environment >/dev/null; then
      preparation_refuse 0 'systemd did not accept the preparation check.' || return 1
    fi
  elif ! run_privileged systemctl show-environment >/dev/null; then
    preparation_refuse "$strict" 'systemd did not accept the preparation check.' || return 1
  fi
}

# Roll back only installer-managed configuration if validation/provisioning fails.
# Never restore/delete operator overrides or runtime data.
begin_config_transaction() {
  INSTALL_BACKUP="$(mktemp -d)"
  INSTALL_CONFIG_COMMITTED=0
  INSTALL_MANAGED_FILES=(node-credentials.py node-enrollment.sh auto-https.sh Caddyfile.auto-https docker-compose.https.yml compose.node-media.yml compose.node-forwarding.yml .install-pending docker-compose.yml compose.release.yml compose.defaults.yml .env .env.example doctor.sh docker-compose.preparation-cgroup.yml docker-compose.gpu.yml preparation-cgroup.py verify-preparation-compose.py docker-compose.object-storage.yml compose.external-s3.yml scripts/object-storage.py)
  if [ "$FLUXOMNI_INSTALL_TARGET" = full ] &&
     { [ -f "${FLUXOMNI_DIR}/compose.installer-connect.yml" ] ||
       [ -n "${FLUXOMNI_CONNECT_GATEWAY_KEY_ID:-}${FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY:-}" ]; }; then
    INSTALL_MANAGED_FILES+=(compose.installer-connect.yml)
    if [ ! -L "${FLUXOMNI_DIR}/gateway.json" ] &&
       { [ ! -e "${FLUXOMNI_DIR}/gateway.json" ] || [ -n "${FLUXOMNI_CONNECT_PORTAL_ORIGIN:-}" ]; }; then
      INSTALL_MANAGED_FILES+=(gateway.json)
    fi
  fi
  local file
  for file in "${INSTALL_MANAGED_FILES[@]}"; do
    if [ -e "${FLUXOMNI_DIR}/$file" ]; then
      mkdir -p "$INSTALL_BACKUP/$(dirname "$file")"
      cp -p "${FLUXOMNI_DIR}/$file" "$INSTALL_BACKUP/$file"
    fi
  done
  trap finish_config_transaction EXIT
}

finish_config_transaction() {
  local status=$? file
  if [ "$INSTALL_CONFIG_COMMITTED" = 0 ]; then
    for file in "${INSTALL_MANAGED_FILES[@]}"; do
      if [ -e "$INSTALL_BACKUP/$file" ]; then
        mkdir -p "${FLUXOMNI_DIR}/$(dirname "$file")"
        cp -p "$INSTALL_BACKUP/$file" "${FLUXOMNI_DIR}/$file"
      else
        rm -f "${FLUXOMNI_DIR}/$file"
      fi
    done
  fi
  rm -rf "$INSTALL_BACKUP"
  if [ -n "${CAPACITY_HELPER:-}" ]; then rm -f "$CAPACITY_HELPER"; fi
  return "$status"
}

runtime_identity() {
  local account
  account=$(id -un)
  if [ "$(id -u)" = 0 ]; then account=fluxomni; fi
  runtime_uid=$(id -u "$account")
  runtime_gid=$(id -g "$account")
  [ "$runtime_uid" -gt 0 ] && [ "$runtime_gid" -gt 0 ] || { echo "Error: a non-root runtime account is required." >&2; exit 1; }
  runtime_user="$runtime_uid:$runtime_gid"
}

runtime_config() {
  local file
  if [ "$(id -u)" = 0 ]; then
    [ ! -L node-secrets ] || exit 1
    for file in gateway.json Caddyfile.auto-https object-storage/config.toml scripts/object-storage.py node-secrets/{credential,ca.crt}; do
      if [ -f "$file" ]; then
        [ ! -L "$file" ] || exit 1
        chgrp "$runtime_gid" "$file"
        chmod 0640 "$file"
      fi
    done
    if [ -d node-secrets ]; then
      chgrp "$runtime_gid" node-secrets
      chmod 0710 node-secrets
    fi
  fi
  "${DOCKER_CMD[@]}" compose config --format json | python3 -c '
import json, os, sys
from pathlib import Path

services = json.load(sys.stdin)["services"]
for name, service in services.items():
    allowed = {"NET_BIND_SERVICE", "CAP_NET_BIND_SERVICE"} if name in ("frontend", "caddy") else set()
    if (service.get("user") != sys.argv[1] or service.get("privileged")
            or set(service.get("cap_add", [])) - allowed
            or "ALL" not in service.get("cap_drop", [])
            or "no-new-privileges:true" not in service.get("security_opt", [])):
        sys.exit("Error: unsafe runtime identity for " + name)

# Compose resolves relative paths, saved settings and overrides.
uid, gid = map(int, sys.argv[1].split(":"))
roots = {}
for name in ("control-plane", "media-node", "garage"):
    if name not in services:
        continue
    target = "/var/lib/garage" if name == "garage" else "/app/fluxomni-data"
    mounts = [v for v in services[name]["volumes"] if v["target"] == target]
    if len(mounts) != 1 or mounts[0]["type"] != "bind" or mounts[0].get("read_only"):
        sys.exit("Error: expected a writable data bind for " + name)
    path = Path(mounts[0]["source"])
    if not path.is_absolute() or path == Path("/") or ".." in path.parts:
        sys.exit("Error: unsafe data directory " + str(path))
    roots[name] = path

# Only assign newly created directories. Never follow links while privileged.
handles = {}
if os.geteuid() == 0:
    flags = os.O_DIRECTORY | os.O_NOFOLLOW
    for path in sorted(set(roots.values())):
        fd = os.open("/", flags)
        for index, part in enumerate(path.parts[1:], 1):
            try:
                child = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                os.mkdir(part, 0o700, dir_fd=fd)
                child = os.open(part, flags, dir_fd=fd)
                if index == len(path.parts) - 1:
                    os.fchown(child, uid, gid)
                else:
                    os.fchown(child, 0, gid)
                    os.fchmod(child, 0o710)
            os.close(fd)
            fd = child
        handles[path] = fd
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)

for name, path in roots.items():
    # A legacy install can be under /root. Never relax its parent permissions.
    if path in handles:
        os.fchdir(handles[path])
        path = Path(".")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not os.access(path, os.W_OK | os.X_OK):
        sys.exit("Error: runtime user cannot write " + str(path))
    if name != "garage":
        for folder in ("videos", "dvr", "srs-http"):
            (path / folder).mkdir(mode=0o700, exist_ok=True)
        database = path / "state.db"
        if not database.exists():
            database.touch(mode=0o600, exist_ok=False)
' "$runtime_user"
}

initialize_runtime_volume() {
  local volume=$1
  # The daemon may live inside Docker Desktop. Never open its paths on the host.
  "${DOCKER_CMD[@]}" volume inspect "$volume" | python3 -c '
import json, sys
volume, = json.load(sys.stdin)
name = sys.argv[1]
labels = volume.get("Labels") or {}
if (volume["Driver"] != "local" or volume.get("Options") or volume["Name"] != name
        or labels.get("com.docker.compose.project", "") + "_" + labels.get("com.docker.compose.volume", "") != name):
    sys.exit("Error: expected a local Compose volume")
' "$volume" || return 1

  # Use the same pinned Python image as Garage. Give it only this volume.
  "${DOCKER_CMD[@]}" run --rm --network none --read-only --user 0:0 \
    --cap-drop ALL --cap-add CHOWN --security-opt no-new-privileges:true \
    --mount "type=volume,source=$volume,target=/volume,volume-nocopy" \
    --entrypoint python3 \
    python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df \
    -I -B -c '
import os, sys
uid, gid = map(int, sys.argv[1:])
owner = os.stat("/volume").st_uid
if owner == uid:
    sys.exit(0)
if owner != 0 or os.listdir("/volume"):
    sys.exit("Error: migrate existing volume ownership before switching runtime users")
os.chmod("/volume", 0o700)
os.chown("/volume", uid, gid)
' "$runtime_uid" "$runtime_gid"
}

prepare_runtime_volumes() {
  [ "$FLUXOMNI_INSTALL_TARGET" = full ] || return 0
  local volumes volume
  volumes=$("${DOCKER_CMD[@]}" compose config --format json | python3 -c '
import json, re, sys
config = json.load(sys.stdin)
for key in ("control-secrets", "local-node-secrets", "media-node-cache", "caddy_data"):
    if key in config.get("volumes", {}):
        spec = config["volumes"][key]
        name = spec["name"]
        if (name != config["name"] + "_" + key or not re.fullmatch(r"[a-z0-9][a-z0-9_-]+", name)
                or spec.get("external") or spec.get("driver_opts") or spec.get("driver", "local") != "local"):
            sys.exit("Error: expected a local Compose volume")
        print(name)
')
  # Let Compose create the project volumes with its own names and labels.
  "${DOCKER_CMD[@]}" compose run --rm --no-deps --entrypoint /bin/true control-init
  "${DOCKER_CMD[@]}" compose run --rm --no-deps --entrypoint /bin/true media-node
  if [ -f docker-compose.https.yml ]; then
    "${DOCKER_CMD[@]}" compose run --rm --no-deps --entrypoint /bin/true caddy
  fi
  while read -r volume; do
    [ -n "$volume" ] || continue
    initialize_runtime_volume "$volume"
  done <<< "$volumes"
}

write_preparation_config() {
  upsert_env_value "$ENV_FILE" FLUXOMNI_PREPARATION_CGROUP_ENABLED "$PREPARATION_ENABLED"
  local tmp
  tmp="$(mktemp)"
  if [ "$PREPARATION_ENABLED" = 1 ]; then
    download_asset docker-compose.preparation-cgroup.yml "${FLUXOMNI_DIR}/docker-compose.preparation-cgroup.yml"
    download_asset scripts/preparation-cgroup.py "${FLUXOMNI_DIR}/preparation-cgroup.py"
    download_asset scripts/verify-preparation-compose.py "${FLUXOMNI_DIR}/verify-preparation-compose.py"
    # Downloaded code is syntax checked before any privileged invocation.
    python3 -c 'import ast,sys; [ast.parse(open(p).read()) for p in sys.argv[1:]]' "${FLUXOMNI_DIR}/preparation-cgroup.py" "${FLUXOMNI_DIR}/verify-preparation-compose.py"
    PREPARATION_HOST_ROOT="$(run_privileged python3 "${FLUXOMNI_DIR}/preparation-cgroup.py" install "$FLUXOMNI_DIR" "$runtime_uid" "$PREPARATION_CPU" "$PREPARATION_MEMORY" "$PREPARATION_TASKS")"
    local slice_dir="${PREPARATION_HOST_ROOT%/budget/workers}"
    upsert_env_value "$ENV_FILE" FLUXOMNI_PREPARATION_SLICE "${slice_dir##*/}"
    export FLUXOMNI_PREPARATION_HOST_ROOT="$PREPARATION_HOST_ROOT"
    export FLUXOMNI_PREPARATION_CPU_MILLICORES="$PREPARATION_CPU"
    export FLUXOMNI_PREPARATION_MEMORY_MIB="$PREPARATION_MEMORY"
    export FLUXOMNI_PREPARATION_TASKS="$PREPARATION_TASKS"
    # Leave an unchanged .env alone so operator lines keep their place.
    if [ "$(read_env_file_value FLUXOMNI_PREPARATION_HOST_ROOT "$ENV_FILE")" != "$PREPARATION_HOST_ROOT" ] ||
       [ "$(read_env_file_value FLUXOMNI_PREPARATION_CPU_MILLICORES "$ENV_FILE")" != "$PREPARATION_CPU" ] ||
       [ "$(read_env_file_value FLUXOMNI_PREPARATION_MEMORY_MIB "$ENV_FILE")" != "$PREPARATION_MEMORY" ] ||
       [ "$(read_env_file_value FLUXOMNI_PREPARATION_TASKS "$ENV_FILE")" != "$PREPARATION_TASKS" ]; then
      awk '!/^(# SAVED_)?FLUXOMNI_PREPARATION_(CPU_MILLICORES|MEMORY_MIB|TASKS|CGROUP_ROOT|HOST_ROOT)=/' "$ENV_FILE" > "$tmp"
      mv "$tmp" "$ENV_FILE"
      upsert_env_value "$ENV_FILE" FLUXOMNI_PREPARATION_HOST_ROOT "$PREPARATION_HOST_ROOT"
      upsert_env_value "$ENV_FILE" FLUXOMNI_PREPARATION_CPU_MILLICORES "$PREPARATION_CPU"
      upsert_env_value "$ENV_FILE" FLUXOMNI_PREPARATION_MEMORY_MIB "$PREPARATION_MEMORY"
      upsert_env_value "$ENV_FILE" FLUXOMNI_PREPARATION_TASKS "$PREPARATION_TASKS"
    fi
    cat >> "${FLUXOMNI_DIR}/docker-compose.yml" <<'YAML'
      - docker-compose.preparation-cgroup.yml
YAML
  else
    # Disabled budgets are comments: env_file must not inject partial runtime
    # configuration. Retain values for an explicit later re-enable.
    awk '!/^(# SAVED_)?FLUXOMNI_PREPARATION_(CPU_MILLICORES|MEMORY_MIB|TASKS|CGROUP_ROOT|HOST_ROOT)=/' "$ENV_FILE" > "$tmp"
    mv "$tmp" "$ENV_FILE"
    [ -z "$PREPARATION_CPU" ] || printf '# SAVED_FLUXOMNI_PREPARATION_CPU_MILLICORES=%s\n' "$PREPARATION_CPU" >> "$ENV_FILE"
    [ -z "$PREPARATION_MEMORY" ] || printf '# SAVED_FLUXOMNI_PREPARATION_MEMORY_MIB=%s\n' "$PREPARATION_MEMORY" >> "$ENV_FILE"
    [ -z "$PREPARATION_TASKS" ] || printf '# SAVED_FLUXOMNI_PREPARATION_TASKS=%s\n' "$PREPARATION_TASKS" >> "$ENV_FILE"
    unset FLUXOMNI_PREPARATION_CPU_MILLICORES FLUXOMNI_PREPARATION_MEMORY_MIB FLUXOMNI_PREPARATION_TASKS FLUXOMNI_PREPARATION_CGROUP_ROOT FLUXOMNI_PREPARATION_HOST_ROOT
  fi
}

# Save the GPU choice and give the media node access to the GPU.
# @lat: [[installation#GPU encoding]]
write_gpu_config() {
  local enabled="${FLUXOMNI_MEDIA_NODE_GPU:-}" capabilities
  # Compose and later steps must read the saved value.
  unset FLUXOMNI_MEDIA_NODE_GPU FLUXOMNI_MEDIA_NODE_CAPABILITIES
  [ -n "$enabled" ] || enabled="$(read_env_file_value FLUXOMNI_MEDIA_NODE_GPU "$ENV_FILE")"
  case "$enabled" in
    '') return 0 ;;
    on|off) ;;
    *) echo 'Error: FLUXOMNI_MEDIA_NODE_GPU must be on or off.' >&2; return 1 ;;
  esac
  capabilities="$(read_env_file_value FLUXOMNI_MEDIA_NODE_CAPABILITIES "$ENV_FILE" | tr ',' '\n' | awk 'NF && !/^ *gpu_transcode *$/' | paste -sd, -)"
  if [ "$enabled" = on ]; then
    download_asset docker-compose.gpu.yml "${FLUXOMNI_DIR}/docker-compose.gpu.yml"
    printf '      - docker-compose.gpu.yml\n' >> "${FLUXOMNI_DIR}/docker-compose.yml"
    capabilities="${capabilities:+$capabilities,}gpu_transcode"
  else
    rm -f "${FLUXOMNI_DIR}/docker-compose.gpu.yml"
  fi
  upsert_env_value "$ENV_FILE" FLUXOMNI_MEDIA_NODE_GPU "$enabled"
  upsert_env_value "$ENV_FILE" FLUXOMNI_MEDIA_NODE_CAPABILITIES "$capabilities"
}

# Save the Node forwarding port and publish it. Without a port nothing is published.
# @lat: [[installation#Node forwarding port]]
write_forwarding_config() {
  local port="${FLUXOMNI_MEDIA_NODE_FORWARDING_PORT:-}" private_ip="${FLUXOMNI_FORWARDING_PRIVATE_IP:-}"
  local overlay="${FLUXOMNI_DIR}/compose.node-forwarding.yml"
  # Compose and later steps must read the saved values.
  unset FLUXOMNI_MEDIA_NODE_FORWARDING_PORT FLUXOMNI_FORWARDING_PRIVATE_IP
  [ -n "$REQUESTED_FORWARDING_PRIVATE_IP" ] || private_ip="$(read_env_file_value FLUXOMNI_FORWARDING_PRIVATE_IP "$ENV_FILE")"
  [ -n "$REQUESTED_MEDIA_NODE_FORWARDING" ] || port="$(read_env_file_value FLUXOMNI_MEDIA_NODE_FORWARDING_PORT "$ENV_FILE")"
  [ "$port" != off ] || port=""
  MEDIA_NODE_FORWARDING_PORT="$port"
  if [ -n "$port" ]; then
    if ! [[ "$port" =~ ^[1-9][0-9]{0,4}$ ]] || [ "$port" -gt 65535 ]; then
      echo 'Error: FLUXOMNI_MEDIA_NODE_FORWARDING_PORT (Node forwarding port) must be a port from 1 to 65535, or off.' >&2
      return 1
    fi
    if [ -z "$MEDIA_NODE_PUBLIC_HOST_DEFAULT" ] && [ -z "$private_ip" ]; then
      echo 'Error: the Node forwarding port needs FLUXOMNI_MEDIA_NODE_PUBLIC_HOST, the address that other nodes can reach.' >&2
      return 1
    fi
    # The node advertises this port, so host and container use the same number.
    printf 'services:\n  media-node:\n    ports:\n      - "%s:%s"\n' "$port" "$port" > "$overlay"
    printf '      - compose.node-forwarding.yml\n' >> "${FLUXOMNI_DIR}/docker-compose.yml"
  else
    rm -f "$overlay"
  fi
  upsert_env_value "$ENV_FILE" FLUXOMNI_MEDIA_NODE_FORWARDING_PORT "$port"
  if [ -n "$private_ip" ] || [ -n "$REQUESTED_FORWARDING_PRIVATE_IP" ]; then
    upsert_env_value "$ENV_FILE" FLUXOMNI_FORWARDING_PRIVATE_IP "$private_ip"
  fi
}

# Ask the driver from a container without data. This runs before the new configuration is final.
verify_gpu_access() {
  [ "$(read_env_file_value FLUXOMNI_MEDIA_NODE_GPU "$ENV_FILE")" = on ] || return 0
  local image
  image="$("${DOCKER_CMD[@]}" compose config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["media-node"]["image"])')"
  if ! "${DOCKER_CMD[@]}" run --rm --gpus all --network none -e NVIDIA_DRIVER_CAPABILITIES=utility --entrypoint nvidia-smi "$image" -L; then
    echo 'Error: Docker cannot use an NVIDIA GPU. Install the NVIDIA driver and the NVIDIA Container Toolkit, then retry, or use --gpu off.' >&2
    return 1
  fi
}

# @lat: [[installation#Preparation Compose enforcement]]
# Garage object storage for artifact backends. Fresh full installs enable it
# by default; upgrades keep it off unless enabled. Only full
# installs have a control-plane to configure, so media-node installs refuse an
# explicit enable.
configure_object_storage() {
  local enabled saved_garage
  saved_garage="$(read_env_file_value FLUXOMNI_OBJECT_STORAGE_ENABLED "$ENV_FILE")"
  enabled="$saved_garage"
  [ -n "${FLUXOMNI_OBJECT_STORAGE_ENABLED:-}" ] && enabled="$FLUXOMNI_OBJECT_STORAGE_ENABLED"
  case "${FLUXOMNI_UPGRADE_GARAGE:-}" in
    on) enabled=1 ;;
    off) enabled=0 ;;
    "") ;;
    *) echo 'Error: FLUXOMNI_UPGRADE_GARAGE must be on or off.' >&2; return 1 ;;
  esac
  if [ -n "$CAPACITY_UPGRADE_MODE" ]; then
    case "$enabled" in 1|true) ;; *) enabled=0 ;; esac
  fi
  if [ "$FLUXOMNI_INSTALL_TARGET" != "full" ]; then
    if [ "$enabled" = 1 ] || [ "$enabled" = true ]; then
      echo 'Error: object storage requires a full install with a control-plane.' >&2
      return 1
    fi
    return 0
  fi
  local external="${FLUXOMNI_DIR}/object-storage/external.env"
  if [ -f "$external" ]; then
    if [ "${FLUXOMNI_UPGRADE_GARAGE:-}" = on ] || [ -f "${FLUXOMNI_DIR}/object-storage/config.toml" ] || [ "${FLUXOMNI_OBJECT_STORAGE_ENABLED:-}" = 1 ]; then
      echo 'Error: external S3 and Garage cannot be active together.' >&2
      return 1
    fi
    python3 - "$external" <<'PYTHON' || return 1
import os, stat, sys
p = sys.argv[1]
st = os.lstat(p)
if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077:
    sys.exit("Error: external.env must be a private regular file (0600).")
values = dict(line.rstrip().partition("=")[::2] for line in open(p))
if set(values) != {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_EC2_METADATA_DISABLED", "FLUXOMNI_STORAGE_BACKEND"} or not all(values.values()) or "endpoint_url=https://" not in values["FLUXOMNI_STORAGE_BACKEND"]:
    sys.exit("Error: configure external S3 with fluxomnictl configure-s3.")
PYTHON
    cat > "${FLUXOMNI_DIR}/compose.external-s3.yml" <<'YAML'
services:
  control-plane:
    env_file:
      - ./object-storage/external.env
    environment:
      AWS_REQUEST_CHECKSUM_CALCULATION: WHEN_REQUIRED
YAML
    if ! grep -q 'compose.external-s3.yml' "${FLUXOMNI_DIR}/docker-compose.yml"; then
      printf '      - compose.external-s3.yml\n' >> "${FLUXOMNI_DIR}/docker-compose.yml"
    fi
    upsert_env_value "$ENV_FILE" FLUXOMNI_OBJECT_STORAGE_ENABLED 0
    upsert_env_value "$ENV_FILE" FLUXOMNI_EXTERNAL_S3 1
    return 0
  elif [ "$(read_env_file_value FLUXOMNI_EXTERNAL_S3 "$ENV_FILE")" = 1 ]; then
    echo 'Error: missing object-storage/external.env. Restore it before upgrading.' >&2
    return 1
  fi
  case "$enabled" in
    0|false)
      if [ "$saved_garage" = 1 ] || [ "$saved_garage" = true ] || [ -f "$FLUXOMNI_DIR/object-storage/config.toml" ]; then
        python3 "$CAPACITY_HELPER" check-garage --database "${CAPACITY_DATABASE:-}" || return 1
        export FLUXOMNI_UPGRADE_GARAGE=off
      fi
      # Disabled: drop the include and persist that choice so later verification
      # does not still expect Garage services.
      if [ -f "${FLUXOMNI_DIR}/docker-compose.yml" ]; then
        local tmp
        tmp="$(mktemp)"
        awk '!/docker-compose\.object-storage\.yml/' "${FLUXOMNI_DIR}/docker-compose.yml" > "$tmp"
        mv "$tmp" "${FLUXOMNI_DIR}/docker-compose.yml"
      fi
      upsert_env_value "$ENV_FILE" FLUXOMNI_OBJECT_STORAGE_ENABLED 0
      return 0
      ;;
    *)
      download_asset docker-compose.object-storage.yml "${FLUXOMNI_DIR}/docker-compose.object-storage.yml"
      mkdir -p "${FLUXOMNI_DIR}/scripts"
      download_asset scripts/object-storage.py "${FLUXOMNI_DIR}/scripts/object-storage.py"
      # Downloaded code is syntax checked before it runs.
      python3 -c 'import ast,sys; ast.parse(open(sys.argv[1]).read())' "${FLUXOMNI_DIR}/scripts/object-storage.py"
      # Honor operator-preconfigured bucket and quota values instead of defaults.
      local init_args=(--dir "$FLUXOMNI_DIR")
      local requested_bucket requested_quota_size requested_quota_objects
      requested_bucket="$(read_env_file_value FLUXOMNI_OBJECT_STORAGE_BUCKET "$ENV_FILE")"
      [ -n "${FLUXOMNI_OBJECT_STORAGE_BUCKET:-}" ] && requested_bucket="$FLUXOMNI_OBJECT_STORAGE_BUCKET"
      requested_quota_size="$(read_env_file_value FLUXOMNI_OBJECT_STORAGE_QUOTA_SIZE "$ENV_FILE")"
      [ -n "${FLUXOMNI_OBJECT_STORAGE_QUOTA_SIZE:-}" ] && requested_quota_size="$FLUXOMNI_OBJECT_STORAGE_QUOTA_SIZE"
      requested_quota_objects="$(read_env_file_value FLUXOMNI_OBJECT_STORAGE_QUOTA_OBJECTS "$ENV_FILE")"
      [ -n "${FLUXOMNI_OBJECT_STORAGE_QUOTA_OBJECTS:-}" ] && requested_quota_objects="$FLUXOMNI_OBJECT_STORAGE_QUOTA_OBJECTS"
      [ -n "$requested_bucket" ] && init_args+=(--bucket "$requested_bucket")
      [ -n "$requested_quota_size" ] && init_args+=(--quota-size "$requested_quota_size")
      [ -n "$requested_quota_objects" ] && init_args+=(--quota-objects "$requested_quota_objects")
      python3 "${FLUXOMNI_DIR}/scripts/object-storage.py" init "${init_args[@]}"
      # Persist the selected data directory so later compose runs reuse it.
      local requested_data_dir
      requested_data_dir="$(read_env_file_value FLUXOMNI_OBJECT_STORAGE_DATA_DIR "$ENV_FILE")"
      [ -n "${FLUXOMNI_OBJECT_STORAGE_DATA_DIR:-}" ] && requested_data_dir="$FLUXOMNI_OBJECT_STORAGE_DATA_DIR"
      upsert_env_value "$ENV_FILE" FLUXOMNI_OBJECT_STORAGE_DATA_DIR "${requested_data_dir:-./data/garage}"
      local line
      while IFS= read -r line; do
        upsert_env_value "$ENV_FILE" "${line%%=*}" "${line#*=}"
      done < <(python3 "${FLUXOMNI_DIR}/scripts/object-storage.py" env --dir "$FLUXOMNI_DIR")
      upsert_env_value "$ENV_FILE" FLUXOMNI_OBJECT_STORAGE_ENABLED 1
      if ! grep -q 'docker-compose.object-storage.yml' "${FLUXOMNI_DIR}/docker-compose.yml"; then
        printf '      - docker-compose.object-storage.yml\n' >> "${FLUXOMNI_DIR}/docker-compose.yml"
      fi
      echo "Object storage enabled: Garage overlay included, scoped key generated in object-storage/."
      ;;
  esac
}

verify_preparation_compose() {
  if [ "$PREPARATION_ENABLED" = 1 ]; then
    "${DOCKER_CMD[@]}" compose config --format json | python3 "${FLUXOMNI_DIR}/verify-preparation-compose.py" "$PREPARATION_HOST_ROOT" "$PREPARATION_CPU" "$PREPARATION_MEMORY" "$PREPARATION_TASKS" "$runtime_user"
  elif "${DOCKER_CMD[@]}" compose config | grep -Eq '^ +FLUXOMNI_PREPARATION_(CGROUP_ROOT|CPU_MILLICORES|MEMORY_MIB|TASKS):'; then
    echo 'Error: preparation is disabled but Compose overrides inject runtime preparation settings.' >&2
    return 1
  fi
}

verify_preparation_runtime() {
  [ "$PREPARATION_ENABLED" = 1 ] || return 0
  # The runtime exclusively writes these limits after initialization. No helper
  # writes them. Fail if the image lacks support or initialization was rejected.
  # shellcheck disable=SC2016
  "${DOCKER_CMD[@]}" compose exec -T media-node sh -c '
    root=$FLUXOMNI_PREPARATION_CGROUP_ROOT
    [ "$(stat -fc %T "$root")" = cgroup2fs ] &&
    [ "$(cat "$root/cpu.max")" = "$((FLUXOMNI_PREPARATION_CPU_MILLICORES * 100)) 100000" ] &&
    [ "$(cat "$root/memory.max")" = "$((FLUXOMNI_PREPARATION_MEMORY_MIB * 1024 * 1024))" ] &&
    [ "$(cat "$root/memory.swap.max")" = 0 ] &&
    [ "$(cat "$root/memory.oom.group")" = 1 ] &&
    [ "$(cat "$root/pids.max")" = "$FLUXOMNI_PREPARATION_TASKS" ]
  ' || { echo 'Error: preparation limits were not enforced; check image support and Fleet diagnostics.' >&2; return 1; }
  local started logs
  started="$("${DOCKER_CMD[@]}" inspect -f '{{.State.StartedAt}}' "$MEDIA_NODE_CONTAINER_NAME")"
  logs="$("${DOCKER_CMD[@]}" logs --since "$started" "$MEDIA_NODE_CONTAINER_NAME" 2>&1)"
  if [[ "$logs" != *'Preparation isolation enforced'* || "$logs" == *'Preparation isolation unavailable'* ]]; then
    echo 'Error: current media-node startup did not confirm preparation enforcement; check image support and Fleet diagnostics.' >&2
    return 1
  fi
  echo "Preparation budget: ${PREPARATION_CPU} millicores, ${PREPARATION_MEMORY} MiB, ${PREPARATION_TASKS} threads"
}

# Install the admin tool on PATH. A missing asset on an older release is only a warning.
# @lat: [[installation#Media-node file limits]]
ensure_media_node_file_limits() {
  local compose_file="$1"
  local install_dir
  install_dir="$(dirname "$compose_file")"

  # Let Compose merge defaults beneath the original YAML, including flow maps
  # and aliases. Keep interpolation and relative paths intact for future runs.
  mv "$compose_file" "${install_dir}/compose.release.yml"
  cat > "${install_dir}/compose.defaults.yml" <<'YAML'
services:
  media-node:
    ulimits:
      nofile:
        soft: 65536
        hard: 65536
YAML
  cat > "$compose_file" <<'YAML'
include:
  - path:
      - compose.defaults.yml
      - compose.release.yml
YAML
}

verify_media_node_file_limit() {
  # SRS reserves 128 descriptors in addition to max_connections=1000.
  # shellcheck disable=SC2016 # Evaluate ulimit inside the container.
  if ! "${DOCKER_CMD[@]}" compose exec -T media-node sh -c 'limit=$(ulimit -Sn); [ "$limit" = unlimited ] || [ "$limit" -ge 1128 ]'; then
    echo "Error: media-node requires at least 1128 open files for SRS." >&2
    echo "Set media-node ulimits.nofile soft/hard to 65536 in Compose, check overrides, and recreate the container." >&2
    return 1
  fi
}

compose_services() {
  "${DOCKER_CMD[@]}" compose config --services
}

assert_compose_services_match_target() {
  local services

  services="$(compose_services)"

  if [ "$FLUXOMNI_INSTALL_TARGET" = "media-node" ]; then
    if printf '%s\n' "$services" | grep -qx 'control-plane'; then
      echo "Error: media-node installs must not include a control-plane service." >&2
      exit 1
    fi
    if ! printf '%s\n' "$services" | grep -qx 'media-node'; then
      echo "Error: media-node installs must include a media-node service." >&2
      exit 1
    fi
    return
  fi

  if ! printf '%s\n' "$services" | grep -qx 'frontend' ||
    ! printf '%s\n' "$services" | grep -qx 'control-plane' ||
    ! printf '%s\n' "$services" | grep -qx 'media-node'; then
    echo "Error: full installs must include frontend, control-plane, and media-node services." >&2
    exit 1
  fi
}

parse_http_endpoint() {
  local endpoint="$1"
  local authority host port

  authority="${endpoint#*://}"
  authority="${authority%%/*}"
  case "$endpoint" in
    https://*) port="443" ;;
    *) port="80" ;;
  esac

  if [[ "$authority" == \[*\]:* ]]; then
    host="${authority%%]*}"
    host="${host#[}"
    port="${authority##*\]:}"
  elif [[ "$authority" == \[*\] ]]; then
    host="${authority#[}"
    host="${host%]}"
  elif [[ "$authority" == *:* ]]; then
    host="${authority%:*}"
    port="${authority##*:}"
  else
    host="$authority"
  fi

  printf '%s\n%s\n' "$host" "$port"
}

probe_tcp_endpoint() {
  local host="$1"
  local port="$2"
  local normalized_host="$host"

  normalized_host="${normalized_host#[}"
  normalized_host="${normalized_host%]}"

  if command -v nc >/dev/null 2>&1; then
    nc -z -w 3 "$normalized_host" "$port" >/dev/null 2>&1
    return
  fi

  if command -v timeout >/dev/null 2>&1; then
    timeout 3 bash -lc ">/dev/tcp/${normalized_host}/${port}" >/dev/null 2>&1
    return
  fi

  return 2
}

preflight_media_node_connectivity() {
  local endpoint="$1"
  local host port
  local parsed

  mapfile -t parsed < <(parse_http_endpoint "$endpoint")
  host="${parsed[0]}"
  port="${parsed[1]}"

  if probe_tcp_endpoint "$host" "$port"; then
    echo "Verified control-plane RPC reachability at ${endpoint}"
    return
  fi

  if [ "$?" -eq 2 ]; then
    echo "Skipping control-plane RPC preflight because neither nc nor timeout is available."
    return
  fi

  echo "Error: could not connect to the control-plane RPC endpoint at ${endpoint}." >&2
  exit 1
}

container_health_status() {
  local container_name="$1"

  "${DOCKER_CMD[@]}" inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$container_name" 2>/dev/null || printf 'missing\n'
}

wait_for_container_ready() {
  local container_name="$1"
  local label="$2"
  local timeout_secs="${3:-90}"
  local deadline status

  deadline=$((SECONDS + timeout_secs))

  while [ "$SECONDS" -lt "$deadline" ]; do
    status="$(container_health_status "$container_name")"
    case "$status" in
      healthy|running)
        return 0
        ;;
      exited|dead|missing)
        echo "Error: ${label} container is not running (status: ${status})." >&2
        return 1
        ;;
    esac
    sleep 2
  done

  echo "Error: timed out waiting for ${label} to become ready." >&2
  return 1
}

wait_for_media_node_registration() {
  local container_name="$1"
  local timeout_secs="${2:-90}"
  local deadline started_at logs
  deadline=$((SECONDS + timeout_secs))
  while [ "$SECONDS" -lt "$deadline" ]; do
    started_at=$("${DOCKER_CMD[@]}" inspect --format '{{.State.StartedAt}}' "$container_name") || return 1
    [ -n "$started_at" ] || return 1
    logs=$("${DOCKER_CMD[@]}" logs --since "$started_at" "$container_name" 2>&1) || return 1
    if [[ "$logs" == *"HLS ownership ledger belongs to a different storage root"* ]]; then
      echo "Error: HLS cache belongs to another directory. Follow the backup recovery guide." >&2
      return 1
    fi
    if [[ "$logs" == *"Registered media node with control plane"* ]]; then
      sleep 2
      if [ "$started_at" = "$("${DOCKER_CMD[@]}" inspect --format '{{.State.StartedAt}}' "$container_name")" ] &&
         wait_for_container_ready "$container_name" "media-node" 3; then
        return 0
      fi
    fi
    sleep 2
  done

  echo "Error: media node did not confirm registration with the control plane within ${timeout_secs}s." >&2
  return 1
}

print_recent_service_logs() {
  local service="$1"

  echo
  echo "Recent ${service} logs:"
  "${DOCKER_CMD[@]}" compose logs --tail=80 "$service" || true
}

# @lat: [[installation#Capacity maintenance selection]]
validate_capacity_maintenance() {
  if [ "${FLUXOMNI_CAPACITY_UPGRADE_STOPPED+x}" = x ] ||
     { [ -f "${FLUXOMNI_DIR}/.env" ] && grep -Eq '^FLUXOMNI_CAPACITY_UPGRADE_STOPPED=' "${FLUXOMNI_DIR}/.env"; }; then
    echo 'Error: remove the raw FLUXOMNI_CAPACITY_UPGRADE_STOPPED acknowledgement. Use the explicit maintenance mode.' >&2
    exit 1
  fi
  if [ -n "$CAPACITY_UPGRADE_MODE" ] && { [ -n "${COMPOSE_PROFILES:-}" ] || [ -n "${COMPOSE_FILE:-}" ]; }; then
    echo 'Error: maintenance requires the default Compose bundle with automatic updates disabled.' >&2
    exit 1
  fi
  case "$CAPACITY_UPGRADE_MODE" in
    '')
      if [ -f "${FLUXOMNI_DIR}/.env" ]; then
        if [ -f "${FLUXOMNI_DIR}/.install-pending" ] && [ ! -L "${FLUXOMNI_DIR}/.install-pending" ] &&
           [ "$(cat "${FLUXOMNI_DIR}/.install-pending")" = "v1:${FLUXOMNI_INSTALL_TARGET}" ]; then
          FRESH_RETRY=1
        else
          echo 'Error: existing installs require --capacity-upgrade initial, drained, or node. Read the capacity upgrade guide before stopping execution.' >&2
          if [ -n "${REQUESTED_PREPARATION_ENABLED}${REQUESTED_PREPARATION_CPU}${REQUESTED_PREPARATION_MEMORY}${REQUESTED_PREPARATION_TASKS}" ]; then
            echo 'To change preparation limits, rerun with the budgets and a maintenance mode.' >&2
            echo 'Full install: bash install.sh full --capacity-upgrade drained' >&2
            echo 'Standalone node: bash install.sh media-node --capacity-upgrade node --confirm-control-plane-ready' >&2
            echo 'Check the host first: fluxomnictl preparation check' >&2
            echo 'If that command is missing, run: bash install.sh tools' >&2
          fi
          exit 1
        fi
      fi
      [ "$EXECUTION_STOPPED_CONFIRMED" = 0 ] && [ "$NODE_READY_CONFIRMED" = 0 ] || { usage; exit 1; }
      ;;
    initial)
      [ "$FLUXOMNI_INSTALL_TARGET" = full ] && [ "$EXECUTION_STOPPED_CONFIRMED" = 1 ] && [ "$NODE_READY_CONFIRMED" = 0 ] || {
        echo 'Error: initial full-stack upgrade requires --confirm-execution-stopped. Stop every external execution container and its automatic updater first.' >&2
        exit 1
      }
      ;;
    drained)
      [ "$FLUXOMNI_INSTALL_TARGET" = full ] && [ "$EXECUTION_STOPPED_CONFIRMED" = 0 ] && [ "$NODE_READY_CONFIRMED" = 0 ] || { usage; exit 1; }
      ;;
    node)
      [ "$FLUXOMNI_INSTALL_TARGET" = media-node ] && [ "$NODE_READY_CONFIRMED" = 1 ] && [ "$EXECUTION_STOPPED_CONFIRMED" = 0 ] || {
        echo 'Error: standalone update requires --confirm-control-plane-ready after the remote control plane has verified the initial shutdown boundary, or this node has drained to zero reservations.' >&2
        exit 1
      }
      ;;
    *) usage; exit 1 ;;
  esac
}

load_capacity_helper() {
  require_cmd python3
  CAPACITY_HELPER="$(mktemp)"
  # Use the helper beside this runtime or from its resolved asset source.
  local local_helper
  local_helper="$(dirname -- "${BASH_SOURCE[0]}")/capacity-upgrade.py"
  if [ -f "$local_helper" ]; then
    cp "$local_helper" "$CAPACITY_HELPER"
  else
    curl -fsSL "${REPO_RAW}/scripts/capacity-upgrade.py" -o "$CAPACITY_HELPER"
  fi
}

prepare_capacity_maintenance() {
  [ -n "$CAPACITY_UPGRADE_MODE" ] || return 0
  [ "$CAPACITY_UPGRADE_MODE" != node ] || return 0
  load_capacity_helper
  if ! CAPACITY_DATABASE=$(cd "$FLUXOMNI_DIR" && python3 "$CAPACITY_HELPER" preflight --mode "$CAPACITY_UPGRADE_MODE" --docker "${DOCKER_CMD[@]}"); then
    rm -f "$CAPACITY_HELPER"
    exit 1
  fi
}

verify_fresh_retry() {
  [ "$FRESH_RETRY" = 1 ] || return 0
  load_capacity_helper
  if ! (cd "$FLUXOMNI_DIR" && python3 "$CAPACITY_HELPER" fresh-preflight --target "$FLUXOMNI_INSTALL_TARGET" --docker "${DOCKER_CMD[@]}"); then
    rm -f "$CAPACITY_HELPER"
    exit 1
  fi
}

other_install_hint() {
  local other target
  for target in full media-node; do
    [ "$target" != "$FLUXOMNI_INSTALL_TARGET" ] || continue
    if [ "$target" = media-node ]; then other="$HOME/fluxomni-media-node"; else other="$HOME/fluxomni"; fi
    if [ "$other" != "$FLUXOMNI_DIR" ] && [ -f "$other/.env" ] && [ -f "$other/docker-compose.yml" ]; then
      echo "A ${target} install exists at ${other}. Run the installer with: install.sh ${target} ..." >&2
    fi
  done
}

stop_capacity_updater() {
  [ -n "$CAPACITY_UPGRADE_MODE" ] || [ "$FRESH_RETRY" = 1 ] || return 0
  if [ -n "${DOCKER_HOST:-}" ] || [ -n "${COMPOSE_FILE:-}" ] || [ -n "${COMPOSE_PROFILES:-}" ]; then
    echo 'Error: maintenance requires the local default Compose bundle.' >&2
    exit 1
  fi
  local current_context docker_endpoint
  current_context=$("${DOCKER_CMD[@]}" context show)
  docker_endpoint=$("${DOCKER_CMD[@]}" context inspect "$current_context" --format '{{.Endpoints.docker.Host}}')
  case "$docker_endpoint" in
    unix://*) ;;
    *) echo 'Error: maintenance requires a local Docker daemon.' >&2; exit 1 ;;
  esac
  [ -f "${FLUXOMNI_DIR}/.env" ] && [ -f "${FLUXOMNI_DIR}/docker-compose.yml" ] || {
    echo "Error: maintenance requires an existing installation. Checked ${FLUXOMNI_DIR}: it needs .env and docker-compose.yml." >&2
    other_install_hint
    exit 1
  }
  # Read the existing bundle before helper download, ledger inspection or pull.
  # Explicit profile selection also sees updaters from older opt-in deployments.
  local services
  services=$(cd "$FLUXOMNI_DIR" && "${DOCKER_CMD[@]}" compose --profile auto-update config --services)
  if printf '%s\n' "$services" | awk '$0 == "watchtower" { found = 1 } END { exit !found }'; then
    (cd "$FLUXOMNI_DIR" && "${DOCKER_CMD[@]}" compose --profile auto-update stop --timeout 30 watchtower)
  fi
}

echo "Installing Fluxomni (${FLUXOMNI_INSTALL_TARGET}) to ${FLUXOMNI_DIR}"

validate_install_target
if [ -n "$admin_input" ] && { [ "$FLUXOMNI_INSTALL_TARGET" != full ] || [ -n "$CAPACITY_UPGRADE_MODE" ]; }; then
  echo 'Error: password setup requires a fresh full install.' >&2
  exit 1
fi
validate_capacity_maintenance
require_cmd curl
require_cmd awk

if [ "$WITH_INITIAL_UPGRADE" = "1" ]; then
  echo "Running initial system upgrade..."
  run_privileged apt-get -qy update
  run_privileged apt-get -qy upgrade
fi

install_docker_if_missing


configure_docker_access

CANDIDATE_ENV_FILE="${FLUXOMNI_DIR}/.env"
resolve_preparation_config
EXISTING_FLUXOMNI_VERSION="$(read_env_file_value "FLUXOMNI_VERSION" "$CANDIDATE_ENV_FILE")"
FLUXOMNI_VERSION_REQUESTED="${REQUESTED_FLUXOMNI_VERSION:-${EXISTING_FLUXOMNI_VERSION:-latest}}"
FLUXOMNI_VERSION="$(normalize_fluxomni_version "$FLUXOMNI_VERSION_REQUESTED")"

if [ "$FLUXOMNI_VERSION_REQUESTED" != "$FLUXOMNI_VERSION" ]; then
  echo "Note: normalizing version '$FLUXOMNI_VERSION_REQUESTED' to '$FLUXOMNI_VERSION'."
fi

REPO_RAW="$(resolve_repo_raw)"
COMPOSE_ASSET="$(compose_asset_name)"

if ! "${DOCKER_CMD[@]}" compose version --short 2>/dev/null |
  awk -F. '{ sub(/^v/, "", $1); if ($1 > 2 || ($1 == 2 && $2 >= 20)) supported = 1 } END { exit !supported }'; then
  echo "Error: Docker Compose 2.20.0 or newer is required."
  echo "Install instructions: https://docs.docker.com/compose/install/"
  exit 1
fi

runtime_identity
MIGRATING_SERVER=0
mkdir -p "$FLUXOMNI_DIR"

if [ -e "$FLUXOMNI_DIR/.storage-migration-pending" ]; then
  echo "Error: recover the interrupted storage migration before upgrading." >&2
  exit 1
fi
if [ -e "$FLUXOMNI_DIR/.migration-pending" ]; then
  echo "Error: recover the interrupted migration before retrying. See .migration-pending." >&2
  exit 1
fi
stop_capacity_updater
verify_fresh_retry
prepare_capacity_maintenance
if [ "$(id -u)" = 0 ] && [ -f "$CANDIDATE_ENV_FILE" ] && ! grep -q ^FLUXOMNI_RUNTIME_UID= "$CANDIDATE_ENV_FILE"; then
  case "$FLUXOMNI_INSTALL_TARGET:$CAPACITY_UPGRADE_MODE" in
    full:drained|media-node:node) ;;
    *) echo "Error: existing root installations need drained or node maintenance." >&2; exit 1 ;;
  esac
  for setting in $(compgen -e); do
    [[ "$setting" == FLUXOMNI_* ]] || continue
    case "$setting" in
      FLUXOMNI_DIR|FLUXOMNI_VERSION|FLUXOMNI_REPO_RAW|FLUXOMNI_SELFHOST_REF|FLUXOMNI_SELFHOST_REPO|FLUXOMNI_INSTALL_TARGET|FLUXOMNI_INSTALL_MODE|FLUXOMNI_CTL_BIN_DIR) ;;
      *) echo "Error: migrate with saved settings first. Unset $setting." >&2; exit 1 ;;
    esac
  done
  migration=$(mktemp)
  download_asset scripts/migrate-installation.py "$migration"
  (cd "$FLUXOMNI_DIR" && python3 "$migration" "$FLUXOMNI_INSTALL_TARGET" "${CAPACITY_HELPER:-}" "$runtime_uid" "$runtime_gid")
  if [ "$FLUXOMNI_INSTALL_TARGET" = media-node ]; then rm -f "$migration"; fi
  MIGRATING_SERVER=1
fi
begin_config_transaction
if [ -z "$CAPACITY_UPGRADE_MODE" ] && [ ! -f "$CANDIDATE_ENV_FILE" ]; then
  pending_marker=$(mktemp "${FLUXOMNI_DIR}/.install-pending.XXXXXX")
  printf 'v1:%s\n' "$FLUXOMNI_INSTALL_TARGET" > "$pending_marker"
  mv "$pending_marker" "${FLUXOMNI_DIR}/.install-pending"
fi

echo "Downloading deployment files..."
download_asset "$COMPOSE_ASSET" "${FLUXOMNI_DIR}/docker-compose.yml"
download_asset ".env.example" "${FLUXOMNI_DIR}/.env.example"
download_asset "doctor.sh" "${FLUXOMNI_DIR}/doctor.sh"
chmod +x "${FLUXOMNI_DIR}/doctor.sh"
assert_install_assets_match_target "${FLUXOMNI_DIR}/docker-compose.yml" "${FLUXOMNI_DIR}/.env.example"
ensure_media_node_file_limits "${FLUXOMNI_DIR}/docker-compose.yml"

ENV_FILE="${CANDIDATE_ENV_FILE}"
HOST_IP="$(detect_host_ip)"
LEGACY_IMAGE_BASE="${LEGACY_FLUXOMNI_IMAGE:-$(read_env_file_value "FLUXOMNI_IMAGE" "$ENV_FILE")}"
FRONTEND_IMAGE_DEFAULT="$(resolve_frontend_image "$LEGACY_IMAGE_BASE")"
CONTROL_PLANE_IMAGE_DEFAULT="$(resolve_control_plane_image "$LEGACY_IMAGE_BASE")"
MEDIA_NODE_IMAGE_DEFAULT="$(resolve_media_node_image "$LEGACY_IMAGE_BASE")"

EXISTING_PUBLIC_URL="$(read_env_file_value "FLUXOMNI_PUBLIC_URL" "$ENV_FILE")"
EXISTING_PUBLIC_HOST="$(read_env_file_value "FLUXOMNI_PUBLIC_HOST" "$ENV_FILE")"
EXISTING_MEDIA_NODE_PUBLIC_HOST="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_PUBLIC_HOST" "$ENV_FILE")"
EXISTING_AUTH_TOKEN="$(read_env_file_value "FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN" "$ENV_FILE")"
EXISTING_FRONTEND_HTTP_PORT="$(read_env_file_value "FLUXOMNI_FRONTEND_HTTP_PORT" "$ENV_FILE")"
EXISTING_CONTROL_PLANE_HTTP_PORT="$(read_env_file_value "FLUXOMNI_CONTROL_PLANE_HTTP_PORT" "$ENV_FILE")"
EXISTING_CONTROL_PLANE_RPC_PORT="$(read_env_file_value "FLUXOMNI_CONTROL_PLANE_RPC_PORT" "$ENV_FILE")"
EXISTING_CONTROL_PLANE_RPC_ENDPOINT="$(read_env_file_value "FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT" "$ENV_FILE")"
EXISTING_MEDIA_NODE_ID="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_ID" "$ENV_FILE")"
EXISTING_MEDIA_NODE_NAME="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_NAME" "$ENV_FILE")"
EXISTING_MEDIA_NODE_LABELS="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_LABELS" "$ENV_FILE")"
EXISTING_MEDIA_NODE_ZONE="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_ZONE" "$ENV_FILE")"
EXISTING_MEDIA_NODE_RTMP_PORT="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_RTMP_PORT" "$ENV_FILE")"
EXISTING_MEDIA_NODE_HLS_PORT="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_HLS_PORT" "$ENV_FILE")"
EXISTING_SRS_CANDIDATE="$(read_env_file_value "FLUXOMNI_SRS_CANDIDATE" "$ENV_FILE")"
EXISTING_SRS_RTC_PORT="$(read_env_file_value "FLUXOMNI_SRS_RTC_PORT" "$ENV_FILE")"
EXISTING_MEDIA_NODE_WHIP_PORT="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_WHIP_PORT" "$ENV_FILE")"
EXISTING_MEDIA_NODE_SRT_PORT="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_SRT_PORT" "$ENV_FILE")"
EXISTING_MEDIA_NODE_SRS_CALLBACK_PORT="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_SRS_CALLBACK_PORT" "$ENV_FILE")"
EXISTING_CONTROL_PLANE_DATA_DIR="$(read_env_file_value "FLUXOMNI_CONTROL_PLANE_DATA_DIR" "$ENV_FILE")"
EXISTING_MEDIA_NODE_DATA_DIR="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_DATA_DIR" "$ENV_FILE")"
EXISTING_DVR_RETENTION_MAX_AGE_SECS="$(read_env_file_value "FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS" "$ENV_FILE")"
EXISTING_DVR_RETENTION_MAX_BYTES="$(read_env_file_value "FLUXOMNI_DVR_RETENTION_MAX_BYTES" "$ENV_FILE")"
EXISTING_DVR_RETENTION_INTERVAL_SECS="$(read_env_file_value "FLUXOMNI_DVR_RETENTION_INTERVAL_SECS" "$ENV_FILE")"

AUTH_TOKEN_DEFAULT="${FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN:-${EXISTING_AUTH_TOKEN:-}}"
PUBLIC_URL_DEFAULT="${REQUESTED_PUBLIC_URL:-${EXISTING_PUBLIC_URL:-}}"
PUBLIC_HOST_DEFAULT="${REQUESTED_PUBLIC_HOST:-${EXISTING_PUBLIC_HOST:-$HOST_IP}}"
MEDIA_NODE_PUBLIC_HOST_DEFAULT="${REQUESTED_MEDIA_NODE_PUBLIC_HOST:-${EXISTING_MEDIA_NODE_PUBLIC_HOST:-${REQUESTED_PUBLIC_HOST:-${EXISTING_PUBLIC_HOST:-$HOST_IP}}}}"
FRONTEND_HTTP_PORT_DEFAULT="${REQUESTED_FRONTEND_HTTP_PORT:-${EXISTING_FRONTEND_HTTP_PORT:-${REQUESTED_CONTROL_PLANE_HTTP_PORT:-${EXISTING_CONTROL_PLANE_HTTP_PORT:-80}}}}"
CONTROL_PLANE_RPC_PORT_DEFAULT="${REQUESTED_CONTROL_PLANE_RPC_PORT:-${EXISTING_CONTROL_PLANE_RPC_PORT:-127.0.0.1:50052}}"
MEDIA_NODE_RTMP_PORT_DEFAULT="${REQUESTED_MEDIA_NODE_RTMP_PORT:-${EXISTING_MEDIA_NODE_RTMP_PORT:-1935}}"
MEDIA_NODE_HLS_PORT_DEFAULT="${REQUESTED_MEDIA_NODE_HLS_PORT:-${EXISTING_MEDIA_NODE_HLS_PORT:-8000}}"
SRS_CANDIDATE_DEFAULT="${REQUESTED_SRS_CANDIDATE:-${EXISTING_SRS_CANDIDATE:-}}"
SRS_RTC_PORT_DEFAULT="${REQUESTED_SRS_RTC_PORT:-${EXISTING_SRS_RTC_PORT:-8000}}"
MEDIA_NODE_WHIP_PORT_DEFAULT="${REQUESTED_MEDIA_NODE_WHIP_PORT:-${EXISTING_MEDIA_NODE_WHIP_PORT:-8003}}"
MEDIA_NODE_SRT_PORT_DEFAULT="${REQUESTED_MEDIA_NODE_SRT_PORT:-${EXISTING_MEDIA_NODE_SRT_PORT:-10080}}"
MEDIA_NODE_SRS_CALLBACK_PORT_DEFAULT="${REQUESTED_MEDIA_NODE_SRS_CALLBACK_PORT:-${EXISTING_MEDIA_NODE_SRS_CALLBACK_PORT:-8081}}"
MEDIA_NODE_ID_DEFAULT="${REQUESTED_MEDIA_NODE_ID:-${EXISTING_MEDIA_NODE_ID:-}}"
MEDIA_NODE_NAME_DEFAULT="${REQUESTED_MEDIA_NODE_NAME:-${EXISTING_MEDIA_NODE_NAME:-}}"
MEDIA_NODE_LABELS_DEFAULT="${REQUESTED_MEDIA_NODE_LABELS:-${EXISTING_MEDIA_NODE_LABELS:-selfhost}}"
MEDIA_NODE_ZONE_DEFAULT="${REQUESTED_MEDIA_NODE_ZONE:-${EXISTING_MEDIA_NODE_ZONE:-local}}"
CONTROL_PLANE_DATA_DIR_DEFAULT="${REQUESTED_CONTROL_PLANE_DATA_DIR:-${EXISTING_CONTROL_PLANE_DATA_DIR:-./data}}"
MEDIA_NODE_DATA_DIR_DEFAULT="${REQUESTED_MEDIA_NODE_DATA_DIR:-${EXISTING_MEDIA_NODE_DATA_DIR:-./data}}"

if [ "$FLUXOMNI_INSTALL_TARGET" = "media-node" ]; then
  require_media_node_value "FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT" "${FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT:-${EXISTING_CONTROL_PLANE_RPC_ENDPOINT:-}}"

  CONTROL_PLANE_RPC_ENDPOINT_DEFAULT="${FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT:-${EXISTING_CONTROL_PLANE_RPC_ENDPOINT:-}}"

  if [ -z "$MEDIA_NODE_ID_DEFAULT" ]; then
    MEDIA_NODE_ID_DEFAULT="$(default_media_node_id)"
  fi

  if [ -z "$MEDIA_NODE_NAME_DEFAULT" ]; then
    MEDIA_NODE_NAME_DEFAULT="$(default_media_node_name)"
  fi

  MEDIA_NODE_PUBLIC_HOST_DEFAULT="${FLUXOMNI_MEDIA_NODE_PUBLIC_HOST-${EXISTING_MEDIA_NODE_PUBLIC_HOST:-}}"
  MEDIA_NODE_HTTP_HOST_DEFAULT="${FLUXOMNI_MEDIA_NODE_HTTP_HOST-$(read_env_file_value FLUXOMNI_MEDIA_NODE_HTTP_HOST "$ENV_FILE")}"
  MEDIA_NODE_DVR_PORT_DEFAULT="${FLUXOMNI_MEDIA_NODE_DVR_PORT:-$(read_env_file_value FLUXOMNI_MEDIA_NODE_DVR_PORT "$ENV_FILE")}"
  MEDIA_NODE_DVR_PORT_DEFAULT="${MEDIA_NODE_DVR_PORT_DEFAULT:-8004}"
  download_asset scripts/node-enrollment.sh "${FLUXOMNI_DIR}/node-enrollment.sh"
  bash -n "${FLUXOMNI_DIR}/node-enrollment.sh"
  download_asset scripts/auto-https.sh "${FLUXOMNI_DIR}/auto-https.sh"
  chmod +x "${FLUXOMNI_DIR}/auto-https.sh"
  bash -n "${FLUXOMNI_DIR}/auto-https.sh"
  source "${FLUXOMNI_DIR}/node-enrollment.sh"
  if [ -n "${FLUXOMNI_CREDENTIAL_MODE:-}" ]; then
    download_asset scripts/node-credentials.py "${FLUXOMNI_DIR}/node-credentials.py"
    python3 "${FLUXOMNI_DIR}/node-credentials.py" --node "$MEDIA_NODE_ID_DEFAULT" --endpoint "$CONTROL_PLANE_RPC_ENDPOINT_DEFAULT"
    unset FLUXOMNI_CREDENTIAL_CODE FLUXOMNI_CREDENTIAL_URL
  elif [ -f "${FLUXOMNI_DIR}/node-secrets/.credential-operation" ]; then
    echo 'Error: retry the original Fleet replacement command with its saved candidate.' >&2
    exit 1
  fi
  prepare_node_enrollment "$MEDIA_NODE_ID_DEFAULT" "$CONTROL_PLANE_RPC_ENDPOINT_DEFAULT"

  if [ ! -f "$ENV_FILE" ]; then
    cat > "$ENV_FILE" <<ENVVARS
# Created by install.sh
FLUXOMNI_VERSION=${FLUXOMNI_VERSION}
FLUXOMNI_MEDIA_NODE_IMAGE=${MEDIA_NODE_IMAGE_DEFAULT}
FLUXOMNI_MEDIA_NODE_PUBLIC_HOST=${MEDIA_NODE_PUBLIC_HOST_DEFAULT}
FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT=${CONTROL_PLANE_RPC_ENDPOINT_DEFAULT}
FLUXOMNI_MEDIA_NODE_ID=${MEDIA_NODE_ID_DEFAULT}
FLUXOMNI_MEDIA_NODE_NAME=${MEDIA_NODE_NAME_DEFAULT}
FLUXOMNI_MEDIA_NODE_LABELS=${MEDIA_NODE_LABELS_DEFAULT}
FLUXOMNI_MEDIA_NODE_ZONE=${MEDIA_NODE_ZONE_DEFAULT}
FLUXOMNI_MEDIA_NODE_RTMP_PORT=${MEDIA_NODE_RTMP_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_HLS_PORT=${MEDIA_NODE_HLS_PORT_DEFAULT}
FLUXOMNI_SRS_CANDIDATE=${SRS_CANDIDATE_DEFAULT}
FLUXOMNI_SRS_RTC_PORT=${SRS_RTC_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_WHIP_PORT=${MEDIA_NODE_WHIP_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_SRT_PORT=${MEDIA_NODE_SRT_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_SRS_CALLBACK_PORT=${MEDIA_NODE_SRS_CALLBACK_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_DATA_DIR=${MEDIA_NODE_DATA_DIR_DEFAULT}
FLUXOMNI_MEDIA_NODE_CAPABILITIES=${FLUXOMNI_MEDIA_NODE_CAPABILITIES:-}
FLUXOMNI_MEDIA_NODE_PRIVATE_NETWORK_ONLY=${FLUXOMNI_MEDIA_NODE_PRIVATE_NETWORK_ONLY:-false}
ENVVARS
    echo "Created ${FLUXOMNI_DIR}/.env"
  else
    echo "Updating existing ${FLUXOMNI_DIR}/.env for media-node mode"
  fi

  upsert_env_value "$ENV_FILE" "FLUXOMNI_VERSION" "$FLUXOMNI_VERSION"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_IMAGE" "$MEDIA_NODE_IMAGE_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_PUBLIC_HOST" "$MEDIA_NODE_PUBLIC_HOST_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT" "$CONTROL_PLANE_RPC_ENDPOINT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_ID" "$MEDIA_NODE_ID_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_NAME" "$MEDIA_NODE_NAME_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_LABELS" "$MEDIA_NODE_LABELS_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_ZONE" "$MEDIA_NODE_ZONE_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_RTMP_PORT" "$MEDIA_NODE_RTMP_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_HLS_PORT" "$MEDIA_NODE_HLS_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_SRS_CANDIDATE" "$SRS_CANDIDATE_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_SRS_RTC_PORT" "$SRS_RTC_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_WHIP_PORT" "$MEDIA_NODE_WHIP_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_SRT_PORT" "$MEDIA_NODE_SRT_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_SRS_CALLBACK_PORT" "$MEDIA_NODE_SRS_CALLBACK_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_DATA_DIR" "$MEDIA_NODE_DATA_DIR_DEFAULT"
  if [ -n "$REQUESTED_MEDIA_NODE_CAPABILITIES" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_CAPABILITIES" "$REQUESTED_MEDIA_NODE_CAPABILITIES"
  fi
  if [ -n "$REQUESTED_MEDIA_NODE_PRIVATE_NETWORK_ONLY" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_PRIVATE_NETWORK_ONLY" "$REQUESTED_MEDIA_NODE_PRIVATE_NETWORK_ONLY"
  fi

  if [ -n "$REQUESTED_MEDIA_NODE_CONTAINER_NAME" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_CONTAINER_NAME" "$REQUESTED_MEDIA_NODE_CONTAINER_NAME"
  fi
  if [ -n "$REQUESTED_WATCHTOWER_CONTAINER_NAME" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_WATCHTOWER_CONTAINER_NAME" "$REQUESTED_WATCHTOWER_CONTAINER_NAME"
  fi
  tmp_env=$(mktemp)
  awk '!/^FLUXOMNI_(CONTROL_PLANE_INTERNAL_AUTH_TOKEN|MEDIA_NODE_ENDPOINT|MEDIA_NODE_GRPC_PORT|MEDIA_NODE_GRPC_BIND)=/' "$ENV_FILE" > "$tmp_env"
  mv "$tmp_env" "$ENV_FILE"
  upsert_env_value "$ENV_FILE" FLUXOMNI_NODE_CREDENTIAL_FILE /run/fluxomni-node/credential
  upsert_env_value "$ENV_FILE" FLUXOMNI_MEDIA_NODE_HTTP_HOST "$MEDIA_NODE_HTTP_HOST_DEFAULT"
  upsert_env_value "$ENV_FILE" FLUXOMNI_MEDIA_NODE_DVR_PORT "$MEDIA_NODE_DVR_PORT_DEFAULT"
  if [ -s "${FLUXOMNI_DIR}/node-secrets/ca.crt" ]; then
    upsert_env_value "$ENV_FILE" FLUXOMNI_CONTROL_TLS_CA /run/fluxomni-node/ca.crt
  fi

else
  if [ -z "$AUTH_TOKEN_DEFAULT" ]; then
    AUTH_TOKEN_DEFAULT="$(generate_internal_auth_token)"
  fi

  if [ -z "$MEDIA_NODE_ID_DEFAULT" ]; then
    MEDIA_NODE_ID_DEFAULT="media-node-1"
  fi

  if [ -z "$MEDIA_NODE_NAME_DEFAULT" ]; then
    MEDIA_NODE_NAME_DEFAULT="Media Node 1"
  fi

  if [ ! -f "$ENV_FILE" ]; then
    cat > "$ENV_FILE" <<ENVVARS
# Created by install.sh
FLUXOMNI_VERSION=${FLUXOMNI_VERSION}
FLUXOMNI_PUBLIC_HOST=${PUBLIC_HOST_DEFAULT}
FLUXOMNI_MEDIA_NODE_PUBLIC_HOST=${MEDIA_NODE_PUBLIC_HOST_DEFAULT}
FLUXOMNI_FRONTEND_IMAGE=${FRONTEND_IMAGE_DEFAULT}
FLUXOMNI_CONTROL_PLANE_IMAGE=${CONTROL_PLANE_IMAGE_DEFAULT}
FLUXOMNI_MEDIA_NODE_IMAGE=${MEDIA_NODE_IMAGE_DEFAULT}
FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=${AUTH_TOKEN_DEFAULT}
FLUXOMNI_FRONTEND_HTTP_PORT=${FRONTEND_HTTP_PORT_DEFAULT}
FLUXOMNI_CONTROL_PLANE_RPC_PORT=${CONTROL_PLANE_RPC_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_ID=${MEDIA_NODE_ID_DEFAULT}
FLUXOMNI_MEDIA_NODE_NAME=${MEDIA_NODE_NAME_DEFAULT}
FLUXOMNI_MEDIA_NODE_RTMP_PORT=${MEDIA_NODE_RTMP_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_HLS_PORT=${MEDIA_NODE_HLS_PORT_DEFAULT}
FLUXOMNI_SRS_CANDIDATE=${SRS_CANDIDATE_DEFAULT}
FLUXOMNI_SRS_RTC_PORT=${SRS_RTC_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_WHIP_PORT=${MEDIA_NODE_WHIP_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_SRT_PORT=${MEDIA_NODE_SRT_PORT_DEFAULT}
FLUXOMNI_MEDIA_NODE_DATA_DIR=${MEDIA_NODE_DATA_DIR_DEFAULT}
FLUXOMNI_CONTROL_PLANE_DATA_DIR=${CONTROL_PLANE_DATA_DIR_DEFAULT}
FLUXOMNI_MEDIA_NODE_CAPABILITIES=${FLUXOMNI_MEDIA_NODE_CAPABILITIES:-}
FLUXOMNI_MEDIA_NODE_PRIVATE_NETWORK_ONLY=${FLUXOMNI_MEDIA_NODE_PRIVATE_NETWORK_ONLY:-false}
ENVVARS
    echo "Created ${FLUXOMNI_DIR}/.env"
  else
    echo "Updating existing ${FLUXOMNI_DIR}/.env"
  fi

  upsert_env_value "$ENV_FILE" "FLUXOMNI_VERSION" "$FLUXOMNI_VERSION"
  if [ -n "$PUBLIC_URL_DEFAULT" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_PUBLIC_URL" "$PUBLIC_URL_DEFAULT"
  fi
  upsert_env_value "$ENV_FILE" "FLUXOMNI_PUBLIC_HOST" "$PUBLIC_HOST_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_PUBLIC_HOST" "$MEDIA_NODE_PUBLIC_HOST_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_FRONTEND_IMAGE" "$FRONTEND_IMAGE_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_CONTROL_PLANE_IMAGE" "$CONTROL_PLANE_IMAGE_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_IMAGE" "$MEDIA_NODE_IMAGE_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN" "$AUTH_TOKEN_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_FRONTEND_HTTP_PORT" "$FRONTEND_HTTP_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_CONTROL_PLANE_RPC_PORT" "$CONTROL_PLANE_RPC_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_ID" "$MEDIA_NODE_ID_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_NAME" "$MEDIA_NODE_NAME_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_RTMP_PORT" "$MEDIA_NODE_RTMP_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_HLS_PORT" "$MEDIA_NODE_HLS_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_SRS_CANDIDATE" "$SRS_CANDIDATE_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_SRS_RTC_PORT" "$SRS_RTC_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_WHIP_PORT" "$MEDIA_NODE_WHIP_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_SRT_PORT" "$MEDIA_NODE_SRT_PORT_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_CONTROL_PLANE_DATA_DIR" "$CONTROL_PLANE_DATA_DIR_DEFAULT"
  upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_DATA_DIR" "$MEDIA_NODE_DATA_DIR_DEFAULT"
  DVR_RETENTION_MAX_AGE_SECS="${REQUESTED_DVR_RETENTION_MAX_AGE_SECS:-$EXISTING_DVR_RETENTION_MAX_AGE_SECS}"
  DVR_RETENTION_MAX_BYTES="${REQUESTED_DVR_RETENTION_MAX_BYTES:-$EXISTING_DVR_RETENTION_MAX_BYTES}"
  DVR_RETENTION_INTERVAL_SECS="${REQUESTED_DVR_RETENTION_INTERVAL_SECS:-$EXISTING_DVR_RETENTION_INTERVAL_SECS}"
  require_retention_integer FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS "$DVR_RETENTION_MAX_AGE_SECS"
  require_retention_integer FLUXOMNI_DVR_RETENTION_MAX_BYTES "$DVR_RETENTION_MAX_BYTES"
  require_retention_integer FLUXOMNI_DVR_RETENTION_INTERVAL_SECS "$DVR_RETENTION_INTERVAL_SECS"
  if [ -n "$DVR_RETENTION_MAX_AGE_SECS" ]; then
    upsert_env_value "$ENV_FILE" FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS "$DVR_RETENTION_MAX_AGE_SECS"
  fi
  if [ -n "$DVR_RETENTION_MAX_BYTES" ]; then
    upsert_env_value "$ENV_FILE" FLUXOMNI_DVR_RETENTION_MAX_BYTES "$DVR_RETENTION_MAX_BYTES"
  fi
  if [ -n "$DVR_RETENTION_INTERVAL_SECS" ]; then
    upsert_env_value "$ENV_FILE" FLUXOMNI_DVR_RETENTION_INTERVAL_SECS "$DVR_RETENTION_INTERVAL_SECS"
  fi
  # Persist join-command reachability settings so later runs and manual
  # compose invocations keep the node's advertised capabilities and privacy.
  if [ -n "$REQUESTED_MEDIA_NODE_CAPABILITIES" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_CAPABILITIES" "$REQUESTED_MEDIA_NODE_CAPABILITIES"
  fi
  if [ -n "$REQUESTED_MEDIA_NODE_PRIVATE_NETWORK_ONLY" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_PRIVATE_NETWORK_ONLY" "$REQUESTED_MEDIA_NODE_PRIVATE_NETWORK_ONLY"
  fi

  https_action=keep
  case "${FLUXOMNI_UPGRADE_HTTPS:-}" in
    on) https_action=on ;;
    off) https_action=off ;;
    "") [ "$WITH_AUTO_HTTPS" = 1 ] && https_action=on ;;
    *) echo 'Error: FLUXOMNI_UPGRADE_HTTPS must be on or off.' >&2; exit 1 ;;
  esac
  if [ "$https_action" != keep ] && [ "$FLUXOMNI_INSTALL_TARGET" != full ]; then
    echo 'Error: HTTPS options apply only to a full install.' >&2
    exit 1
  fi
  if [ "$https_action" = keep ] && [ -f "${FLUXOMNI_DIR}/docker-compose.https.yml" ] && [ -f "${FLUXOMNI_DIR}/Caddyfile.auto-https" ]; then
    if [ "${MIGRATING_SERVER:-0}" = 1 ]; then
      download_asset scripts/auto-https.sh "${FLUXOMNI_DIR}/auto-https.sh"
      sh "${FLUXOMNI_DIR}/auto-https.sh" compose-override "$FLUXOMNI_DIR"
    fi
    if [ -f "${FLUXOMNI_DIR}/docker-compose.yml" ] && ! grep -q 'docker-compose.https.yml' "${FLUXOMNI_DIR}/docker-compose.yml"; then
      printf '      - docker-compose.https.yml\n' >> "${FLUXOMNI_DIR}/docker-compose.yml"
    fi
  elif [ "$https_action" = off ]; then
    if [ -f "${FLUXOMNI_DIR}/docker-compose.yml" ]; then
      tmp="$(mktemp)"
      awk '!/docker-compose\.https\.yml/' "${FLUXOMNI_DIR}/docker-compose.yml" > "$tmp"
      mv "$tmp" "${FLUXOMNI_DIR}/docker-compose.yml"
    fi
    rm -f "${FLUXOMNI_DIR}/Caddyfile.auto-https" "${FLUXOMNI_DIR}/docker-compose.https.yml"
    restored_port="$(read_env_file_value FLUXOMNI_FRONTEND_HTTP_PORT_BEFORE_HTTPS "$ENV_FILE")"
    current_port="$(read_env_file_value FLUXOMNI_FRONTEND_HTTP_PORT "$ENV_FILE")"
    if [ -n "$restored_port" ]; then
      upsert_env_value "$ENV_FILE" FLUXOMNI_FRONTEND_HTTP_PORT "$restored_port"
    elif [ "$current_port" = 127.0.0.1:18080 ]; then
      upsert_env_value "$ENV_FILE" FLUXOMNI_FRONTEND_HTTP_PORT 80
    fi
    if grep -q '^FLUXOMNI_PUBLIC_URL_BEFORE_HTTPS=' "$ENV_FILE" 2>/dev/null; then
      upsert_env_value "$ENV_FILE" FLUXOMNI_PUBLIC_URL "$(read_env_file_value FLUXOMNI_PUBLIC_URL_BEFORE_HTTPS "$ENV_FILE")"
    fi
    if grep -q '^FLUXOMNI_TRUSTED_PROXY_IPS_BEFORE_HTTPS=' "$ENV_FILE" 2>/dev/null; then
      restored_proxy_ips="$(read_env_file_value FLUXOMNI_TRUSTED_PROXY_IPS_BEFORE_HTTPS "$ENV_FILE")"
      if [ -n "$restored_proxy_ips" ]; then
        upsert_env_value "$ENV_FILE" FLUXOMNI_TRUSTED_PROXY_IPS "$restored_proxy_ips"
      else
        tmp="$(mktemp)"
        awk '!/^FLUXOMNI_TRUSTED_PROXY_IPS=/' "$ENV_FILE" > "$tmp"
        mv "$tmp" "$ENV_FILE"
      fi
    fi
    echo 'Auto-HTTPS disabled: Caddy overlay removed.'
  elif [ "$https_action" = on ]; then
    download_asset scripts/auto-https.sh "${FLUXOMNI_DIR}/auto-https.sh"
    sh -n "${FLUXOMNI_DIR}/auto-https.sh"
    AUTO_HTTPS_MODE="$(sh "${FLUXOMNI_DIR}/auto-https.sh" classify "$PUBLIC_HOST_DEFAULT")"
    case "$AUTO_HTTPS_MODE" in
      domain|public-ip)
        sh "${FLUXOMNI_DIR}/auto-https.sh" render-caddyfile "$PUBLIC_HOST_DEFAULT" "${FLUXOMNI_DIR}/Caddyfile.auto-https"
        sh "${FLUXOMNI_DIR}/auto-https.sh" compose-override "${FLUXOMNI_DIR}"
        previous_port="$(read_env_file_value FLUXOMNI_FRONTEND_HTTP_PORT_BEFORE_HTTPS "$ENV_FILE")"
        if [ -z "$previous_port" ]; then
          previous_port="$(read_env_file_value FLUXOMNI_FRONTEND_HTTP_PORT "$ENV_FILE")"
          previous_port="${previous_port:-$FRONTEND_HTTP_PORT_DEFAULT}"
          upsert_env_value "$ENV_FILE" FLUXOMNI_FRONTEND_HTTP_PORT_BEFORE_HTTPS "$previous_port"
        fi
        if ! grep -q '^FLUXOMNI_PUBLIC_URL_BEFORE_HTTPS=' "$ENV_FILE" 2>/dev/null; then
          upsert_env_value "$ENV_FILE" FLUXOMNI_PUBLIC_URL_BEFORE_HTTPS "$(read_env_file_value FLUXOMNI_PUBLIC_URL "$ENV_FILE")"
        fi
        if ! grep -q '^FLUXOMNI_TRUSTED_PROXY_IPS_BEFORE_HTTPS=' "$ENV_FILE" 2>/dev/null; then
          upsert_env_value "$ENV_FILE" FLUXOMNI_TRUSTED_PROXY_IPS_BEFORE_HTTPS "$(read_env_file_value FLUXOMNI_TRUSTED_PROXY_IPS "$ENV_FILE")"
        fi
        PUBLIC_URL_DEFAULT="https://$PUBLIC_HOST_DEFAULT"
        upsert_env_value "$ENV_FILE" "FLUXOMNI_PUBLIC_URL" "$PUBLIC_URL_DEFAULT"
        upsert_env_value "$ENV_FILE" "FLUXOMNI_TRUSTED_PROXY_IPS" "127.0.0.1"
        upsert_env_value "$ENV_FILE" "FLUXOMNI_FRONTEND_HTTP_PORT" "127.0.0.1:18080"
        if ! grep -q 'docker-compose.https.yml' "${FLUXOMNI_DIR}/docker-compose.yml"; then
          printf '      - docker-compose.https.yml\n' >> "${FLUXOMNI_DIR}/docker-compose.yml"
        fi
        echo "Auto-HTTPS: ${AUTO_HTTPS_MODE} ${PUBLIC_HOST_DEFAULT} -> https://${PUBLIC_HOST_DEFAULT} (Caddy on 80/443)"
        ;;
      local)
        if [ "${FLUXOMNI_UPGRADE_HTTPS:-}" = on ]; then
          echo "Error: ${PUBLIC_HOST_DEFAULT} is not a public address; HTTPS stays off." >&2
          exit 1
        fi
        rm -f "${FLUXOMNI_DIR}/Caddyfile.auto-https" "${FLUXOMNI_DIR}/docker-compose.https.yml"
        echo "Auto-HTTPS: ${PUBLIC_HOST_DEFAULT} is not a public address; staying on HTTP."
        ;;
    esac
  fi

  if [ -n "$REQUESTED_FRONTEND_CONTAINER_NAME" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_FRONTEND_CONTAINER_NAME" "$REQUESTED_FRONTEND_CONTAINER_NAME"
  fi
  if [ -n "$REQUESTED_CONTROL_PLANE_CONTAINER_NAME" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_CONTROL_PLANE_CONTAINER_NAME" "$REQUESTED_CONTROL_PLANE_CONTAINER_NAME"
  fi
  if [ -n "$REQUESTED_MEDIA_NODE_CONTAINER_NAME" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_MEDIA_NODE_CONTAINER_NAME" "$REQUESTED_MEDIA_NODE_CONTAINER_NAME"
  fi
  if [ -n "$REQUESTED_WATCHTOWER_CONTAINER_NAME" ]; then
    upsert_env_value "$ENV_FILE" "FLUXOMNI_WATCHTOWER_CONTAINER_NAME" "$REQUESTED_WATCHTOWER_CONTAINER_NAME"
  fi
fi

upsert_env_value "$ENV_FILE" FLUXOMNI_RUNTIME_UID "$runtime_uid"
upsert_env_value "$ENV_FILE" FLUXOMNI_RUNTIME_GID "$runtime_gid"
write_preparation_config
write_gpu_config || exit 1
write_forwarding_config || exit 1
configure_object_storage || exit 1
if [ "$FLUXOMNI_INSTALL_TARGET" = media-node ]; then
  {
    printf 'services:\n  media-node:\n    ports:'
    if [ -z "$MEDIA_NODE_PUBLIC_HOST_DEFAULT" ] && [ -z "$MEDIA_NODE_HTTP_HOST_DEFAULT" ]; then
      printf ' []\n'
    else
      printf '\n'
      if [ -n "$MEDIA_NODE_PUBLIC_HOST_DEFAULT" ]; then
        printf '      - "%s:1935"\n' "$MEDIA_NODE_RTMP_PORT_DEFAULT"
        printf '      - "%s:8000"\n' "$MEDIA_NODE_HLS_PORT_DEFAULT"
        printf '      - "%s:8003"\n' "$MEDIA_NODE_WHIP_PORT_DEFAULT"
        printf '      - "%s:%s/udp"\n' "$SRS_RTC_PORT_DEFAULT" "$SRS_RTC_PORT_DEFAULT"
        printf '      - "%s:10080/udp"\n' "$MEDIA_NODE_SRT_PORT_DEFAULT"
      fi
      if [ -n "$MEDIA_NODE_HTTP_HOST_DEFAULT" ]; then printf '      - "%s:8004"\n' "$MEDIA_NODE_DVR_PORT_DEFAULT"; fi
    fi
  } > "${FLUXOMNI_DIR}/compose.node-media.yml"
  printf '      - compose.node-media.yml\n' >> "${FLUXOMNI_DIR}/docker-compose.yml"
fi

if [ "$WITH_FIREWALLD" = "1" ] || [ "$WITH_UFW" = "1" ]; then
  echo "Configuring firewall..."
  configure_firewall
fi

cd "${FLUXOMNI_DIR}"

# @lat: [[installation#Connect discovery]]
discover_connect_key() {
  curl -q --silent --fail --proto '=https' --connect-timeout 4 --max-time 10 \
    --max-filesize 1024 --write-out '\n%{http_code}' \
    "${connect_default_portal}/.well-known/fluxomni-gateway.json" |
    python3 -c '
import json
import re
import sys

def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError()
    return dict(pairs)

try:
    raw = sys.stdin.buffer.read(1030)
    body, _, status = raw.rpartition(b"\n")
    if len(body) > 1024 or status != b"200":
        sys.exit(1)
    data = json.loads(body.decode("utf-8"), object_pairs_hook=unique)
    if not isinstance(data, dict) or set(data) != {"keyId", "publicKey"}:
        sys.exit(1)
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", data["keyId"]):
        sys.exit(1)
    if not re.fullmatch(r"[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]", data["publicKey"]):
        sys.exit(1)
    print(data["keyId"], data["publicKey"])
except (ValueError, TypeError, RecursionError):
    sys.exit(1)
'
}

validate_connect_origin() {
  local origin_format='^https://([a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*|\[[0-9a-f]*:[0-9a-f:]*\])(:([1-9][0-9]{0,4}))?$'
  local host port part remainder
  local -a parts
  [[ "$1" =~ $origin_format ]] || return 1
  host="${BASH_REMATCH[1]}"
  port="${BASH_REMATCH[6]}"
  if [ -n "$port" ]; then
    (( port != 443 && port <= 65535 )) || return 1
  fi
  if [[ "$host" == \[*\] ]]; then
    host="${host:1:${#host}-2}"
    [[ "$host" != *:::* ]] || return 1
    remainder="${host#*::}"
    [[ "$remainder" != *::* ]] || return 1
    [[ "$host" != :* || "$host" == ::* ]] || return 1
    [[ "$host" != *: || "$host" == *:: ]] || return 1
    IFS=: read -r -a parts <<< "$host"
    local groups=0
    for part in "${parts[@]}"; do
      [ -n "$part" ] || continue
      [ "${#part}" -le 4 ] || return 1
      groups=$((groups + 1))
    done
    if [[ "$host" == *::* ]]; then
      (( groups < 8 ))
    else
      (( groups == 8 ))
    fi
  else
    [ "${#host}" -le 253 ] || return 1
    IFS=. read -r -a parts <<< "$host"
    for part in "${parts[@]}"; do
      [ "${#part}" -le 63 ] || return 1
    done
  fi
}

connect_origins_differ() {
  python3 - "$1" "$2" <<'PY'
import ipaddress
import socket
import sys
from urllib.parse import urlsplit

def origin(value):
    parsed = urlsplit(value)
    host = parsed.hostname
    if not host:
        raise ValueError("Origin has no host")
    try:
        host = ipaddress.ip_address(host).compressed
    except ValueError:
        try:
            host = socket.inet_ntoa(socket.inet_aton(host))
        except OSError:
            last = host.rsplit(".", 1)[-1]
            if last.isdigit() or (last.startswith("0x") and all(c in "0123456789abcdef" for c in last[2:])):
                raise ValueError("Invalid numeric host") from None
    return host, parsed.port or 443

def serialize(value):
    host, port = value
    if ":" in host:
        host = "[" + host + "]"
    return "https://" + host + (":" + str(port) if port != 443 else "")

try:
    left, right = origin(sys.argv[1]), origin(sys.argv[2])
    if serialize(left) != sys.argv[1] or serialize(right) != sys.argv[2]:
        sys.exit(1)
    sys.exit(0 if left != right else 1)
except ValueError:
    sys.exit(1)
PY
}

if [ "$FLUXOMNI_INSTALL_TARGET" = full ]; then
  connect_default_portal=https://app.fluxomni.io
  connect_key_id_format='[A-Za-z0-9._-]{1,64}'
  connect_public_key_format='[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]'
  connect_id_format='[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}'
  connect_key_id="${FLUXOMNI_CONNECT_GATEWAY_KEY_ID:-}"
  connect_public_key="${FLUXOMNI_CONNECT_GATEWAY_PUBLIC_KEY:-}"
  connect_portal="${FLUXOMNI_CONNECT_PORTAL_ORIGIN:-}"
  case "${FLUXOMNI_CONNECT_ENABLED:-1}" in
    0|1) ;;
    *) echo "Error: FLUXOMNI_CONNECT_ENABLED must be 0 or 1." >&2; exit 1 ;;
  esac
  if [ "${FLUXOMNI_CONNECT_ENABLED:-1}" = 1 ] &&
     [ -z "$connect_key_id$connect_public_key$connect_portal" ] &&
     [ ! -f "$INSTALL_BACKUP/.env" ] && [ -z "$CAPACITY_UPGRADE_MODE" ] &&
     [ ! -e gateway.json ] && [ ! -L gateway.json ] &&
     [ ! -e compose.installer-connect.yml ] && [ ! -L compose.installer-connect.yml ] &&
     [ ! -e compose.connect.yml ] &&
     validate_connect_origin "$PUBLIC_URL_DEFAULT" &&
     connect_origins_differ "$connect_default_portal" "$PUBLIC_URL_DEFAULT"; then
    if discovered="$(discover_connect_key)"; then
      read -r connect_key_id connect_public_key <<< "$discovered"
      INSTALL_MANAGED_FILES+=(compose.installer-connect.yml gateway.json)
      echo "Using the public Connect gateway. Register this installation in Settings → Connected apps."
    else
      echo "Warning: Connect key discovery failed. Continuing without MCP through Connect. See the Connect setup guide." >&2
    fi
  fi
  if [ -n "$connect_key_id$connect_public_key" ] &&
     [ ! -f compose.installer-connect.yml ] && [ -z "$connect_portal" ]; then
    connect_portal="$connect_default_portal"
  fi
  if [ -n "$connect_portal" ]; then
    if ! validate_connect_origin "$connect_portal"; then
      echo "Error: Connect portal must be a distinct canonical HTTPS origin." >&2
      exit 1
    fi
    if [ ! -f compose.installer-connect.yml ] && [ -z "$connect_key_id$connect_public_key" ]; then
      echo "Error: supply Connect gateway verification keys before setting its portal." >&2
      exit 1
    fi
    require_cmd python3
    if ! connect_origins_differ "$connect_portal" "$PUBLIC_URL_DEFAULT"; then
      echo "Error: Connect portal must be a distinct canonical HTTPS origin." >&2
      exit 1
    fi
  fi
  if [ -f compose.installer-connect.yml ] && { [ -L gateway.json ] || [ ! -f gateway.json ]; }; then
    echo "Error: restore gateway.json before restarting Connect." >&2
    exit 1
  fi
  if [ -n "$connect_key_id$connect_public_key" ]; then
    if [ -z "$connect_key_id" ] || [ -z "$connect_public_key" ]; then
      echo "Error: supply both Connect gateway public key settings." >&2
      exit 1
    fi
    if [ ! -f compose.installer-connect.yml ] && [ -f "$INSTALL_BACKUP/.env" ] && [ "$FRESH_RETRY" != 1 ] && [ "$CAPACITY_UPGRADE_MODE" != drained ]; then
      echo "Error: enabling Connect on an existing installation requires drained maintenance." >&2
      exit 1
    fi
    if ! validate_connect_origin "$PUBLIC_URL_DEFAULT" ||
       [[ ! "$connect_key_id" =~ ^${connect_key_id_format}$ ]] ||
       [[ ! "$connect_public_key" =~ ^${connect_public_key_format}$ ]]; then
      echo "Error: supply a canonical HTTPS hostname and a valid Connect verification key." >&2
      exit 1
    fi
    if [ ! -f compose.installer-connect.yml ]; then
      if [ -e gateway.json ] || [ -L gateway.json ]; then
        echo "Error: gateway.json already exists. Keep the existing Connect configuration." >&2
        exit 1
      fi
      if [ -r /proc/sys/kernel/random/uuid ]; then
        read -r connect_installation_id < /proc/sys/kernel/random/uuid
      else
        require_cmd uuidgen
        connect_installation_id="$(uuidgen | tr '[:upper:]' '[:lower:]')"
      fi
      (
        umask 077
        set -C
        printf '{"origin":"%s","installationId":"%s","initialGatewayKey":{"keyId":"%s","publicKey":"%s"}}\n' \
          "$PUBLIC_URL_DEFAULT" "$connect_installation_id" "$connect_key_id" "$connect_public_key" > gateway.json
      )
    fi
    cat > compose.installer-connect.yml <<'YAML'
services:
  frontend:
    environment:
      FLUXOMNI_MCP_PROXY_PATHS: "${FLUXOMNI_MCP_PROXY_PATHS:+${FLUXOMNI_MCP_PROXY_PATHS} }/mcp-gateway/*"
  control-plane:
    environment:
      FLUXOMNI_MCP_GATEWAY_CONFIG: /run/fluxomni/gateway.json
    volumes:
      - ./gateway.json:/run/fluxomni/gateway.json:ro
YAML
  fi
  if [ -f compose.installer-connect.yml ]; then
    connect_config="$(cat gateway.json)"
    connect_format='^\{"origin":"([^"]+)","installationId":"('"${connect_id_format}"')","initialGatewayKey":\{"keyId":"('"${connect_key_id_format}"')","publicKey":"('"${connect_public_key_format}"')"\}(,"portalOrigin":"([^"]+)")?\}$'
    if [[ ! "$connect_config" =~ $connect_format ]] || [ "${BASH_REMATCH[1]}" != "$PUBLIC_URL_DEFAULT" ]; then
      echo "Error: restore the original gateway.json and HTTPS origin before restarting Connect." >&2
      exit 1
    fi
    if [ -n "$connect_key_id$connect_public_key" ] &&
       { [ "${BASH_REMATCH[3]}" != "$connect_key_id" ] || [ "${BASH_REMATCH[4]}" != "$connect_public_key" ]; }; then
      echo "Error: Connect verification key changed. Use the documented key rotation procedure." >&2
      exit 1
    fi
    retained_installation="${BASH_REMATCH[2]}"
    retained_key_id="${BASH_REMATCH[3]}"
    retained_public_key="${BASH_REMATCH[4]}"
    retained_portal="${BASH_REMATCH[6]:-}"
    if [ -n "$retained_portal" ]; then
      require_cmd python3
      if ! validate_connect_origin "$retained_portal" || ! connect_origins_differ "$retained_portal" "$PUBLIC_URL_DEFAULT"; then
        echo "Error: restore a valid Connect portal origin before restarting." >&2
        exit 1
      fi
    fi
    if [ -n "$connect_portal" ] && [ "$connect_portal" != "$retained_portal" ]; then
      (
        umask 077
        portal_config="$(mktemp ./gateway.json.XXXXXX)"
        trap 'rm -f "$portal_config"' EXIT
        printf '{"origin":"%s","installationId":"%s","initialGatewayKey":{"keyId":"%s","publicKey":"%s"},"portalOrigin":"%s"}\n' \
          "$PUBLIC_URL_DEFAULT" "$retained_installation" "$retained_key_id" "$retained_public_key" "$connect_portal" > "$portal_config"
        mv "$portal_config" gateway.json
      )
    fi
    if ! validate_connect_origin "$PUBLIC_URL_DEFAULT"; then
      echo "Error: Connect requires a canonical HTTPS origin." >&2
      exit 1
    fi
    printf '      - compose.installer-connect.yml\n' >> docker-compose.yml
    if ! "${DOCKER_CMD[@]}" compose config frontend | awk '
      $1 == "FLUXOMNI_MCP_PROXY_PATHS:" {
        for (i = 2; i <= NF; i++) {
          value = $i
          gsub(/^[\047"]|[\047"]$/, "", value)
          if (value == "/mcp-gateway/*") found = 1
        }
      }
      END { exit !found }
    '; then
      echo "Error: frontend Compose configuration must retain /mcp-gateway/* in FLUXOMNI_MCP_PROXY_PATHS." >&2
      exit 1
    fi
    if ! "${DOCKER_CMD[@]}" compose config control-plane | awk -v source="$(pwd -P)/gateway.json" '
      /^  control-plane:$/ { service = 1; next }
      /^  [^ ]/ { service = 0 }
      service && /^      FLUXOMNI_MCP_GATEWAY_CONFIG: \/run\/fluxomni\/gateway\.json$/ { config = 1 }
      service && /^      - type:/ { bind = ($3 == "bind"); local_file = target = 0 }
      service && /^        source:/ { local_file = (substr($0, 17) == source) }
      service && /^        target:/ { target = ($2 == "/run/fluxomni/gateway.json") }
      service && /^        read_only: true$/ && bind && local_file && target { mount = 1 }
      END { exit !(config && mount) }
    '; then
      echo "Error: control-plane Compose configuration must point to the installer gateway.json read-only mount." >&2
      exit 1
    fi
  fi
fi

assert_compose_services_match_target
verify_preparation_compose
runtime_config
if [ "$(read_env_file_value FLUXOMNI_OBJECT_STORAGE_ENABLED "$ENV_FILE")" = 1 ]; then
  "${DOCKER_CMD[@]}" compose config --format json | python3 "${FLUXOMNI_DIR}/scripts/object-storage.py" verify-compose \
    || { echo 'Error: rendered Compose weakens the object-storage security contract.' >&2; exit 1; }
fi

if [ "$FLUXOMNI_INSTALL_TARGET" = "media-node" ]; then
  preflight_media_node_connectivity "$(read_env_file_value "FLUXOMNI_CONTROL_PLANE_RPC_ENDPOINT" .env)"
fi

if [ "$PREPARATION_ENABLED" = 0 ] && [ "$(read_env_file_value FLUXOMNI_PREPARATION_CGROUP_ENABLED "$INSTALL_BACKUP/.env")" = 1 ]; then
  run_privileged python3 "${FLUXOMNI_DIR}/preparation-cgroup.py" disable "$FLUXOMNI_DIR" >/dev/null
fi
if [ "$CAPACITY_UPGRADE_MODE" = initial ] || [ "$CAPACITY_UPGRADE_MODE" = drained ]; then
  candidate_database=$(python3 "$CAPACITY_HELPER" preflight --mode "$CAPACITY_UPGRADE_MODE" --docker "${DOCKER_CMD[@]}")
  [ "$candidate_database" = "$CAPACITY_DATABASE" ] || { echo 'Error: control-plane storage changed; use a manual migration.' >&2; exit 1; }
fi
verify_gpu_access || exit 1
# Once containers may touch SQLite, never restore predecessor assets/data.
INSTALL_CONFIG_COMMITTED=1

# Preserve the chosen mode on an interrupted first install. The launcher
# must still refuse to assign a mode to any pre-existing .env.
if [ "${FLUXOMNI_INSTALL_MODE:-}" = personal ] && [ -z "$CAPACITY_UPGRADE_MODE" ] &&
   [ "$FRESH_RETRY" = 0 ] && [ ! -f "$INSTALL_BACKUP/.env" ] && [ ! -e .install-mode ]; then
  (set -C; umask 077; printf '%s\n' personal > .install-mode)
fi

echo "Pulling images and starting containers..."
"${DOCKER_CMD[@]}" compose pull
prepare_runtime_volumes
# Maintenance already requires an existing owner and ledger. Only fresh
# installs and verified incomplete installs can initialize an administrator.
if [ "$FLUXOMNI_INSTALL_TARGET" = full ] && [ -z "$CAPACITY_UPGRADE_MODE" ]; then
  if [ "$FRESH_RETRY" != 1 ]; then load_capacity_helper; fi
  if [ "$admin_input" != stdin ]; then exec 9</dev/null; fi
  python3 "$CAPACITY_HELPER" first-admin --source="${admin_input:-prompt}" --docker "${DOCKER_CMD[@]}" <&9 9<&-
  exec 9<&-
fi
# Maintenance starts the control plane without dependencies. Prepare only its
# credential files first; this helper never starts media execution.
if [ "$FLUXOMNI_INSTALL_TARGET" = full ] && [ -n "$CAPACITY_UPGRADE_MODE" ]; then
  "${DOCKER_CMD[@]}" compose run --rm --no-deps control-init
fi
case "$CAPACITY_UPGRADE_MODE" in
  initial|drained)
    migration_args=()
    if [ "$MIGRATING_SERVER" = 1 ]; then
      migration_args=(--migration-verifier "$migration")
    fi
    python3 "$CAPACITY_HELPER" run --mode "$CAPACITY_UPGRADE_MODE" --database "$CAPACITY_DATABASE" "${migration_args[@]}" --timeout "${FLUXOMNI_CAPACITY_UPGRADE_TIMEOUT_SECONDS:-90}" --docker "${DOCKER_CMD[@]}"
    ;;
  node)
    "${DOCKER_CMD[@]}" compose stop --timeout 30 watchtower media-node
    "${DOCKER_CMD[@]}" compose up -d --remove-orphans media-node
    ;;
  *) "${DOCKER_CMD[@]}" compose up -d --remove-orphans ;;
esac
verify_media_node_file_limit

CONTROL_PLANE_CONTAINER_NAME="${REQUESTED_CONTROL_PLANE_CONTAINER_NAME:-$(read_env_file_value "FLUXOMNI_CONTROL_PLANE_CONTAINER_NAME" .env)}"
MEDIA_NODE_CONTAINER_NAME="${REQUESTED_MEDIA_NODE_CONTAINER_NAME:-$(read_env_file_value "FLUXOMNI_MEDIA_NODE_CONTAINER_NAME" .env)}"
FRONTEND_CONTAINER_NAME="${REQUESTED_FRONTEND_CONTAINER_NAME:-$(read_env_file_value "FLUXOMNI_FRONTEND_CONTAINER_NAME" .env)}"
FRONTEND_CONTAINER_NAME="${FRONTEND_CONTAINER_NAME:-fluxomni-frontend}"
CONTROL_PLANE_CONTAINER_NAME="${CONTROL_PLANE_CONTAINER_NAME:-fluxomni-control-plane}"
MEDIA_NODE_CONTAINER_NAME="${MEDIA_NODE_CONTAINER_NAME:-fluxomni-media-node}"

if [ "$FLUXOMNI_INSTALL_TARGET" = "media-node" ]; then
  if ! wait_for_container_ready "$MEDIA_NODE_CONTAINER_NAME" "media-node"; then
    print_recent_service_logs "media-node"
    exit 1
  fi

  if ! wait_for_media_node_registration "$MEDIA_NODE_CONTAINER_NAME"; then
    print_recent_service_logs "media-node"
    exit 1
  fi

  confirm_node_enrollment
  if [ -n "${FLUXOMNI_CREDENTIAL_MODE:-}" ]; then
    python3 "${FLUXOMNI_DIR}/node-credentials.py" --node "$MEDIA_NODE_ID_DEFAULT" --endpoint "$CONTROL_PLANE_RPC_ENDPOINT_DEFAULT" --complete
    runtime_config
    unset FLUXOMNI_CREDENTIAL_MODE
  fi
  verify_preparation_runtime

  MEDIA_HOST="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_PUBLIC_HOST" .env)"
  MEDIA_NODE_ID="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_ID" .env)"

  echo
  rm -f "${FLUXOMNI_DIR}/.install-pending" "${FLUXOMNI_DIR}/.migration-pending"
  echo "Media node is connected"
  echo "Node ID : ${MEDIA_NODE_ID}"
  if [ -n "$MEDIA_HOST" ]; then
    echo "RTMP    : rtmp://${MEDIA_HOST}:$(published_port "$MEDIA_NODE_RTMP_PORT_DEFAULT")/app"
  else
    echo "Media   : no public ingest or playback ports"
  fi
  echo "Data    : ${FLUXOMNI_DIR}/data"
  echo
  echo "Common commands:"
  echo "  Update: follow the capacity upgrade guide and rerun install.sh with --capacity-upgrade node --confirm-control-plane-ready"
  echo "  Logs  : cd ${FLUXOMNI_DIR} && ${DOCKER_DISPLAY} compose logs -f media-node"
  echo "  Check : fluxomnictl doctor   (preparation limits: fluxomnictl preparation check)"
  echo "  Stop  : drain routes using the capacity upgrade guide before stopping containers"
  exit 0
fi

if ! wait_for_container_ready "$FRONTEND_CONTAINER_NAME" "frontend"; then
  print_recent_service_logs "frontend"
  exit 1
fi

if ! wait_for_container_ready "$CONTROL_PLANE_CONTAINER_NAME" "control-plane"; then
  print_recent_service_logs "control-plane"
  exit 1
fi

if ! wait_for_container_ready "$MEDIA_NODE_CONTAINER_NAME" "media-node"; then
  print_recent_service_logs "media-node"
  exit 1
fi

wait_for_media_node_registration "$MEDIA_NODE_CONTAINER_NAME" || exit 1
verify_preparation_runtime
if [ "${MIGRATING_SERVER:-0}" = 1 ]; then
  rm -f "$migration"
fi

HOST="$(read_env_file_value "FLUXOMNI_PUBLIC_HOST" .env)"
MEDIA_HOST="$(read_env_file_value "FLUXOMNI_MEDIA_NODE_PUBLIC_HOST" .env)"
HTTP_PORT="$(read_env_file_value "FLUXOMNI_FRONTEND_HTTP_PORT" .env)"
HOST="${HOST:-127.0.0.1}"
MEDIA_HOST="${MEDIA_HOST:-$HOST}"
HTTP_PORT="${HTTP_PORT:-80}"

echo
rm -f "${FLUXOMNI_DIR}/.install-pending" "${FLUXOMNI_DIR}/.migration-pending" "${FLUXOMNI_DIR}/.admin-pending"
echo "Fluxomni is ready"
BROWSER_URL="$(read_env_file_value "FLUXOMNI_PUBLIC_URL" .env)"
if [ -z "$BROWSER_URL" ]; then
  BROWSER_URL="$(derive_browser_http_url "$HOST" "$HTTP_PORT")"
fi
echo "Web UI: $BROWSER_URL"
echo "RTMP : rtmp://${MEDIA_HOST}:$(published_port "$MEDIA_NODE_RTMP_PORT_DEFAULT")/app"
echo "Data : ${FLUXOMNI_DIR}/data"
echo
echo "Common commands:"
echo "  Update: follow the capacity upgrade guide and rerun install.sh with --capacity-upgrade initial or drained"
echo "  Logs  : cd ${FLUXOMNI_DIR} && ${DOCKER_DISPLAY} compose logs -f frontend control-plane media-node"
echo "  Check : fluxomnictl doctor   (preparation limits: fluxomnictl preparation check)"
echo "  Stop  : drain routes using the capacity upgrade guide before stopping containers"
