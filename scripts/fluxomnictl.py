#!/usr/bin/env python3
"""Fluxomni local admin tool for self-hosted installs.

One tool serves every install on this host. It finds the install folder by
itself, so it works from any directory.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

HETZNER_REGIONS = ("hel1", "fsn1", "nbg1")
TARGETS = ("full", "media-node")
DEFAULT_FOLDERS = {"full": "fluxomni", "media-node": "fluxomni-media-node"}


class CtlError(Exception):
    """A safe, credential-free failure shown to the operator."""


class Install:
    """One existing install folder and its target."""

    def __init__(self, path, target):
        self.path = Path(path)
        self.target = target

    def __repr__(self):
        return f"{self.path} ({self.target})"


def service_pattern(name):
    return re.compile(r"^[ \t]*[\"']?" + re.escape(name) + r"[\"']?[ \t]*:", re.MULTILINE)


CONTROL_PLANE = service_pattern("control-plane")
MEDIA_NODE = service_pattern("media-node")


def compose_text(path):
    """Read every regular Compose file in an install folder, ignoring bad ones."""
    texts = []
    for item in sorted(path.glob("*.yml")):
        if not (item.name.startswith(("docker-compose", "compose"))):
            continue
        try:
            if item.is_file() and not item.is_symlink():
                texts.append(item.read_text(errors="replace"))
        except OSError:
            continue
    return "\n".join(texts)


def install_target(path):
    """Return the target of an install folder, or None when it is not one.

    Reads all Compose files because the installer splits them into release,
    defaults, and overlay files. Needs a media-node service in every install.
    """
    path = Path(path)
    try:
        if not (path / ".env").is_file():
            return None
        text = compose_text(path)
    except OSError:
        return None
    if not MEDIA_NODE.search(text):
        return None
    return "full" if CONTROL_PLANE.search(text) else "media-node"


def home_directory(environ):
    home = environ.get("HOME")
    return Path(home) if home else Path.home()


def candidate_folders(home, target):
    names = [target] if target else list(TARGETS)
    return [root / DEFAULT_FOLDERS[name] for root in (home, Path("/opt")) for name in names]


def describe(installs):
    return ", ".join(str(item.path) for item in installs)


def select_install(directory=None, target=None, cwd=None, environ=None, interactive=False, ask=input):
    """Pick one install by explicit folder, current folder, or default folders.

    Order: --dir, FLUXOMNI_DIR, current folder, then the default folders.
    Two matches ask on a terminal and fail with both paths otherwise.
    """
    environ = os.environ if environ is None else environ
    cwd = Path(cwd or os.getcwd())
    source = "--dir" if directory is not None else "FLUXOMNI_DIR"
    explicit = directory if directory is not None else environ.get("FLUXOMNI_DIR")
    if explicit is not None and not explicit.strip():
        raise CtlError(f"{source} is empty")
    if explicit:
        if explicit == "~" or explicit.startswith("~/"):
            explicit = str(home_directory(environ) / explicit[2:])
        explicit = str(Path(explicit).resolve())
        found = install_target(explicit)
        if found is None:
            raise CtlError(f"{explicit} (from {source}) is not a Fluxomni install folder: it needs .env and Compose files with a media-node service")
        if target and found != target:
            raise CtlError(f"{explicit} is a {found} install, not {target}")
        return Install(explicit, found)
    found = install_target(cwd.resolve())
    if found and (not target or found == target):
        return Install(cwd.resolve(), found)
    home = home_directory(environ)
    installs = []
    seen = set()
    for folder in candidate_folders(home, target):
        real = folder.resolve()
        kind = install_target(real)
        if kind and (not target or kind == target) and real not in seen:
            seen.add(real)
            installs.append(Install(real, kind))
    if not installs:
        checked = ", ".join(str(folder) for folder in candidate_folders(home, target))
        raise CtlError(f"no Fluxomni install found. Checked: {checked}. Use --dir to select one")
    if len(installs) == 1:
        return installs[0]
    if not interactive:
        raise CtlError(f"more than one install found: {describe(installs)}. Use --dir or --target to select one")
    for number, item in enumerate(installs, 1):
        print(f"  {number}) {item.path} ({item.target})", file=sys.stderr)
    try:
        answer = ask(f"Select an install [1-{len(installs)}]: ").strip()
    except (EOFError, KeyboardInterrupt):
        raise CtlError("no install selected") from None
    if not answer.isdigit() or not 1 <= int(answer) <= len(installs):
        raise CtlError("no install selected")
    return installs[int(answer) - 1]


CONTROLLERS = ("cpu", "memory", "pids")
CGROUP_ROOT = Path("/sys/fs/cgroup")
SYSTEMD_DROPIN = Path("/etc/systemd/system.conf.d/fluxomni-preparation.conf")
DROPIN_TEXT = (
    "# Written by fluxomnictl for Fluxomni offline preparation limits.\n"
    "[Manager]\nDefaultCPUAccounting=yes\nDefaultMemoryAccounting=yes\nDefaultTasksAccounting=yes\n"
)
BUDGET_LIMITS = {"CPU": (50, 256000), "MEMORY": (256, 1048576), "TASKS": (64, 4194304)}


class Host:
    """The real host. Tests replace it with a fake."""

    def system(self):
        return platform.system()

    def euid(self):
        return os.geteuid()

    def which(self, name):
        return shutil.which(name)

    def executable(self, path):
        return os.access(path, os.X_OK)

    def read(self, path):
        return Path(path).read_text()

    def write(self, path, text):
        """Replace the file atomically with mode 0644; refuse symlinked targets."""
        path = Path(path)
        if path.is_symlink() or path.parent.is_symlink():
            raise OSError(f"refusing to write through a symlink: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_text(text)
        temporary.chmod(0o644)
        os.replace(temporary, path)

    def run(self, args, timeout=30, cwd=None):
        """Return (status, output); 127 when the command does not exist."""
        try:
            done = subprocess.run(args, capture_output=True, text=True, timeout=timeout, cwd=cwd, check=False)
        except FileNotFoundError:
            return 127, ""
        except subprocess.TimeoutExpired:
            return 124, ""
        return done.returncode, (done.stdout + done.stderr).strip()

    def exists(self, path):
        return Path(path).exists()

    def disk_free(self, path):
        usage = shutil.disk_usage(path)
        return f"{usage.free / 1024 ** 3:.1f} GiB"

    def cpus(self):
        return os.cpu_count() or 1

    def memory_mib(self):
        try:
            for line in self.read("/proc/meminfo").splitlines():
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) // 1024
        except (OSError, ValueError):
            pass
        return 0


class Check:
    """One host requirement result with the command that fixes it."""

    def __init__(self, label, ok, detail="", fix=""):
        self.label, self.ok, self.detail, self.fix = label, ok, detail, fix


def check_controllers(host):
    """Report which of cpu, memory, pids are missing from the root subtree."""
    try:
        available = set(host.read(CGROUP_ROOT / "cgroup.controllers").split())
        enabled = set(host.read(CGROUP_ROOT / "cgroup.subtree_control").split())
    except OSError:
        return None, None
    return [c for c in CONTROLLERS if c not in available], [c for c in CONTROLLERS if c not in enabled]


def preparation_checks(host, environ=None):
    """Run every host requirement and return all results, never stopping early."""
    environ = os.environ if environ is None else environ
    results = []
    linux = host.system() == "Linux"
    results.append(Check("Linux host", linux, host.system(), "Offline preparation limits need a Linux host."))
    results.append(Check("Root or sudo", host.euid() == 0 or bool(host.which("sudo")), "",
                         "Run as root, or install sudo and use it."))
    results.append(Check("/usr/bin/python3", host.executable("/usr/bin/python3"), "",
                         "Install python3 so that /usr/bin/python3 exists (for example: apt-get install python3)."))
    systemd = bool(host.which("systemctl")) and host.run(["systemctl", "show-environment"])[0] == 0
    results.append(Check("systemd", systemd, "", "The boot setup for the cgroup needs systemd (systemctl)."))
    if not host.which("docker"):
        results.append(Check("Docker", False, "", "Install Docker Engine, then run the install again."))
    else:
        # Same order as the installer: DOCKER_CONTEXT, then DOCKER_HOST, then the current context.
        status, context, endpoint = 0, environ.get("DOCKER_CONTEXT", ""), environ.get("DOCKER_HOST", "")
        if not context and not endpoint:
            status, context = host.run(["docker", "context", "show"])
        if status == 0 and not endpoint:
            status, endpoint = host.run(["docker", "context", "inspect", context, "--format", "{{.Endpoints.docker.Host}}"])
        if status != 0:
            endpoint = "docker context failed"
        results.append(Check("Local Docker socket", status == 0 and endpoint.startswith("unix://"), endpoint,
                             "Use the local Docker daemon (docker context use default) and unset DOCKER_HOST."))
        status, info = host.run(["docker", "info", "--format", "{{.CgroupVersion}} {{.CgroupDriver}} {{json .SecurityOptions}}"])
        rootful = status == 0 and info.startswith("2 systemd ") and "rootless" not in info and "userns" not in info
        results.append(Check("Docker uses cgroup v2, rootful, no userns remap", rootful, info if status == 0 else "docker info failed",
                             "Docker must be rootful on cgroup v2 with the systemd driver and without user namespace remapping. See the Fluxomni preparation guide."))
    cgroup2 = False
    if linux:
        status, kind = host.run(["stat", "-fc", "%T", str(CGROUP_ROOT)])
        cgroup2 = status == 0 and kind == "cgroup2fs"
    results.append(Check("Host cgroup v2", cgroup2, "", "Boot with cgroup v2 (systemd.unified_cgroup_hierarchy=1) and reboot."))
    missing, disabled = check_controllers(host) if cgroup2 else (None, None)
    if missing is None:
        results.append(Check("cpu, memory, pids controllers", False, "unreadable", "Fix the cgroup v2 check above first."))
    elif missing:
        results.append(Check("cpu, memory, pids controllers", False, "not offered by the kernel: " + ", ".join(missing),
                             "The kernel must offer cpu, memory, and pids (boot with cgroup_enable=memory if needed) and reboot."))
    elif disabled:
        results.append(Check("cpu, memory, pids controllers", False, "not enabled: " + ", ".join(disabled),
                             "Run: fluxomnictl preparation check --enable-controllers"))
    else:
        results.append(Check("cpu, memory, pids controllers", True))
    return results


def print_checks(results, out=None):
    out = out or sys.stdout
    for item in results:
        mark = "ok  " if item.ok else "FAIL"
        suffix = f" ({item.detail})" if item.detail and not item.ok else ""
        print(f"  [{mark}] {item.label}{suffix}", file=out)
        if not item.ok and item.fix:
            print(f"         fix: {item.fix}", file=out)
    failed = [item for item in results if not item.ok]
    print(f"{len(results) - len(failed)} of {len(results)} checks passed.", file=out)
    return not failed


def enable_controllers(host, confirm):
    """Persist cpu/memory/pids accounting in systemd, only after confirmation.

    Never writes cgroup files directly. If systemd does not offer the
    controllers after a re-exec, the host needs a reboot; say so and stop.
    """
    if host.euid() != 0:
        raise CtlError("changing the host needs root. Run: sudo fluxomnictl preparation check --enable-controllers")
    missing, disabled = check_controllers(host)
    if missing is None:
        raise CtlError("cgroup v2 is not readable on this host")
    if missing:
        raise CtlError("the kernel does not offer: " + ", ".join(missing) + ". Enable them at boot, then reboot")
    if not disabled:
        print("The cpu, memory, and pids controllers are already enabled.")
        return
    print(f"This will write {SYSTEMD_DROPIN} (CPU, memory, and tasks accounting)")
    print("and run: systemctl daemon-reexec. This is a host-wide setting. It is never removed automatically.")
    if not confirm("Apply this change? [y/N] "):
        raise CtlError("not changed: the change was not confirmed")
    try:
        host.write(SYSTEMD_DROPIN, DROPIN_TEXT)
    except OSError as error:
        raise CtlError(f"cannot write {SYSTEMD_DROPIN}: {error}") from None
    status, output = host.run(["systemctl", "daemon-reexec"])
    if status != 0:
        raise CtlError("systemctl daemon-reexec failed: " + output)
    missing, disabled = check_controllers(host)
    if disabled:
        raise CtlError(
            "the setting is saved but not active yet (" + ", ".join(disabled) + "). Reboot the host, then run the check again")
    print("The cpu, memory, and pids controllers are enabled.")


def validate_budget(label, value):
    """Same bounds as the installer: a plain positive integer in range."""
    low, high = BUDGET_LIMITS[label]
    text = str(value)
    if not re.fullmatch(r"[1-9][0-9]{0,6}", text) or not low <= int(text) <= high:
        raise CtlError(f"preparation {label.lower()} must be a whole number from {low} to {high}")
    return int(text)


def suggest_budgets(cpus, memory_mib):
    """About 25% of CPU and RAM with a floor and a ceiling, and 256 tasks."""
    cpu = int(cpus * 1000 * 0.25) // 50 * 50
    memory = int(memory_mib * 0.25)
    return {
        "CPU": min(max(cpu, 250), 64000),
        "MEMORY": min(max(memory, 512), 262144),
        "TASKS": 256,
    }


MIN_SUPPORTED = (26, 4, 0)
FLOATING_VERSIONS = ("", "latest", "edge", "main")


def installed_version(install):
    return read_env_value(install.path / ".env", "FLUXOMNI_VERSION").strip()


def version_supported(version):
    """Installs from v26.4.0 on are supported; floating tags are accepted."""
    if version in FLOATING_VERSIONS:
        return True
    found = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:[-+][0-9A-Za-z.-]+)?", version)
    return bool(found) and tuple(int(part) for part in found.groups()) >= MIN_SUPPORTED


def require_supported(install):
    version = installed_version(install)
    if not version_supported(version):
        wanted = ".".join(str(part) for part in MIN_SUPPORTED)
        raise CtlError(f"{install.path} runs Fluxomni {version or 'unknown'}, but this tool supports v{wanted} and newer. Upgrade the install first (see the capacity upgrade guide)")


ICONS = {"pass": "\u2705", "fail": "\u274c", "warn": "\u26a0\ufe0f ", "info": "\u2139\ufe0f "}


class Report:
    """Doctor output. A failed required check makes the run fail."""

    def __init__(self, out):
        self.out, self.failed = out, False

    def section(self, title):
        print(f"\n--- {title} ---", file=self.out)

    def check(self, status, label, hint=""):
        if status == "fail":
            self.failed = True
        print(f"  {ICONS[status]}  {label:<45} {hint}".rstrip(), file=self.out)

    def say(self, text=""):
        print(text, file=self.out)


def retention_integer(value):
    """True when value is empty or a u64. Matches the installer check."""
    if value == "":
        return True
    if not value.isdigit() or len(value) > 20:
        return False
    return int(value) <= 18446744073709551615


def read_env_value(path, key):
    """First KEY=value line, quotes removed, like the old doctor.sh."""
    value = ""
    try:
        for line in Path(path).read_text().splitlines():
            if line.startswith(key + "="):
                value = line.split("=", 1)[1].replace('"', "").replace("'", "")
    except OSError:
        pass
    return value


def host_addresses(host):
    status, output = host.run(["hostname", "-I"])
    if status != 0 or not output:
        for command in (["ip", "-o", "-4", "addr", "show"], ["ifconfig"]):
            status, text = host.run(command)
            output = " ".join(re.findall(r"inet (?:addr:)?(\d+\.\d+\.\d+\.\d+)", text)) if status == 0 else ""
            if output:
                break
    return [item for item in output.split() if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", item) and not item.startswith("127.")]


def port_check(report, host, port, label):
    port = str(port).rsplit(":", 1)[-1]
    status, output = host.run(["lsof", f"-iTCP:{port}", "-sTCP:LISTEN", "-P", "-n"])
    if status == 0 and output:
        if "docker" in output:
            report.check("info", f"Port {port} ({label}) is used by Docker")
        else:
            owner = output.splitlines()[-1].split()[0] if output.splitlines() else ""
            report.check("warn", f"Port {port} ({label}) in use by another process", owner)
    elif status == 1 and not output:
        report.check("pass", f"Port {port} ({label}) available")
    else:
        report.check("warn", f"Port {port} ({label}) not checked", "Check lsof and permissions")


def container_checks(install, host, report):
    folder = str(install.path)
    status, services = host.run(["docker", "compose", "config", "--services"], cwd=folder)
    if status or not services:
        report.check("fail", "Cannot read Compose services", "Check docker compose config --quiet")
        return
    required = {"media-node"}
    if install.target == "full":
        required.update(("frontend", "control-plane"))
        required.update({"garage", "caddy"}.intersection(services.split()))
    status, output = host.run(["docker", "compose", "ps", "--all", "--format", "json"], cwd=folder, timeout=90)
    if status:
        report.check("fail", "Cannot inspect containers", "Check Docker access")
        return
    try:
        rows = json.loads(output) if output.startswith("[") else [json.loads(line) for line in output.splitlines()]
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError()
    except ValueError:
        report.check("fail", "Cannot parse Compose container status")
        return
    for name in sorted(required):
        matches = [r for r in rows if r.get("Service") == name and not r.get("OneOff")]
        if not matches:
            report.check("fail", f"{name} container NOT running", "missing or stopped")
        for row in matches:
            state, health = row.get("State"), row.get("Health")
            ok = state == "running" and health in (None, "", "healthy")
            report.check("pass" if ok else "fail", f"{name} container", f"{state} {health or ''}")


def storage_kind(root):
    if read_env_value(root / ".env", "FLUXOMNI_EXTERNAL_S3") == "1":
        return "External S3"
    if read_env_value(root / ".env", "FLUXOMNI_OBJECT_STORAGE_ENABLED") in ("1", "true"):
        return "Garage"
    return "Local"


def status_summary(install, host):
    report = Report(sys.stdout)
    print(f"Fluxomni {installed_version(install) or 'unknown'} · {install.target} · {install.path}")
    container_checks(install, host, report)
    if install.target == "full":
        print("Storage:", storage_kind(install.path))
        print("HTTPS:", "managed" if (install.path / "docker-compose.https.yml").exists() else "not managed")
        print("Connect:", "configured" if (install.path / "compose.installer-connect.yml").exists() else "not configured")
    return int(report.failed)


def doctor(install, host, out=None, environ=None):
    """Health check of one install. Returns the process exit code."""
    out = out or sys.stdout
    environ = os.environ if environ is None else environ
    report = Report(out)
    folder = str(install.path)
    env_file, compose_file = install.path / ".env", install.path / "docker-compose.yml"
    print(f"Fluxomni Self-Host Doctor: {install.path} ({install.target})", file=out)
    report.section("Prerequisites")
    if host.which("docker"):
        status, version = host.run(["docker", "version", "--format", "{{.Server.Version}}"])
        report.check("fail" if status else "pass", "Docker installed", "daemon inaccessible" if status else version)
    else:
        report.check("fail", "Docker not installed", "Install from https://docs.docker.com/engine/install/")
    status, version = host.run(["docker", "compose", "version", "--short"], cwd=folder)
    if status == 0:
        report.check("pass", "Docker Compose installed", version)
    else:
        report.check("fail", "Docker Compose not installed", "Required for self-hosting")
    report.section("Configuration")
    standalone = False
    if env_file.is_file():
        report.check("pass", ".env file exists")
        read = lambda key: read_env_value(env_file, key)
        token = read("FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN")
        if read("FLUXOMNI_NODE_CREDENTIAL_FILE"):
            standalone = True
            secret = install.path / "node-secrets" / "credential"
            if secret.is_file() and secret.stat().st_size:
                report.check("pass", "Node credential saved")
            else:
                report.check("fail", "Node credential missing", "Restore node-secrets from backup; do not rotate by deleting the directory.")
        elif token:
            report.check("pass", "Internal Auth Token configured")
        else:
            report.check("fail", "Internal Auth Token MISSING", "Set FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN in .env")
        if not standalone:
            for name in (
                "FLUXOMNI_DVR_RETENTION_MAX_AGE_SECS",
                "FLUXOMNI_DVR_RETENTION_MAX_BYTES",
                "FLUXOMNI_DVR_RETENTION_INTERVAL_SECS",
            ):
                value = read(name)
                if value and not retention_integer(value):
                    report.check("fail", f"{name} is not a non-negative integer", value)
        public = read("FLUXOMNI_PUBLIC_HOST")
        addresses = host_addresses(host)
        if public:
            report.check("info", "Public Host", public)
            if addresses and public not in ("127.0.0.1", "localhost") and public not in addresses:
                report.check("warn", f"PUBLIC_HOST ({public}) NOT found in host IPs ({' '.join(addresses)})", "Verify reachability from your client network")
            elif addresses and public in ("127.0.0.1", "localhost"):
                report.say("\nHint: To access the Web UI from another machine, set FLUXOMNI_PUBLIC_HOST to one of these IPs in .env:")
                for address in addresses:
                    report.say(f"   - {address}")
                report.say("   Run: sed -i 's/FLUXOMNI_PUBLIC_HOST=.*/FLUXOMNI_PUBLIC_HOST=<chosen-ip>/' .env && docker compose up -d")
        elif standalone:
            report.check("info", "Private node", "Public media is optional; control is outbound.")
        else:
            report.check("warn", "FLUXOMNI_PUBLIC_HOST unset", "Defaults to 127.0.0.1 (local access only)")
            report.say("\nHint: To access the Web UI from another machine, set FLUXOMNI_PUBLIC_HOST to your server's IP in .env:")
            for address in addresses:
                report.say(f"   - {address}")
    else:
        read = lambda key: ""
        report.check("fail", ".env file missing", "Run install.sh or create .env from .env.example")
    if compose_file.is_file():
        report.check("pass", "docker-compose.yml exists")
    else:
        report.check("fail", "docker-compose.yml missing", "Run doctor for an install folder (use --dir)")
    report.section("Port Availability")
    def port(key, default=""):
        return environ.get(key) or read(key) or default

    ports = {
        "frontend": port("FLUXOMNI_FRONTEND_HTTP_PORT") or port("FLUXOMNI_CONTROL_PLANE_HTTP_PORT") or "80",
        "rtmp": port("FLUXOMNI_MEDIA_NODE_RTMP_PORT", "1935"),
        "hls": port("FLUXOMNI_MEDIA_NODE_HLS_PORT", "8000"),
        "whip": port("FLUXOMNI_MEDIA_NODE_WHIP_PORT", "8003"),
        "rpc": port("FLUXOMNI_CONTROL_PLANE_RPC_PORT", "127.0.0.1:50052"),
    }
    if not standalone:
        port_check(report, host, ports["frontend"], "Web UI")
        port_check(report, host, ports["rpc"], "Outbound control listener")
    if not standalone or read("FLUXOMNI_MEDIA_NODE_PUBLIC_HOST"):
        port_check(report, host, ports["rtmp"], "RTMP Ingest")
        port_check(report, host, ports["hls"], "HLS Playback")
        port_check(report, host, ports["whip"], "WHIP Signaling")
    report.section("Container Status")
    if host.which("docker") and compose_file.is_file():
        container_checks(install, host, report)
    report.section("Disk & Data")
    try:
        report.check("info", "Available disk space", host.disk_free(folder))
    except OSError:
        report.check("warn", "Available disk space", "cannot read")
    if (install.path / "data").is_dir():
        report.check("pass", "data/ directory exists")
        if standalone:
            pass
        elif (install.path / "data" / "state.db").is_file():
            report.check("pass", "SQLite database (state.db) found")
        else:
            report.check("warn", "SQLite database NOT found", "Will be created on first start")
    else:
        report.check("warn", "data/ directory missing", "Will be created on first start")
    report.say()
    report.say("No failed checks." if not report.failed else "Checks failed.")
    return 1 if report.failed else 0


VERSION_PIN = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+\Z")
RELEASE_SOURCE_VARS = ("FLUXOMNI_SELFHOST_REF", "FLUXOMNI_REPO_RAW")
UPGRADE_MODES = {
    "initial": ("full", "--confirm-execution-stopped"),
    "drained": ("full", None),
    "node": ("media-node", "--confirm-control-plane-ready"),
}
UPGRADE_LIMIT = (
    "This does not replace backup, route drain, external execution stop, or the capacity guide"
)


def run_installer(argv, env):
    """Run a downloaded install.sh through bash, as the upgrade guide does.

    curl does not mark the download executable. bash runs that exact file.
    A signal is returned as the shell status, 128 plus the signal number.
    """
    program, *args = argv
    try:
        completed = subprocess.run(["bash", program, *args], env=env, check=False)
    except OSError as error:
        raise CtlError(f"cannot run installer: {error}") from None
    if completed.returncode < 0:
        return 128 - completed.returncode
    return completed.returncode


def same_install_dir(value, selected, environ):
    """True when value is the selected install after the same ~ expansion select_install uses."""
    if not value.strip():
        return False
    if value == "~" or value.startswith("~/"):
        value = str(home_directory(environ) / value[2:])
    try:
        return str(Path(value).resolve()) == selected
    except OSError:
        return False


def require_installer(path):
    """The operator's already downloaded install.sh. No fetch, and no symlink."""
    if path is None or not str(path).strip():
        raise CtlError("upgrade needs --installer pointing at an already downloaded install.sh")
    installer = Path(path)
    if installer.is_symlink():
        raise CtlError(f"refusing symlink installer: {path}")
    if not installer.exists():
        raise CtlError(f"installer does not exist: {path}")
    if installer.is_dir():
        raise CtlError(f"installer is a directory: {path}")
    if not installer.is_file():
        raise CtlError(f"installer is not a file: {path}")
    # Absolute path so a bare name cannot select a different file from PATH.
    return str(installer.resolve())


