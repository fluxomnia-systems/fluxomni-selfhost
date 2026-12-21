#!/usr/bin/env python3
"""Fluxomni local admin tool for self-hosted installs.

One tool serves every install on this host. It finds the install folder by
itself, so it works from any directory.
"""

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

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
            report.check("pass", f"Port {port} ({label}) is used by Docker")
        else:
            owner = output.splitlines()[-1].split()[0] if output.splitlines() else ""
            report.check("warn", f"Port {port} ({label}) in use by another process", owner)
    else:
        report.check("pass", f"Port {port} ({label}) available")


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
        report.check("pass", "Docker installed", version if status == 0 and version else "running but inaccessible")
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
    ports = {
        "frontend": environ.get("FLUXOMNI_FRONTEND_HTTP_PORT") or environ.get("FLUXOMNI_CONTROL_PLANE_HTTP_PORT") or "80",
        "rtmp": environ.get("FLUXOMNI_MEDIA_NODE_RTMP_PORT", "1935"),
        "hls": environ.get("FLUXOMNI_MEDIA_NODE_HLS_PORT", "8000"),
        "whip": environ.get("FLUXOMNI_MEDIA_NODE_WHIP_PORT", "8003"),
        "rpc": environ.get("FLUXOMNI_CONTROL_PLANE_RPC_PORT", "127.0.0.1:50052"),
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
        status, services = host.run(["docker", "compose", "ps", "--format", "json"], cwd=folder, timeout=90)
        if status == 0 and services:
            _, expected = host.run(["docker", "compose", "config", "--services"], cwd=folder)
            expected = expected.split()
            for name in ("frontend", "control-plane", "media-node"):
                if name not in expected:
                    continue
                _, state = host.run(["docker", "compose", "ps", name, "--format", "{{.Status}}"], cwd=folder)
                state = state or "missing"
                if state.lower().startswith(("running", "up")):
                    report.check("pass", f"{name} container", state)
                else:
                    report.check("fail", f"{name} container NOT running", state)
        else:
            report.check("info", "No containers currently managed by docker-compose", "Run: docker compose up -d")
    report.section("Disk & Data")
    try:
        report.check("info", "Available disk space", host.disk_free(folder))
    except OSError:
        report.check("warn", "Available disk space", "cannot read")
    if (install.path / "data").is_dir():
        report.check("pass", "data/ directory exists")
        if (install.path / "data" / "state.db").is_file():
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


def configure_s3(args, environ):
    """Prepare a private control-plane env file before the installer runs."""
    import getpass
    import tempfile

    if not args.dir or args.target == "media-node":
        raise CtlError("specify --dir for a full install")
    root = Path(args.dir).expanduser().resolve()
    if install_target(root) == "media-node":
        raise CtlError("external storage needs a control plane")
    if not re.fullmatch(r"https://[A-Za-z0-9][A-Za-z0-9.-]*(?::[0-9]{1,5})?", args.endpoint):
        raise CtlError("use an HTTPS S3 endpoint without a path or credentials")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", args.bucket):
        raise CtlError("invalid bucket")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.region):
        raise CtlError("invalid region")
    directory = root / "object-storage"
    output = directory / "external.env"
    if directory.is_symlink() or output.is_symlink():
        raise CtlError("refusing a linked storage configuration")
    if (directory / "config.toml").exists():
        raise CtlError("Garage data may be in use. Migrate the bucket before switching")
    backend = (
        "id=control_plane_relay,label=Local staging,path=/app/fluxomni-data/videos;"
        f"id=object_storage,label=S3 storage,location_type=OBJECT_STORAGE,kind=s3,bucket={args.bucket},"
        f"region={args.region},endpoint_url={args.endpoint},path_style=true,fetch_mode=presigned,presign_ttl_seconds=300"
    )
    if output.exists() and output.read_text().splitlines()[:1] != ["FLUXOMNI_STORAGE_BACKEND=" + backend]:
        raise CtlError("migrate existing objects before changing destination")
    values = {}
    for key in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        value = environ.get(key)
        if not value and sys.stdin.isatty():
            value = getpass.getpass(key + " ")
        if not value or not re.fullmatch(r"[a-zA-Z0-9_+/=.-]+", value):
            raise CtlError(f"missing or invalid {key}")
        values[key] = value
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=directory, delete=False) as handle:
        try:
            print("FLUXOMNI_STORAGE_BACKEND=" + backend, file=handle)
            print("AWS_EC2_METADATA_DISABLED=true", file=handle)
            for key, value in values.items():
                print(key + "=" + value, file=handle)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(handle.name, output)
        finally:
            Path(handle.name).unlink(missing_ok=True)
    print("External S3 configuration saved. Run the full installer to apply it.")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="fluxomnictl", description=__doc__)
    parser.add_argument("--dir", help="install folder (default: find it automatically)")
    parser.add_argument("--target", choices=TARGETS, help="only consider installs of this target")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    s3 = commands.add_parser("configure-s3", help="prepare existing S3 credentials for a full install")
    s3.add_argument("--endpoint", required=True)
    s3.add_argument("--bucket", required=True)
    s3.add_argument("--region", required=True)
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
    if not args.command:
        parser.print_help()
        return 0
    interactive = sys.stdin.isatty() and sys.stderr.isatty() if interactive is None else interactive
    host = host or Host()
    environ = os.environ if environ is None else environ
    runner = runner or run_installer
    try:
        if args.command == "configure-s3":
            try:
                return configure_s3(args, environ)
            except (OSError, UnicodeError, EOFError) as error:
                raise CtlError("cannot read or write private S3 configuration") from error
        if args.command == "preparation" and args.action == "check":
            return run_check(args, host, interactive, ask, environ)
        install = select_install(args.dir, args.target, cwd, environ, interactive, ask)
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