# @lat: [[installation#Pinned upgrade command]]
def upgrade(args, install, environ, runner, interactive, ask):
    """Run the release launcher for one explicit pin and one named maintenance mode.

    The installer remains the authority for whether that pin is acceptable.
    """
    selected = str(install.path)
    current_dir = environ.get("FLUXOMNI_DIR")
    if current_dir is not None and not same_install_dir(current_dir, selected, environ):
        raise CtlError(f"FLUXOMNI_DIR is set to {current_dir or 'empty'}, not {selected}. Refusing to override it")
    pin = args.version
    if not pin or not VERSION_PIN.fullmatch(pin):
        raise CtlError("upgrade needs an explicit version pin like v26.4.1, not latest, edge, or an omitted version")
    current_version = environ.get("FLUXOMNI_VERSION")
    if current_version is not None and current_version != pin:
        raise CtlError(f"FLUXOMNI_VERSION is set to {current_version or 'empty'}, not {pin}. Refusing to override it")
    overrides = [name for name in RELEASE_SOURCE_VARS if environ.get(name)]
    if overrides:
        raise CtlError(
            "refusing release source override "
            + ", ".join(overrides)
            + ". Unset it so the version pin selects the installer assets"
        )
    for key in ("FLUXOMNI_UPGRADE_GARAGE", "FLUXOMNI_UPGRADE_HTTPS",
                "FLUXOMNI_OBJECT_STORAGE_ENABLED", "WITH_AUTO_HTTPS"):
        if environ.get(key):
            raise CtlError(f"unset {key} and use --garage or --https so the plan matches the upgrade")
    mode = args.capacity_upgrade
    if mode not in UPGRADE_MODES:
        raise CtlError("upgrade needs --capacity-upgrade initial, drained, or node")
    expected, confirm = UPGRADE_MODES[mode]
    if install.target != expected:
        raise CtlError(f"--capacity-upgrade {mode} does not match this {install.target} install")
    passed = []
    if args.confirm_execution_stopped:
        passed.append("--confirm-execution-stopped")
    if args.confirm_control_plane_ready:
        passed.append("--confirm-control-plane-ready")
    wanted = [confirm] if confirm else []
    if passed != wanted:
        if confirm and confirm not in passed:
            raise CtlError(f"--capacity-upgrade {mode} requires {confirm}")
        extra = next(flag for flag in passed if flag != confirm)
        raise CtlError(f"--capacity-upgrade {mode} does not take {extra}")
    for name, value in (("garage", args.garage), ("https", args.https)):
        if value is not None and value not in ("on", "off"):
            raise CtlError(f"--{name} must be on or off")
        if value is not None and install.target != "full":
            raise CtlError(f"--{name} applies only to a full install")
    installer = require_installer(args.installer)
    print(f"Upgrade plan: {selected!r} ({install.target}), version {pin}, maintenance mode {mode}.")
    print(f"Garage: {args.garage or 'unchanged'}. HTTPS: {args.https or 'unchanged'}.")
    print("This command does not disable or restore routes, take a backup, or replace the capacity guide.", flush=True)
    if interactive:
        try:
            answer = ask("Proceed with this upgrade? [y/N] ")
        except (EOFError, KeyboardInterrupt):
            raise CtlError("upgrade not confirmed") from None
        if answer.strip().lower() not in ("y", "yes"):
            raise CtlError("upgrade not confirmed")
    elif not args.yes:
        raise CtlError("upgrade confirmation requires a terminal or --yes")
    child = dict(environ)
    child["FLUXOMNI_DIR"] = selected
    child["FLUXOMNI_VERSION"] = pin
    if args.garage:
        child["FLUXOMNI_UPGRADE_GARAGE"] = args.garage
    if args.https:
        child["FLUXOMNI_UPGRADE_HTTPS"] = args.https
    argv = [installer, install.target, "--capacity-upgrade", mode, *wanted]
    return runner(argv, child)


def run_check(args, host, interactive, ask, environ=None):
    """Run the host checks, optionally enabling controllers first."""
    if args.enable_controllers:
        def confirm(question):
            if args.yes:
                return True
            if not interactive:
                raise CtlError("confirmation needs a terminal; use --yes to confirm")
            return ask(question).strip().lower() in ("y", "yes")
        enable_controllers(host, confirm)
    return 0 if print_checks(preparation_checks(host, environ)) else 1


def storage_root(args, environ, cwd):
    if args.target == "media-node":
        raise CtlError("external storage needs a control plane")
    here = Path(cwd or os.getcwd()).resolve()
    selected = args.dir if args.dir is not None else environ.get("FLUXOMNI_DIR")
    if selected is not None and not selected.strip():
        raise CtlError("empty installation directory")
    root = (here / Path(selected).expanduser()).resolve() if selected else here
    target = install_target(root)
    if target == "media-node":
        raise CtlError("external storage needs a control plane")
    if not target and (args.dir is None or getattr(args, "action", "configure") != "configure"):
        raise CtlError(f"{root} is not a full Fluxomni install. Use --dir for a new one")
    for path in (root / "object-storage", root / ".env", root / "docker-compose.yml"):
        if path.is_symlink():
            raise CtlError("refusing a linked installation or storage configuration")
    return root


def private_write(path, data):
    if path.is_symlink():
        raise CtlError("refusing a linked storage configuration")
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False) as handle:
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(handle.name, path)
        finally:
            Path(handle.name).unlink(missing_ok=True)


def configure_s3(args, root, environ):
    import getpass

    if getattr(args, "provider", None) == "hetzner":
        if args.region not in HETZNER_REGIONS or args.endpoint:
            raise CtlError("for Hetzner choose --region hel1, fsn1 or nbg1 and omit --endpoint")
        args.endpoint = f"https://{args.region}.your-objectstorage.com"
    if not re.fullmatch(r"https://[A-Za-z0-9][A-Za-z0-9.-]*(?::[0-9]{1,5})?", args.endpoint or ""):
        raise CtlError("use an HTTPS S3 endpoint without a path or credentials, e.g. https://hel1.your-objectstorage.com")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", args.bucket):
        raise CtlError("invalid bucket")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.region):
        raise CtlError("invalid region")
    directory = root / "object-storage"
    garage = (directory / "config.toml").exists() or storage_kind(root) == "Garage"
    if garage and args.command == "configure-s3":
        raise CtlError("Garage configured. Run fluxomnictl storage status, then storage configure and storage migrate")
    output = directory / ("destination.env" if garage else "external.env")
    if output.is_symlink() or (directory / "config.toml").is_symlink():
        raise CtlError("refusing a linked storage configuration")
    backend = (
        "id=control_plane_relay,label=Local staging,path=/app/fluxomni-data/videos;"
        f"id=object_storage,label=S3 storage,location_type=OBJECT_STORAGE,kind=s3,bucket={args.bucket},"
        f"region={args.region},endpoint_url={args.endpoint},path_style=true,fetch_mode=presigned,presign_ttl_seconds=300"
    )
    if not garage and output.exists() and output.read_text().splitlines()[:1] != ["FLUXOMNI_STORAGE_BACKEND=" + backend]:
        raise CtlError("migrate existing objects before changing destination")
    print(f"Installation: {root}\nDestination: {args.endpoint} / {args.bucket}")
    values = {"FLUXOMNI_STORAGE_BACKEND": backend, "AWS_EC2_METADATA_DISABLED": "true"}
    for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        value = environ.get(key)
        if not value and sys.stdin.isatty():
            value = getpass.getpass(key + " ")
        if not value or not re.fullmatch(r"[a-zA-Z0-9_+/=.-]+", value):
            raise CtlError(f"missing or invalid {key}")
        values[key] = value
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_write(output, "".join(f"{key}={value}\n" for key, value in values.items()).encode())
    if garage:
        print("Destination staged. Garage is unchanged. Run fluxomnictl storage test, then storage migrate.")
    else:
        print("External S3 configuration saved. Run the full installer to apply it.")


def s3_settings(root, source=False):
    if source:
        def saved(key, default=""):
            return read_env_value(root / ".env", "FLUXOMNI_OBJECT_STORAGE_" + key) or default
        port = saved("API_PORT", "3900")
        if not port.isdecimal():
            raise CtlError("invalid Garage API port")
        return (f"http://127.0.0.1:{port}", "us-east-1", saved("BUCKET"), saved("ACCESS_KEY"), saved("SECRET_KEY"))
    path = root / "object-storage" / ("destination.env" if storage_kind(root) == "Garage" else "external.env")
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise CtlError("use storage configure first and keep the destination file private")
    values = dict(line.split("=", 1) for line in path.read_text().splitlines())
    backend = dict(part.split("=", 1) for part in values["FLUXOMNI_STORAGE_BACKEND"].split(";")[-1].split(","))
    if not re.fullmatch(r"https://[A-Za-z0-9][A-Za-z0-9.-]*(?::[0-9]{1,5})?", backend["endpoint_url"]):
        raise CtlError("external S3 requires HTTPS")
    return (backend["endpoint_url"], backend["region"], backend["bucket"],
            values["AWS_ACCESS_KEY_ID"], values["AWS_SECRET_ACCESS_KEY"])


def s3_client(settings):
    try:
        import boto3
        from botocore.config import Config
    except ImportError:
        raise CtlError("install boto3 for the CLI Python, e.g. apt install python3-boto3") from None
    endpoint, region, _bucket, key, secret = settings
    if not all(settings):
        raise CtlError("incomplete S3 configuration")
    client = boto3.client("s3", endpoint_url=endpoint, region_name=region,
                          aws_access_key_id=key, aws_secret_access_key=secret,
                          config=Config(signature_version="s3v4", s3={"addressing_style": "path"},
                                        connect_timeout=10, read_timeout=120))
    # Older distro SDKs do not expose IfNoneMatch as a keyword argument.
    def exclusive(request, operation_name, **kwargs):
        if operation_name != "UploadPart":
            request.headers["If-None-Match"] = "*"
        # Stream without waiting for an interim 100 response from a proxy.
        if "Expect" in request.headers:
            del request.headers["Expect"]
    for operation in ("PutObject", "CompleteMultipartUpload", "UploadPart"):
        client.meta.events.register("before-sign.s3." + operation, exclusive)
    return client


def inventory(client, bucket):
    objects = {}
    pages = client.get_paginator("list_objects_v2").paginate(Bucket=bucket)
    for page in pages:
        for entry in page.get("Contents", []):
            key = entry["Key"]
            if key in objects:
                raise CtlError("object inventory changed during listing")
            objects[key] = (entry["Size"], entry["ETag"])
    return objects


def storage_test(client, bucket):
    client.list_objects_v2(Bucket=bucket, MaxKeys=1)
    probe = {"Bucket": bucket, "Key": "fluxomni-test-" + secrets.token_hex(20)}
    data = secrets.token_bytes(128)
    client.put_object(**probe, Body=data)
    try:
        with closing(client.get_object(**probe)["Body"]) as body:
            if body.read() != data:
                raise CtlError("S3 probe content mismatch")
    finally:
        client.delete_object(**probe)
    print("S3 list, write, read and probe deletion passed.")


def read_digest(client, bucket, key, etag, meta):
    digest = hashlib.sha256()
    reply = client.get_object(Bucket=bucket, Key=key, IfMatch=etag)
    with closing(reply["Body"]) as body:
        # S3 user metadata names travel as case-insensitive HTTP headers.
        if ({k.lower(): v for k, v in reply.get("Metadata", {}).items()}
                != {k.lower(): v for k, v in meta.get("Metadata", {}).items()}
                or any(reply.get(k) != v for k, v in meta.items() if k != "Metadata")):
            raise CtlError("destination object metadata mismatch")
        for block in iter(lambda: body.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def copy_object(source, target, old, new, key, size, etag):
    obj = source.get_object(Bucket=old, Key=key, IfMatch=etag)
    address = {"Bucket": new, "Key": key}
    meta = {k: obj[k] for k in ("ContentType", "ContentDisposition", "ContentEncoding",
                                "ContentLanguage", "CacheControl", "Expires", "Metadata") if k in obj}
    digest = hashlib.sha256()
    with closing(obj["Body"]) as body:
        if obj["ContentLength"] != size:
            raise CtlError("source size changed")
        if size <= 16 * 1024**2:
            data = body.read()
            if len(data) != size:
                raise CtlError("incomplete object read")
            digest.update(data)
            target.put_object(**address, **meta, Body=data)
        else:
            upload = target.create_multipart_upload(**address, **meta)
            parts = []
            remaining = size
            try:
                part_size = max(16 * 1024**2, (size + 9999) // 10000)
                while remaining:
                    data = body.read(min(remaining, part_size))
                    if not data:
                        raise CtlError("incomplete multipart source")
                    digest.update(data)
                    number = len(parts) + 1
                    reply = target.upload_part(**address, UploadId=upload["UploadId"], PartNumber=number, Body=data)
                    parts.append({"PartNumber": number, "ETag": reply["ETag"]})
                    remaining -= len(data)
                target.complete_multipart_upload(**address, UploadId=upload["UploadId"], MultipartUpload={"Parts": parts})
            except BaseException:
                target.abort_multipart_upload(**address, UploadId=upload["UploadId"])
                raise
    written = target.head_object(Bucket=new, Key=key)["ETag"]
    if read_digest(target, new, key, written, meta) != digest.hexdigest():
        raise CtlError("destination SHA-256 mismatch")
    return digest.hexdigest(), written


def library_keys(root, drained=False):
    path = root / "data/state.db"
    if path.is_symlink() or path.parent.is_symlink():
        raise CtlError("expected an installer-managed SQLite path")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        if drained:
            if db.execute("SELECT singleton, capacity_initialized FROM execution_control").fetchall() != [(1, 1)] or db.execute(
                    "SELECT 1 FROM capacity_claims LIMIT 1").fetchone():
                raise CtlError("drain all reservations before migrating")
            for row in db.execute("SELECT payload FROM restreams"):
                if json.loads(row[0]).get("enabled") is not False:
                    raise CtlError("disable routes before migrating")
            if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise CtlError("SQLite integrity check failed")
        rows = db.execute("""SELECT json_extract(payload,'$.artifact.lookup.object_key') FROM files
                             WHERE json_extract(payload,'$.artifact.location.location_type')='ObjectStorage'
                             OR json_extract(payload,'$.artifact.lookup.object_key') GLOB 'sources/*'""")
        return {key for key, in rows}


def compose(root, *args):
    result = subprocess.run(["docker", "compose", "--profile", "auto-update", *args],
                            check=False, cwd=root, capture_output=True, text=True, timeout=300)
    if result.returncode:
        raise CtlError(f"docker compose {args[0]} failed. Check project state before continuing")
    return result.stdout.strip()


def active_garage(root, source):
    if os.environ.get("COMPOSE_PROFILES") or read_env_value(root / ".env", "COMPOSE_PROFILES"):
        raise CtlError("unset COMPOSE_PROFILES before migrating storage")
    if any(os.environ.get(key) for key in ("DOCKER_CONTEXT", "DOCKER_HOST", "COMPOSE_FILE", "COMPOSE_PROJECT_NAME")):
        raise CtlError("use the local Docker project without host or Compose overrides")
    if not subprocess.check_output(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                                   text=True).startswith("unix://"):
        raise CtlError("use the local Docker Engine")
    services = json.loads(compose(root, "config", "--format", "json"))["services"]
    expected = {"media-node", "frontend", "control-init", "control-plane", "garage", "garage-init", "watchtower"}
    if not expected <= services.keys() or services.keys() - expected - {"caddy"}:
        raise CtlError("manual migration required for custom Compose services")
    control = services["control-plane"]
    env = control["environment"]
    backend = env["FLUXOMNI_STORAGE_BACKEND"].split(";")[-1]
    fields = dict(part.split("=", 1) for part in backend.split(","))
    if (fields.get("bucket") != source[2] or fields.get("endpoint_url") != "http://garage:3900"
            or fields.get("prefix") or fields.get("id") != "object_storage"
            or env.get("AWS_ACCESS_KEY_ID") != source[3] or env.get("AWS_SECRET_ACCESS_KEY") != source[4]):
        raise CtlError("Garage configuration differs from saved settings")
    ids = compose(root, "ps", "-aq").split()
    if not ids:
        raise CtlError("expected existing control-plane and Garage containers")
    found = []
    for item in json.loads(subprocess.check_output(["docker", "inspect", *ids], cwd=root)):
        labels = item["Config"]["Labels"]
        if labels["com.docker.compose.project.working_dir"] != str(root):
            raise CtlError("foreign Compose project")
        service = labels["com.docker.compose.service"]
        if service not in services or (service == "watchtower" and item["State"]["Running"]):
            raise CtlError("stop automatic updates and check unexpected services before migration")
        if service not in ("garage", "control-plane"):
            continue
        found.append(service)
        if service == "garage":
            ports = item["NetworkSettings"]["Ports"]["3900/tcp"]
            if ports != [{"HostIp": "127.0.0.1", "HostPort": source[0].split(":")[-1]}]:
                raise CtlError("unexpected Garage API binding")
        elif not (any(m["Source"] == str(root / "data") and m["Destination"] == "/app/fluxomni-data"
                      for m in item["Mounts"]) and "FLUXOMNI_STORAGE_BACKEND=" + env["FLUXOMNI_STORAGE_BACKEND"] in item["Config"]["Env"]):
            raise CtlError("control-plane storage changed. Restore the original project first")
    if sorted(found) != ["control-plane", "garage"]:
        raise CtlError("expected one control plane and one Garage container")
    return sorted(services.keys() - {"garage"})


def cold_backup(root):
    backup = Path(tempfile.mkdtemp(prefix=".storage-backup-", dir=root))
    print(f"Keep this private backup: {backup}", flush=True)
    for name in (".env", "docker-compose.yml", "docker-compose.object-storage.yml",
                 "object-storage/config.toml", "object-storage/credentials.env"):
        original = root / name
        if original.is_symlink() or not original.is_file():
            raise CtlError("expected regular Garage configuration files")
        (backup / name).parent.mkdir(exist_ok=True, mode=0o700)
        shutil.copy2(original, backup / name)
    with closing(sqlite3.connect((root / "data/state.db").as_uri() + "?mode=ro", uri=True)) as db, closing(
        sqlite3.connect(backup / "state.db")
    ) as copy:
        db.backup(copy)
        if copy.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise CtlError("SQLite backup failed integrity check")
    return backup


def switch_storage(root, backup, destination):
    storage = root / "object-storage"
    overlay = root / "compose.external-s3.yml"
    external = storage / "external.env"
    project = root / "docker-compose.yml"
    old = "      - docker-compose.object-storage.yml\n"
    if project.read_text().count(old) != 1 or os.path.lexists(overlay) or os.path.lexists(external):
        raise CtlError("unexpected storage overlays. No changes applied")
    updated = project.read_text().replace(old, "      - compose.external-s3.yml\n")
    env = re.sub(r"^FLUXOMNI_(OBJECT_STORAGE_ENABLED|EXTERNAL_S3|OBJECT_STORAGE_ACCESS_KEY|OBJECT_STORAGE_SECRET_KEY)=.*\n?",
                 "", (root / ".env").read_text(), flags=re.MULTILINE)
    env += "\nFLUXOMNI_OBJECT_STORAGE_ENABLED=0\nFLUXOMNI_EXTERNAL_S3=1\n"
    marker = root / ".storage-migration-pending"
    with marker.open("x") as handle:
        handle.write(str(backup) + "\n")
    os.sync()
    try:
        compose(root, "stop", "garage")
        compose(root, "rm", "-f", "garage-init", "garage")
        private_write(external, destination)
        private_write(overlay, b"""services:
  control-plane:
    env_file:
      - ./object-storage/external.env
    environment:
      AWS_REQUEST_CHECKSUM_CALCULATION: WHEN_REQUIRED
""")
        private_write(root / ".env", env.encode())
        private_write(project, updated.encode())
        rendered = json.loads(compose(root, "config", "--format", "json"))["services"]
        settings = dict(line.split("=", 1) for line in destination.decode().splitlines())
        if "garage" in rendered or not settings.items() <= rendered["control-plane"]["environment"].items():
            raise CtlError("external storage failed Compose validation")
        for name, service in rendered.items():
            if name != "control-plane" and service.get("environment", {}).get("AWS_SECRET_ACCESS_KEY"):
                raise CtlError("unexpected credential exposure")
        for name in ("config.toml", "credentials.env"):
            (storage / name).rename(backup / ("original-" + name))
        (storage / "destination.env").rename(backup / "destination.env")
    except BaseException:
        for name in (".env", "docker-compose.yml"):
            private_write(root / name, (backup / name).read_bytes())
        for name in ("config.toml", "credentials.env", "destination.env"):
            saved = backup / ("destination.env" if name == "destination.env" else "original-" + name)
            if saved.exists():
                saved.rename(storage / name)
        overlay.unlink(missing_ok=True)
        external.unlink(missing_ok=True)
        marker.unlink()
        raise
    print("S3 selected. Keep clients disconnected until startup and application reads are verified.", flush=True)
    # Start the default services only. Never enable the automatic updater here.
    result = subprocess.run(["docker", "compose", "up", "-d", "--wait", "--wait-timeout", "180"],
                            env={**os.environ, "COMPOSE_PROFILES": ""},
                            check=False, cwd=root, capture_output=True, timeout=300)
    if result.returncode:
        raise CtlError("S3 selected but startup failed. Keep the backup and both buckets. Inspect docker compose ps")
    marker.unlink()


# @lat: [[installation#Verified Garage migration]]
def migrate_storage(root, args, interactive, ask):
    if storage_kind(root) != "Garage" or not (root / "object-storage/config.toml").is_file():
        raise CtlError("migration requires an active installer-managed Garage")
    src = s3_settings(root, True)
    staged = root / "object-storage/destination.env"
    dest = s3_settings(root)
    destination = staged.read_bytes()
    if s3_settings(root) != dest:
        raise CtlError("destination changed during setup")
    stop = active_garage(root, src)
    library_keys(root, drained=True)
    source, target = s3_client(src), s3_client(dest)
    old, new = src[2], dest[2]
    print(f"Stop applications at {root}, copy Garage {old} to {dest[0]}/{new}, verify and switch. Keep Garage data.")
    if not args.yes and (not interactive or ask("Clients disconnected, external writes stopped and backup taken? [y/N] ").strip().lower() not in ("y", "yes")):
        raise CtlError("migration not confirmed")
    if inventory(target, new):
        raise CtlError("destination must be empty")
    storage_test(target, new)
    compose(root, "stop", "--timeout", "60", *stop)
    print("Applications stopped. On failure check storage status before restarting.", flush=True)
    if set(compose(root, "ps", "--status", "running", "--services").split()) != {"garage"}:
        raise CtlError("only Garage may be running")
    keys = library_keys(root, drained=True)
    for client, bucket in ((source, old), (target, new)):
        if client.list_multipart_uploads(Bucket=bucket, MaxUploads=1).get("Uploads"):
            raise CtlError("unfinished multipart upload. Keep Garage until all uploads are settled")
    backup = cold_backup(root)
    objects = inventory(source, old)
    if not keys <= objects.keys():
        raise CtlError("Garage is missing referenced library objects")
    if inventory(target, new):
        raise CtlError("destination is no longer empty")
    verified = {}
    with (backup / "sha256.jsonl").open("x") as manifest:
        for key, (size, etag) in objects.items():
            digest, written = copy_object(source, target, old, new, key, size, etag)
            verified[key] = (size, written)
            print(json.dumps({"key": key, "bytes": size, "sha256": digest}), file=manifest, flush=True)
    if any(client.list_multipart_uploads(Bucket=bucket, MaxUploads=1).get("Uploads")
           for client, bucket in ((source, old), (target, new))):
        raise CtlError("multipart upload started during copy")
    if (inventory(source, old) != objects or inventory(target, new) != verified
            or any((root / name).read_bytes() != (backup / name).read_bytes()
                   for name in (".env", "docker-compose.yml", "docker-compose.object-storage.yml",
                                "object-storage/config.toml", "object-storage/credentials.env"))
            or keys != library_keys(root, drained=True) or (root / "object-storage/destination.env").read_bytes() != destination
            or set(compose(root, "ps", "--status", "running", "--services").split()) != {"garage"}):
        raise CtlError("state changed during copy. Garage remains selected")
    print(f"SHA-256 verified {len(objects)} objects, {sum(v[0] for v in objects.values())} bytes.", flush=True)
    switch_storage(root, backup, destination)
    print("External S3 started. Garage files and the cold backup are retained.")


def storage_command(args, root, environ, interactive, ask):
    if args.action == "status":
        kind = storage_kind(root)
        print(f"Installation: {root}\nConfigured backend: {kind}")
        if (root / ".storage-migration-pending").exists():
            print("Migration incomplete. Check .storage-migration-pending and verify both stores.")
        if (root / "object-storage/destination.env").is_file():
            print("Pending destination:", *s3_settings(root)[:3])
        if kind != "Local":
            settings = s3_settings(root, kind == "Garage")
            print("Endpoint, region, bucket:", *settings[:3])
            print("Library object keys:", len(library_keys(root)))
            objects = inventory(s3_client(settings), settings[2])
            print(f"Objects: {len(objects)}  Bytes: {sum(v[0] for v in objects.values())}")
        return
    if (root / ".storage-migration-pending").exists():
        raise CtlError("recover the interrupted migration before changing storage")
    if args.action == "configure":
        configure_s3(args, root, environ)
    elif args.action == "test":
        settings = s3_settings(root)
        storage_test(s3_client(settings), settings[2])
    else:
        migrate_storage(root, args, interactive, ask)


# @lat: [[installation#Shell completion]]
def completion_script(parser, shell):
    """Generate shell code only from fixed parser names and choices."""
    lines = ["_fluxomnictl() {", "  local context='' value='' word candidates=''"]
    if shell == "bash":
        lines.extend([
            '  local current="${COMP_WORDS[COMP_CWORD]}"',
            '  for word in "${COMP_WORDS[@]:1:COMP_CWORD-1}"; do',
        ])
    else:
        lines.append('  for word in "${words[@]:1:$((CURRENT-2))}"; do')
    lines.extend([
        '    if [[ -n $value ]]; then value=""; continue; fi',
        '    case "$context:$word" in',
    ])
    choices = []
    regions = HETZNER_REGIONS
    values = {
        "--dir": "directories",
        "--installer": "files",
        "--endpoint": " ".join(f"https://{region}.your-objectstorage.com" for region in regions),
        "--region": " ".join(regions),
        "--capacity-upgrade": "initial drained node",
    }

    def visit(command, context):
        names = []
        for action in command._actions:
            if isinstance(action, argparse._SubParsersAction):
                for name, child in action.choices.items():
                    names.append(name)
                    path = (context + " " + name).strip()
                    lines.append(f"      '{context}:{name}') context='{path}' ;;")
                    visit(child, path)
            elif action.option_strings:
                names.extend(action.option_strings)
                if action.nargs != 0:
                    for flag in action.option_strings:
                        lines.append(f"      '{context}:{flag}') value='{flag}' ;;")
                        if action.choices:
                            values[flag] = " ".join(action.choices)
            elif action.choices:
                names.extend(action.choices)
        choices.append(f"      '{context}:') candidates='{' '.join(names)}' ;;")

    visit(parser, "")
    lines.extend(['    esac', '  done', '  case "$context:$value" in', *choices])
    for flag, items in values.items():
        if items in ("directories", "files"):
            if shell == "bash":
                mode = "-d" if items == "directories" else "-f"
                code = f'mapfile -t COMPREPLY < <(compgen {mode} -- "${{COMP_WORDS[COMP_CWORD]}}"); compopt -o filenames; return'
            else:
                code = "_files -/" if items == "directories" else "_files"
                code += "; return"
        else:
            code = f"candidates='{items}'"
        lines.append(f"      *:{flag}) {code} ;;")
    lines.append("  esac")
    if shell == "bash":
        lines.extend([
            # Bash normally treats the colon in an HTTPS URL as a word break.
            '  if (( COMP_CWORD >= 3 )) && [[ ${COMP_WORDS[COMP_CWORD-3]} == --endpoint && ${COMP_WORDS[COMP_CWORD-2]} == https && ${COMP_WORDS[COMP_CWORD-1]} == : ]]; then',
            '    candidates="' + values["--endpoint"].replace("https:", "") + '"',
            '  fi',
            '  mapfile -t COMPREPLY < <(compgen -W "$candidates" -- "$current")',
            '}', 'complete -F _fluxomnictl fluxomnictl',
        ])
    else:
        lines.extend(['  compadd -- ${=candidates}', '}', 'compdef _fluxomnictl fluxomnictl'])
    return "\n".join(lines)


def build_parser():
    parser = argparse.ArgumentParser(prog="fluxomnictl", description=__doc__)
    parser.add_argument("--dir", help="install folder (default: find it automatically)")
    parser.add_argument("--target", choices=TARGETS, help="only consider installs of this target")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    completion = commands.add_parser("completion", help="print a shell script for tab completion")
    completion.add_argument("shell", choices=("bash", "zsh"))
    storage = commands.add_parser("storage", help="inspect, test or migrate object storage")
    operations = storage.add_subparsers(dest="action", required=True)
    operations.add_parser("status", help="list saved settings and count objects without changing storage")
    operations.add_parser("test", help="write, read and remove a private test object at the destination")
    migration = operations.add_parser("migrate", help="drain first, then copy Garage to an empty staged bucket and switch")
    migration.add_argument("--yes", action="store_true", help="confirm downtime, backup and exclusive bucket access")
    configure = operations.add_parser("configure", help="save a destination without switching Garage")
    configure.add_argument("provider", choices=("hetzner", "s3"))
    configure.add_argument("--endpoint", help="HTTPS endpoint for generic s3 only")
    configure.add_argument("--region", required=True, help="Hetzner regions: hel1, fsn1, nbg1")
    configure.add_argument("--bucket", required=True, help="existing private bucket name")
    s3 = commands.add_parser("configure-s3", help="prepare existing S3 credentials for a full install")
    s3.add_argument("--endpoint", required=True, help="e.g. https://hel1.your-objectstorage.com")
    s3.add_argument("--bucket", required=True)
    s3.add_argument("--region", required=True)
    commands.add_parser("status", help="show version, services and configured integrations")
    commands.add_parser("where", help="print the selected install folder and target")
    commands.add_parser("check-support", help="fail when the installed version is not supported by this tool")
    commands.add_parser("doctor", help="check one install: prerequisites, config, ports, containers, disk")
    upgrade_command = commands.add_parser(
        "upgrade",
        help=f"run a downloaded install.sh for one pinned upgrade. {UPGRADE_LIMIT}",
        description=f"Print the upgrade plan and confirm before running a downloaded install.sh for one explicit version pin. {UPGRADE_LIMIT}.",
    )
    upgrade_command.add_argument("--installer", help="path to an already downloaded install.sh")
    upgrade_command.add_argument("--version", help="explicit pin such as v26.4.1")
    upgrade_command.add_argument("--capacity-upgrade", help="initial, drained, or node")
    upgrade_command.add_argument("--confirm-execution-stopped", action="store_true", help="required with initial")
    upgrade_command.add_argument("--confirm-control-plane-ready", action="store_true", help="required with node")
    upgrade_command.add_argument("--yes", action="store_true", help="confirm the plan without a terminal; does not replace maintenance assertions")
    upgrade_command.add_argument("--garage", choices=("on", "off"), help="turn Garage on or off; omit to keep the saved setting")
    upgrade_command.add_argument("--https", choices=("on", "off"), help="turn installer-managed HTTPS on or off; omit to keep the saved setting")
    preparation = commands.add_parser("preparation", help="offline preparation limits")
    actions = preparation.add_subparsers(dest="action", metavar="ACTION", required=True)
    check = actions.add_parser("check", help="check every host requirement and list all problems")
    check.add_argument("--enable-controllers", action="store_true", help="enable missing cpu/memory/pids controllers after confirmation")
    check.add_argument("--yes", action="store_true", help="confirm without asking")
    return parser


def main(argv=None, environ=None, cwd=None, interactive=None, host=None, ask=input, runner=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "completion":
        print(completion_script(parser, args.shell))
        return 0
    if not args.command:
        args.command = "status"
    interactive = sys.stdin.isatty() and sys.stderr.isatty() if interactive is None else interactive
    host = host or Host()
    environ = os.environ if environ is None else environ
    runner = runner or run_installer
    try:
        if args.command in ("storage", "configure-s3"):
            import fcntl
            if args.command == "configure-s3":
                args.action = "configure"
            try:
                root = storage_root(args, environ, cwd)
                if args.action == "configure" and args.dir and not root.exists():
                    root.mkdir(parents=True, mode=0o700)
                fd = os.open(root, os.O_DIRECTORY)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    storage_command(args, root, environ, interactive, ask)
                finally:
                    os.close(fd)
                return 0
            except CtlError:
                raise
            except Exception as error:  # noqa: BLE001 - never emit private SDK exception text
                # SDK errors and Compose output can include credentials or signed URLs.
                raise CtlError(f"storage operation failed ({type(error).__name__}). Check permissions, endpoint, bucket and service state") from None
        if args.command == "preparation" and args.action == "check":
            return run_check(args, host, interactive, ask, environ)
        install = select_install(args.dir, args.target, cwd, environ, interactive, ask)
        if args.command == "status":
            return status_summary(install, host)
        if args.command == "where":
            print(f"{install.path} {install.target}")
        elif args.command == "check-support":
            require_supported(install)
            print(f"{install.path}: Fluxomni {installed_version(install) or 'unknown'} is supported")
        elif args.command == "doctor":
            return doctor(install, host, environ=environ)
        elif args.command == "upgrade":
            return upgrade(args, install, environ, runner, interactive, ask)
    except CtlError as error:
        print(f"Error: {error}.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
