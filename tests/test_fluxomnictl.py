"""Verify fluxomnictl finds the right install folder from any directory."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cli_storage as storage_cli
import fluxomnictl as ctl


def make_install(path, target):
    path.mkdir(parents=True)
    (path / ".env").write_text("FLUXOMNI_VERSION=26.4.0\n")
    services = "services:\n  media-node:\n    image: x\n"
    if target == "full":
        services += "  control-plane:\n    image: y\n"
    (path / "docker-compose.yml").write_text(services)
    return path


@pytest.fixture
def home(tmp_path):
    folder = tmp_path / "home"
    folder.mkdir()
    return folder


def select(home, **options):
    environ = {"HOME": str(home), **options.pop("environ", {})}
    return ctl.select_install(environ=environ, cwd=options.pop("cwd", home), **options)


def test_no_install_lists_checked_folders(home):
    with pytest.raises(ctl.CtlError, match="Checked: .*fluxomni, .*fluxomni-media-node"):
        select(home)


def test_one_install_is_selected_without_flags(home):
    make_install(home / "fluxomni", "full")
    found = select(home)
    assert (found.path, found.target) == (home / "fluxomni", "full")


def test_two_installs_fail_with_both_paths_without_terminal(home):
    make_install(home / "fluxomni", "full")
    make_install(home / "fluxomni-media-node", "media-node")
    with pytest.raises(ctl.CtlError) as error:
        select(home)
    assert str(home / "fluxomni") in str(error.value)
    assert str(home / "fluxomni-media-node") in str(error.value)


def test_two_installs_prompt_on_a_terminal(home):
    make_install(home / "fluxomni", "full")
    make_install(home / "fluxomni-media-node", "media-node")
    found = select(home, interactive=True, ask=lambda _: "2")
    assert found.target == "media-node"
    with pytest.raises(ctl.CtlError, match="no install selected"):
        select(home, interactive=True, ask=lambda _: "9")


def test_target_filters_candidates(home):
    make_install(home / "fluxomni", "full")
    make_install(home / "fluxomni-media-node", "media-node")
    assert select(home, target="full").target == "full"
    assert select(home, target="media-node").path == home / "fluxomni-media-node"


def test_order_dir_then_environment_then_current_folder_then_defaults(home, tmp_path):
    default = make_install(home / "fluxomni", "full")
    here = make_install(tmp_path / "here", "media-node")
    chosen = make_install(tmp_path / "chosen", "full")
    env = make_install(tmp_path / "env", "full")
    assert select(home, cwd=here).path == here
    assert select(home, cwd=here, environ={"FLUXOMNI_DIR": str(env)}).path == env
    assert select(home, cwd=here, directory=str(chosen), environ={"FLUXOMNI_DIR": str(env)}).path == chosen
    assert select(home, cwd=tmp_path).path == default


def test_explicit_folder_must_be_an_install_of_the_requested_target(home, tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(ctl.CtlError, match="not a Fluxomni install folder"):
        select(home, directory=str(plain))
    node = make_install(tmp_path / "node", "media-node")
    with pytest.raises(ctl.CtlError, match="media-node install, not full"):
        select(home, directory=str(node), target="full")


def test_where_prints_folder_and_target(home, capsys):
    make_install(home / "fluxomni", "full")
    assert ctl.main(["where"], environ={"HOME": str(home)}, cwd=home, interactive=False) == 0
    assert capsys.readouterr().out.strip() == f"{home / 'fluxomni'} full"
    assert ctl.main(["where"], environ={"HOME": str(home / "none")}, cwd=home, interactive=False) == 1


def test_real_installer_layout_with_include_wrapper_and_overlays(home):
    node = make_install(home / "fluxomni-media-node", "media-node")
    (node / "docker-compose.yml").write_text("include:\n  - path:\n      - compose.defaults.yml\n      - compose.release.yml\n")
    (node / "compose.defaults.yml").write_text("services:\n  media-node:\n    ulimits: {}\n")
    (node / "compose.release.yml").write_text("services:\n  media-node:\n    image: x\n")
    assert select(home).target == "media-node"
    full = make_install(home / "fluxomni", "full")
    (full / "docker-compose.yml").write_text("include:\n  - path: compose.release.yml\n")
    (full / "compose.release.yml").write_text('services:\n    "control-plane":\n        image: y\n    media-node:\n        image: x\n')
    assert select(home, target="full").target == "full"


def test_comment_does_not_make_a_full_install_and_media_node_is_required(home):
    node = make_install(home / "fluxomni-media-node", "media-node")
    (node / "docker-compose.yml").write_text("services:\n  media-node: {}\n#  control-plane:\n")
    assert select(home).target == "media-node"
    (node / "docker-compose.yml").write_text("services:\n  other: {}\n")
    with pytest.raises(ctl.CtlError, match="no Fluxomni install found"):
        select(home)


def test_unreadable_or_broken_folders_are_skipped(home):
    broken = make_install(home / "fluxomni", "full")
    (broken / "docker-compose.yml").unlink()
    (broken / "docker-compose.yml").mkdir()
    make_install(home / "fluxomni-media-node", "media-node")
    assert select(home).target == "media-node"


def test_symlinked_default_folders_to_one_install_are_not_ambiguous(home):
    real = make_install(home / "real", "full")
    (home / "fluxomni").symlink_to(real)
    (home / "fluxomni-media-node").symlink_to(real)
    assert select(home).path == real.resolve()


def test_wrong_target_in_current_folder_falls_through_to_defaults(home, tmp_path):
    here = make_install(tmp_path / "here", "media-node")
    make_install(home / "fluxomni", "full")
    assert select(home, cwd=here, target="full").path == home / "fluxomni"


def test_empty_and_home_relative_explicit_folders(home, tmp_path):
    with pytest.raises(ctl.CtlError, match="--dir is empty"):
        select(home, directory="")
    with pytest.raises(ctl.CtlError, match="FLUXOMNI_DIR is empty"):
        select(home, environ={"FLUXOMNI_DIR": " "})
    make_install(home / "x", "full")
    assert select(home, directory="~/x", environ={"HOME": str(home)}).path == (home / "x").resolve()


def test_prompt_end_of_input_is_a_clean_failure(home):
    make_install(home / "fluxomni", "full")
    make_install(home / "fluxomni-media-node", "media-node")

    def closed(_):
        raise EOFError

    with pytest.raises(ctl.CtlError, match="no install selected"):
        select(home, interactive=True, ask=closed)


def must_not_ask(_question):
    raise AssertionError("must not ask")


class FakeHost(ctl.Host):
    """Scriptable host: a file map and a command table."""

    def __init__(self, files=None, commands=None, system="Linux", euid=0, tools=("docker", "systemctl", "sudo", "stat"), cpus=8, mem=16384):
        self.files = dict(files or {})
        self.commands = dict(commands or {})
        self._system, self._euid, self.tools = system, euid, set(tools)
        self.ran, self._cpus, self._mem, self.python, self.written = [], cpus, mem, True, []

    def system(self):
        return self._system

    def euid(self):
        return self._euid

    def which(self, name):
        return name if name in self.tools else None

    def executable(self, path):
        return self.python

    def read(self, path):
        try:
            return self.files[str(path)]
        except KeyError:
            raise FileNotFoundError(path) from None

    def write(self, path, text):
        self.written.append(str(path))
        self.files[str(path)] = text

    def run(self, args, timeout=30, cwd=None):
        self.ran.append(list(args))
        handler = self.commands.get(args[0] + (" " + args[1] if len(args) > 1 else ""), self.commands.get(args[0]))
        return handler(args) if callable(handler) else (handler or (0, ""))

    def cpus(self):
        return self._cpus

    def memory_mib(self):
        return self._mem


GOOD_COMMANDS = {
    "systemctl show-environment": (0, ""),
    "docker context": lambda args: (0, "default") if args[2] == "show" else (0, "unix:///var/run/docker.sock"),
    "docker info": (0, '2 systemd ["name=seccomp,profile=builtin","name=cgroupns"]'),
    "stat": (0, "cgroup2fs"),
}


def good_host(enabled="cpu memory pids", **options):
    files = {
        "/sys/fs/cgroup/cgroup.controllers": "cpuset cpu io memory pids",
        "/sys/fs/cgroup/cgroup.subtree_control": enabled,
    }
    return FakeHost(files=files, commands=dict(GOOD_COMMANDS), **options)


def test_good_host_passes_every_check(monkeypatch):
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    results = ctl.preparation_checks(good_host(), {})
    assert all(item.ok for item in results), [(i.label, i.detail) for i in results if not i.ok]
    assert len(results) == 8


def test_all_failures_are_reported_together_with_fixes(monkeypatch, capsys):
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    host = FakeHost(system="Darwin", euid=1000, tools=(), commands={})
    host.python = False
    results = ctl.preparation_checks(host, {})
    failed = [item.label for item in results if not item.ok]
    assert {"Linux host", "Root or sudo", "/usr/bin/python3", "systemd", "Docker", "Host cgroup v2"} <= set(failed)
    assert ctl.print_checks(results) is False
    output = capsys.readouterr().out
    assert output.count("fix:") == len(failed)
    assert "checks passed" in output


def test_rootless_userns_and_remote_docker_are_refused(monkeypatch):
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    for info in ('2 systemd ["name=rootless"]', '2 systemd ["name=userns"]', '1 ["name=seccomp"]'):
        host = good_host()
        host.commands["docker info"] = (0, info)
        assert not next(i for i in ctl.preparation_checks(host, {}) if i.label.startswith("Docker uses")).ok
    remote = {"DOCKER_HOST": "tcp://remote:2375"}
    assert not next(i for i in ctl.preparation_checks(good_host(), remote) if i.label == "Local Docker socket").ok
    named = good_host()
    named.commands["docker context"] = lambda args: (0, "ssh://box") if args[2] == "inspect" else (0, "default")
    assert not next(i for i in ctl.preparation_checks(named, {}) if i.label == "Local Docker socket").ok
    pinned = {"DOCKER_CONTEXT": "local"}
    assert next(i for i in ctl.preparation_checks(good_host(), pinned) if i.label == "Local Docker socket").ok
    failing = good_host()
    failing.commands["docker context"] = (1, "boom")
    result = next(i for i in ctl.preparation_checks(failing, {}) if i.label == "Local Docker socket")
    assert not result.ok and result.detail == "docker context failed"


def test_missing_controllers_name_the_fix(monkeypatch):
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    item = next(i for i in ctl.preparation_checks(good_host(enabled="cpuset"), {}) if "controllers" in i.label)
    assert not item.ok and "--enable-controllers" in item.fix and item.detail == "not enabled: cpu, memory, pids"


def test_enable_controllers_needs_confirmation_and_never_writes_cgroup_files():
    host = good_host(enabled="cpuset")
    with pytest.raises(ctl.CtlError, match="not confirmed"):
        ctl.enable_controllers(host, lambda _: False)
    assert str(ctl.SYSTEMD_DROPIN) not in host.files and not host.ran

    def reexec(args):
        host.files["/sys/fs/cgroup/cgroup.subtree_control"] = "cpuset cpu memory pids"
        return 0, ""

    host.commands["systemctl daemon-reexec"] = reexec
    ctl.enable_controllers(host, lambda _: True)
    assert host.files[str(ctl.SYSTEMD_DROPIN)] == ctl.DROPIN_TEXT
    assert ["systemctl", "daemon-reexec"] in host.ran
    assert host.written == [str(ctl.SYSTEMD_DROPIN)]


def test_enable_controllers_says_reboot_when_systemd_does_not_apply_it():
    host = good_host(enabled="cpuset")
    with pytest.raises(ctl.CtlError, match="Reboot the host"):
        ctl.enable_controllers(host, lambda _: True)
    assert str(ctl.SYSTEMD_DROPIN) in host.files


def test_enable_controllers_refuses_kernel_gaps_and_skips_when_enabled(capsys):
    host = good_host()
    host.files["/sys/fs/cgroup/cgroup.controllers"] = "cpu memory"
    host.files["/sys/fs/cgroup/cgroup.subtree_control"] = ""
    with pytest.raises(ctl.CtlError, match="kernel does not offer: pids"):
        ctl.enable_controllers(host, lambda _: True)
    ctl.enable_controllers(good_host(), must_not_ask)
    assert "already enabled" in capsys.readouterr().out


def test_check_command_exit_codes_and_noninteractive_confirmation(monkeypatch, capsys):
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    assert ctl.main(["preparation", "check"], host=good_host(), interactive=False) == 0
    assert ctl.main(["preparation", "check"], host=good_host(enabled=""), interactive=False) == 1
    assert ctl.main(["preparation", "check", "--enable-controllers"], host=good_host(enabled=""), interactive=False) == 1
    assert "use --yes to confirm" in capsys.readouterr().err


def test_budget_validation_matches_the_installer_bounds():
    assert ctl.validate_budget("CPU", "500") == 500
    for label, bad in [("CPU", "0"), ("CPU", "49"), ("CPU", "256001"), ("CPU", "1e3"), ("CPU", "$(id)"), ("MEMORY", "255"), ("TASKS", "-1"), ("TASKS", "")]:
        with pytest.raises(ctl.CtlError):
            ctl.validate_budget(label, bad)


def test_suggested_budgets_have_a_floor_and_a_ceiling():
    assert ctl.suggest_budgets(8, 16384) == {"CPU": 2000, "MEMORY": 4096, "TASKS": 256}
    assert ctl.suggest_budgets(1, 512) == {"CPU": 250, "MEMORY": 512, "TASKS": 256}
    huge = ctl.suggest_budgets(1024, 8 * 1024 * 1024)
    assert huge["CPU"] == 64000 and huge["MEMORY"] == 262144
    for label, value in huge.items():
        assert ctl.validate_budget(label, value) == value


def test_enable_controllers_needs_root_and_maps_write_errors(tmp_path):
    with pytest.raises(ctl.CtlError, match="needs root"):
        ctl.enable_controllers(good_host(enabled="cpuset", euid=1000), lambda _: True)
    host = good_host(enabled="cpuset")

    def refuse(path, text):
        raise PermissionError("denied")

    host.write = refuse
    with pytest.raises(ctl.CtlError, match="cannot write"):
        ctl.enable_controllers(host, lambda _: True)
    assert not host.ran
    host = good_host(enabled="cpuset")
    host.commands["systemctl daemon-reexec"] = (1, "failed")
    with pytest.raises(ctl.CtlError, match="daemon-reexec failed"):
        ctl.enable_controllers(host, lambda _: True)


def test_yes_confirms_without_a_terminal(monkeypatch):
    host = good_host(enabled="cpuset")
    host.commands["systemctl daemon-reexec"] = lambda args: (host.files.update({"/sys/fs/cgroup/cgroup.subtree_control": "cpu memory pids"}), (0, ""))[1]
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    assert ctl.main(["preparation", "check", "--enable-controllers", "--yes"], host=host, interactive=False) == 0


def test_real_host_write_is_atomic_and_refuses_symlinks(tmp_path):
    target = tmp_path / "conf.d" / "x.conf"
    ctl.Host().write(target, "one\n")
    ctl.Host().write(target, "two\n")
    assert target.read_text() == "two\n" and oct(target.stat().st_mode & 0o777) == "0o644"
    assert not list(target.parent.glob("*.tmp"))
    link = tmp_path / "link.conf"
    link.symlink_to(target)
    with pytest.raises(OSError, match="symlink"):
        ctl.Host().write(link, "x")


def doctor_host(**options):
    host = good_host(**options)
    host.commands.update({
        "docker version": (0, "28.0.1"),
        "docker compose": lambda args: (0, "2.40.0") if args[2] == "version" else (
            (0, json.dumps([{"Service": name, "State": "running", "Health": "healthy"}
                            for name in ("frontend", "media-node", "control-plane")])) if args[2] == "ps" and "--format" in args and args[-1] == "json" else
            (0, "frontend\ncontrol-plane\nmedia-node") if args[2] == "config" else (0, "running (healthy)")),
        "hostname": (0, "10.0.0.5 172.17.0.1"),
        "lsof": (1, ""),
    })
    host.tools |= {"docker"}
    host.disk_free = lambda path: "40.0 GiB"
    return host


def doctor_install(tmp_path, target="full", extra_env=""):
    folder = make_install(tmp_path / "inst", target)
    (folder / ".env").write_text("FLUXOMNI_VERSION=26.4.0\nFLUXOMNI_PUBLIC_HOST=10.0.0.5\n" + extra_env)
    (folder / "data").mkdir()
    (folder / "data" / "state.db").write_text("x")
    return ctl.Install(folder, target)


def test_doctor_passes_on_a_healthy_full_install(tmp_path, capsys):
    install = doctor_install(tmp_path, extra_env="FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=t\n")
    assert ctl.doctor(install, doctor_host(), environ={}) == 0
    output = capsys.readouterr().out
    assert "Internal Auth Token configured" in output and "control-plane container" in output
    assert "Port 80 (Web UI) available" in output and "No failed checks." in output


def test_doctor_rejects_invalid_dvr_retention(tmp_path, capsys):
    install = doctor_install(
        tmp_path,
        extra_env="FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=t\nFLUXOMNI_DVR_RETENTION_MAX_BYTES=1.5\n",
    )
    assert ctl.doctor(install, doctor_host(), environ={}) == 1
    assert "FLUXOMNI_DVR_RETENTION_MAX_BYTES is not a non-negative integer" in capsys.readouterr().out


def test_doctor_reports_failures_and_exit_code(tmp_path, capsys):
    install = doctor_install(tmp_path)
    host = doctor_host()
    host.commands["docker compose"] = lambda args: (0, "2.40.0") if args[2] == "version" else (
        (0, "{}") if args[-1] == "json" else (0, "frontend\nmedia-node") if args[2] == "config" else (0, "exited (1)"))
    assert ctl.doctor(install, host, environ={}) == 1
    output = capsys.readouterr().out
    assert "Internal Auth Token MISSING" in output and "frontend container NOT running" in output
    assert "Checks failed." in output


def test_doctor_standalone_node_credential_and_private_node(tmp_path, capsys):
    folder = make_install(tmp_path / "node", "media-node")
    (folder / ".env").write_text("FLUXOMNI_VERSION=26.4.0\nFLUXOMNI_NODE_CREDENTIAL_FILE=node-secrets/credential\n")
    install = ctl.Install(folder, "media-node")
    assert ctl.doctor(install, doctor_host(), environ={}) == 1
    assert "Node credential missing" in capsys.readouterr().out
    (folder / "node-secrets").mkdir()
    (folder / "node-secrets" / "credential").write_text("secret")
    assert ctl.doctor(install, doctor_host(), environ={}) == 0
    output = capsys.readouterr().out
    assert "Private node" in output and "Web UI" not in output and "RTMP" not in output


def test_doctor_warns_on_unknown_public_host_and_busy_port(tmp_path, capsys):
    install = doctor_install(tmp_path)
    (install.path / ".env").write_text("FLUXOMNI_VERSION=26.4.0\nFLUXOMNI_PUBLIC_HOST=192.0.2.9\nFLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=t\n")
    host = doctor_host()
    host.commands["lsof"] = (0, "COMMAND PID\nnginx 12 root")
    ctl.doctor(install, host, environ={})
    output = capsys.readouterr().out
    assert "NOT found in host IPs" in output and "in use by another process" in output


def test_doctor_command_uses_the_selected_install(tmp_path, capsys):
    install = doctor_install(tmp_path, extra_env="FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=t\n")
    assert ctl.main(["--dir", str(install.path), "doctor"], host=doctor_host(), interactive=False, environ={"HOME": str(tmp_path)}) == 0
    assert str(install.path.resolve()) in capsys.readouterr().out


@pytest.mark.parametrize("version,supported", [
    ("26.4.0", True), ("v26.4.1", True), ("v27.0.0", True), ("v26.10.0", True), ("latest", True), ("edge", True), ("", True),
    ("v26.3.2", False), ("26.3.9", False), ("v25.12.0", False), ("garbage", False),
])
def test_version_support(version, supported):
    assert ctl.version_supported(version) is supported


def test_check_support_refuses_old_installs_with_an_upgrade_hint(tmp_path, capsys):
    folder = make_install(tmp_path / "old", "full")
    (folder / ".env").write_text("FLUXOMNI_VERSION=v26.3.2\n")
    assert ctl.main(["--dir", str(folder), "check-support"], environ={"HOME": str(tmp_path)}, interactive=False) == 1
    assert "supports v26.4.0 and newer" in capsys.readouterr().err
    (folder / ".env").write_text("FLUXOMNI_VERSION=26.4.0\n")
    assert ctl.main(["--dir", str(folder), "check-support"], environ={"HOME": str(tmp_path)}, interactive=False) == 0


def test_doctor_wrapper_calls_the_tool_by_absolute_path_with_its_own_folder(tmp_path):
    folder = tmp_path / "install"
    folder.mkdir()
    wrapper = folder / "doctor.sh"
    wrapper.write_text((ROOT / "doctor.sh").read_text())
    tool = tmp_path / "ctl"
    tool.write_text("#!/bin/sh\necho \"called: $*\"\n")
    tool.chmod(0o755)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path / "nohome")}
    done = subprocess.run(["bash", str(wrapper)], env={**env, "FLUXOMNICTL": str(tool)}, capture_output=True, text=True, check=False)
    assert done.returncode == 0 and done.stdout.strip() == f"called: --dir {folder.resolve()} doctor"
    missing = subprocess.run(["bash", str(wrapper)], env=env, capture_output=True, text=True, check=False)
    assert missing.returncode == 1 and "bash install.sh tools" in missing.stderr


def test_version_edge_cases_and_last_line_wins(tmp_path):
    for odd in ("26.4.0abc", "v26.4", "stable", "26.4.0-rc1x y"):
        assert ctl.version_supported(odd) is False
    assert ctl.version_supported("v26.5.0-rc.1") is True
    env = tmp_path / ".env"
    env.write_text("FLUXOMNI_VERSION=v26.3.2\nFLUXOMNI_VERSION=26.4.0\n")
    assert ctl.read_env_value(env, "FLUXOMNI_VERSION") == "26.4.0"


def test_doctor_reads_addresses_on_macos_and_survives_disk_errors(tmp_path, capsys):
    host = doctor_host()
    host.commands["hostname"] = (1, "")
    host.commands["ip"] = (127, "")
    host.commands["ifconfig"] = (0, "lo0: inet 127.0.0.1\nen0: inet 192.168.1.9 netmask 0xffffff00")
    assert ctl.host_addresses(host) == ["192.168.1.9"]

    def broken(path):
        raise OSError("gone")

    host.disk_free = broken
    install = doctor_install(tmp_path, extra_env="FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=t\n")
    ctl.doctor(install, host, environ={})
    assert "cannot read" in capsys.readouterr().out


class StubRunner:
    """Records launcher calls. A test that expects refusal leaves calls empty."""

    def __init__(self, status=0):
        self.status = status
        self.calls = []

    def __call__(self, argv, env):
        self.calls.append((list(argv), dict(env)))
        return self.status


def installer_file(path):
    path.write_text("#!/bin/sh\nexit 0\n")
    return path


def upgrade_main(home, folder, args, environ=None, runner=None, interactive=True, ask=lambda _: "yes"):
    stub = runner or StubRunner()
    code = ctl.main(
        ["--dir", str(folder), "upgrade", *args],
        environ={"HOME": str(home), **(environ or {})},
        cwd=home,
        interactive=interactive,
        ask=ask,
        runner=stub,
    )
    return code, stub


def assert_refused(capsys, code, stub):
    assert code == 1
    assert stub.calls == []
    assert capsys.readouterr().err.startswith("Error: ")


# @lat: [[installation#Pinned upgrade command tests]]
@pytest.mark.parametrize(
    ("target", "mode", "confirm"),
    [
        ("full", "initial", "--confirm-execution-stopped"),
        ("full", "drained", None),
        ("media-node", "node", "--confirm-control-plane-ready"),
    ],
)
def test_upgrade_passes_the_documented_launcher_call(home, tmp_path, target, mode, confirm):
    folder = make_install(home / "install", target)
    installer = installer_file(tmp_path / "fluxomni-install.sh")
    caller = {
        "FLUXOMNI_DIR": "~/install",
        "FLUXOMNI_VERSION": "v26.4.1",
        "FLUXOMNI_MEDIA_NODE_CAPABILITIES": "public_ingest",
    }
    args = ["--installer", str(installer), "--version", "v26.4.1", "--capacity-upgrade", mode]
    if confirm:
        args.append(confirm)
    code, stub = upgrade_main(home, folder, args, caller)
    assert code == 0
    argv, env = stub.calls[0]
    expected = [str(installer), target, "--capacity-upgrade", mode]
    if confirm:
        expected.append(confirm)
    assert argv == expected
    assert env["FLUXOMNI_DIR"] == str(folder.resolve())
    assert env["FLUXOMNI_VERSION"] == "v26.4.1"
    assert env["FLUXOMNI_MEDIA_NODE_CAPABILITIES"] == "public_ingest"
    assert "FLUXOMNI_CAPACITY_UPGRADE_STOPPED" not in env
    assert "FLUXOMNI_SELFHOST_REF" not in env
    assert "FLUXOMNI_REPO_RAW" not in env
    assert caller["FLUXOMNI_VERSION"] == "v26.4.1"
    assert "FLUXOMNI_UPGRADE_GARAGE" not in env
    assert "FLUXOMNI_UPGRADE_HTTPS" not in env


def test_upgrade_plan_names_garage_and_https(home, tmp_path, capsys):
    folder = make_install(home / "fluxomni", "full")
    installer = installer_file(tmp_path / "install.sh")
    args = ["--installer", str(installer), "--version", "v26.4.1", "--capacity-upgrade", "drained", "--garage", "on", "--https", "off"]
    code, stub = upgrade_main(home, folder, args)
    assert code == 0
    env = stub.calls[0][1]
    assert env["FLUXOMNI_UPGRADE_GARAGE"] == "on"
    assert env["FLUXOMNI_UPGRADE_HTTPS"] == "off"
    text = capsys.readouterr().out
    assert "Garage: on. HTTPS: off." in text


def test_upgrade_options_are_full_install_only(home, tmp_path, capsys):
    folder = make_install(home / "fluxomni-media-node", "media-node")
    installer = installer_file(tmp_path / "install.sh")
    args = ["--installer", str(installer), "--version", "v26.4.1", "--capacity-upgrade", "node", "--confirm-control-plane-ready", "--garage", "off"]
    code, stub = upgrade_main(home, folder, args)
    assert_refused(capsys, code, stub)


def test_upgrade_help_keeps_the_manual_steps(capsys):
    with pytest.raises(SystemExit) as caught:
        ctl.main(["upgrade", "--help"])
    assert caught.value.code == 0
    text = " ".join(capsys.readouterr().out.split())
    assert "This does not replace backup, route drain, external execution stop, or the capacity guide." in text


@pytest.mark.parametrize("pin", ["", "latest", "edge", "26.4.1", "v26.4", "v26.4.1-rc1", "v26.4.1 "])
def test_upgrade_refuses_unpinned_versions(home, tmp_path, capsys, pin):
    folder = make_install(home / "fluxomni", "full")
    installer = installer_file(tmp_path / "install.sh")
    args = ["--installer", str(installer), "--capacity-upgrade", "drained"]
    if pin is not None:
        args.extend(["--version", pin])
    code, stub = upgrade_main(home, folder, args)
    assert_refused(capsys, code, stub)


def test_upgrade_refuses_an_omitted_version_or_mode(home, tmp_path, capsys):
    folder = make_install(home / "fluxomni", "full")
    installer = installer_file(tmp_path / "install.sh")
    code, stub = upgrade_main(home, folder, ["--installer", str(installer), "--capacity-upgrade", "drained"])
    assert_refused(capsys, code, stub)
    code, stub = upgrade_main(home, folder, ["--installer", str(installer), "--version", "v26.4.1"])
    assert_refused(capsys, code, stub)


def test_upgrade_refuses_a_missing_directory_or_symlink_installer(home, tmp_path, capsys):
    folder = make_install(home / "fluxomni", "full")
    missing = tmp_path / "missing.sh"
    code, stub = upgrade_main(home, folder, ["--installer", str(missing), "--version", "v26.4.1", "--capacity-upgrade", "drained"])
    assert_refused(capsys, code, stub)
    directory = tmp_path / "install-dir"
    directory.mkdir()
    code, stub = upgrade_main(home, folder, ["--installer", str(directory), "--version", "v26.4.1", "--capacity-upgrade", "drained"])
    assert_refused(capsys, code, stub)
    target = installer_file(tmp_path / "real.sh")
    link = tmp_path / "install.sh"
    link.symlink_to(target)
    code, stub = upgrade_main(home, folder, ["--installer", str(link), "--version", "v26.4.1", "--capacity-upgrade", "drained"])
    assert_refused(capsys, code, stub)


def test_upgrade_refuses_a_missing_installer_flag(home, capsys):
    folder = make_install(home / "fluxomni", "full")
    code, stub = upgrade_main(home, folder, ["--version", "v26.4.1", "--capacity-upgrade", "drained"])
    assert_refused(capsys, code, stub)


def test_upgrade_fails_closed_when_env_dir_or_version_differs(home, tmp_path, capsys):
    folder = make_install(home / "fluxomni", "full")
    installer = installer_file(tmp_path / "install.sh")
    args = ["--installer", str(installer), "--version", "v26.4.1", "--capacity-upgrade", "drained"]
    code, stub = upgrade_main(home, folder, args, {"FLUXOMNI_DIR": str(home / "other")})
    assert_refused(capsys, code, stub)
    code, stub = upgrade_main(home, folder, args, {"FLUXOMNI_VERSION": "v26.4.0"})
    assert_refused(capsys, code, stub)
    code, stub = upgrade_main(home, folder, args, {"FLUXOMNI_VERSION": ""})
    assert_refused(capsys, code, stub)
    code, stub = upgrade_main(home, folder, args, {"FLUXOMNI_DIR": " "})
    assert_refused(capsys, code, stub)


def test_upgrade_refuses_release_source_overrides(home, tmp_path, capsys):
    folder = make_install(home / "fluxomni", "full")
    installer = installer_file(tmp_path / "install.sh")
    args = ["--installer", str(installer), "--version", "v26.4.1", "--capacity-upgrade", "drained"]
    code, stub = upgrade_main(home, folder, args, {"FLUXOMNI_SELFHOST_REF": "main"})
    assert code == 1 and stub.calls == []
    assert "FLUXOMNI_SELFHOST_REF" in capsys.readouterr().err
    code, stub = upgrade_main(home, folder, args, {"FLUXOMNI_REPO_RAW": "https://example.invalid/raw"})
    assert code == 1 and stub.calls == []
    assert "FLUXOMNI_REPO_RAW" in capsys.readouterr().err
    code, stub = upgrade_main(
        home,
        folder,
        args,
        {"FLUXOMNI_SELFHOST_REF": "main", "FLUXOMNI_REPO_RAW": "https://example.invalid/raw"},
    )
    assert code == 1 and stub.calls == []
    err = capsys.readouterr().err
    assert err.startswith("Error: ")
    assert "FLUXOMNI_SELFHOST_REF" in err and "FLUXOMNI_REPO_RAW" in err
    code, stub = upgrade_main(home, folder, args, {"FLUXOMNI_SELFHOST_REF": " ", "FLUXOMNI_REPO_RAW": ""})
    assert code == 1 and stub.calls == []
    assert "FLUXOMNI_SELFHOST_REF" in capsys.readouterr().err
    code, stub = upgrade_main(home, folder, args, {"FLUXOMNI_SELFHOST_REF": "", "FLUXOMNI_REPO_RAW": ""})
    assert code == 0 and len(stub.calls) == 1


@pytest.mark.parametrize(
    ("target", "mode", "extra"),
    [
        ("full", "node", ["--confirm-control-plane-ready"]),
        ("full", "initial", []),
        ("full", "drained", ["--confirm-execution-stopped"]),
        ("media-node", "initial", ["--confirm-execution-stopped"]),
        ("media-node", "drained", []),
        ("media-node", "node", []),
        ("media-node", "node", ["--confirm-execution-stopped"]),
        ("full", "initial", ["--confirm-execution-stopped", "--confirm-control-plane-ready"]),
    ],
)
def test_upgrade_refuses_mode_mismatch_and_does_not_invent_confirmation(home, tmp_path, capsys, target, mode, extra):
    folder = make_install(home / "install", target)
    installer = installer_file(tmp_path / "install.sh")
    args = ["--installer", str(installer), "--version", "v26.4.1", "--capacity-upgrade", mode, *extra]
    code, stub = upgrade_main(home, folder, [*args, "--yes"], ask=must_not_ask)
    assert_refused(capsys, code, stub)


@pytest.mark.parametrize(("interactive", "yes", "answer", "status"), [
    (True, False, "y", 0), (True, False, " YES ", 0), (True, False, "", 1),
    (True, True, "no", 1), (True, False, EOFError(), 1),
    (True, False, KeyboardInterrupt(), 1), (False, False, None, 1), (False, True, None, 0),
])
def test_upgrade_prints_plan_and_requires_proceed(home, tmp_path, capsys, interactive, yes, answer, status):
    folder = make_install(home / "fluxomni", "full")
    installer = installer_file(tmp_path / "install.sh")
    args = ["--installer", str(installer), "--version", "v26.4.1", "--capacity-upgrade", "drained"]
    prompts = []
    output = []

    def ask(question):
        prompts.append(question)
        output.append(capsys.readouterr().out)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    code, stub = upgrade_main(home, folder, args + (["--yes"] if yes else []), interactive=interactive, ask=ask)
    out = capsys.readouterr()
    plan = "".join(output) + out.out
    assert all(term in plan for term in (str(folder), "full", "v26.4.1", "drained"))
    assert "does not disable or restore routes, take a backup, or replace the capacity guide" in plan
    assert prompts == (["Proceed with this upgrade? [y/N] "] if interactive else [])
    assert code == status and len(stub.calls) == (1 if status == 0 else 0)
    if status:
        assert out.err.startswith("Error: ")
    else:
        assert "--yes" not in stub.calls[0][0]


def test_upgrade_propagates_a_nonzero_runner_status(home, tmp_path, capsys):
    folder = make_install(home / "fluxomni", "full")
    installer = installer_file(tmp_path / "install.sh")
    code, stub = upgrade_main(
        home,
        folder,
        ["--installer", str(installer), "--version", "v26.4.1", "--capacity-upgrade", "drained"],
        runner=StubRunner(status=3),
    )
    assert code == 3
    assert len(stub.calls) == 1
    assert capsys.readouterr().err == ""


def test_upgrade_resolves_the_installer_before_the_runner(home, tmp_path, monkeypatch):
    folder = make_install(home / "fluxomni", "full")
    work = tmp_path / "work"
    work.mkdir()
    installer = installer_file(work / "install.sh")
    monkeypatch.chdir(work)
    code, stub = upgrade_main(home, folder, ["--installer", "install.sh", "--version", "v26.4.1", "--capacity-upgrade", "drained"])
    assert code == 0
    assert stub.calls[0][0][0] == str(installer.resolve())


def test_default_runner_uses_the_checked_file_even_when_it_is_not_executable(home, tmp_path, monkeypatch):
    folder = make_install(home / "fluxomni", "full")
    work = tmp_path / "work"
    work.mkdir()
    marker = tmp_path / "ran"
    installer = work / "install.sh"
    installer.write_text(f"#!/bin/sh\necho LOCAL > {marker}\n")
    decoy_dir = tmp_path / "bin"
    decoy_dir.mkdir()
    decoy = decoy_dir / "install.sh"
    decoy.write_text(f"#!/bin/sh\necho PATH > {marker}\n")
    decoy.chmod(0o755)
    monkeypatch.chdir(work)
    code = ctl.main(
        ["--dir", str(folder), "upgrade", "--installer", "install.sh", "--version", "v26.4.1", "--capacity-upgrade", "drained", "--yes"],
        environ={"HOME": str(home), "PATH": f"{decoy_dir}:/usr/bin:/bin"},
        cwd=home,
        interactive=False,
    )
    assert code == 0
    assert marker.read_text().strip() == "LOCAL"


def test_default_runner_reports_a_killed_installer_as_a_shell_status(home, tmp_path, capsys):
    folder = make_install(home / "fluxomni", "full")
    script = tmp_path / "sig.sh"
    script.write_text("#!/bin/sh\nkill -TERM $$\n")
    code = ctl.main(
        ["--dir", str(folder), "upgrade", "--installer", str(script), "--version", "v26.4.1", "--capacity-upgrade", "drained", "--yes"],
        environ={"HOME": str(home), "PATH": "/usr/bin:/bin"},
        cwd=home,
        interactive=False,
    )
    assert code == 143
    assert capsys.readouterr().err == ""


def test_upgrade_does_not_call_the_runner_when_no_install_is_selected(home, tmp_path, capsys):
    installer = installer_file(tmp_path / "install.sh")
    stub = StubRunner()
    code = ctl.main(
        ["upgrade", "--installer", str(installer), "--version", "v26.4.1", "--capacity-upgrade", "drained"],
        environ={"HOME": str(home)},
        cwd=home,
        interactive=False,
        runner=stub,
    )
    assert_refused(capsys, code, stub)


def test_external_bucket_setup_is_private_and_refuses_destination_change(tmp_path, capsys):
    args = ["--dir", str(tmp_path), "configure-s3", "--region", "hel1",
            "--endpoint", "https://hel1.your-objectstorage.com", "--bucket", "demo"]
    credentials = {"AWS_ACCESS_KEY_ID": "sample-key", "AWS_SECRET_ACCESS_KEY": "example-secret"}
    assert ctl.main(args, environ=credentials) == 0
    file = tmp_path / "object-storage" / "external.env"
    assert file.stat().st_mode & 0o777 == 0o600
    initial = file.read_text()
    assert "bucket=demo" in initial
    assert ctl.main([*args[:-1], "other"], environ=credentials) == 1
    assert file.read_text() == initial
    captured = capsys.readouterr()
    assert "example-secret" not in captured.out + captured.err


S3_ARGS = ["configure-s3", "--region", "hel1", "--endpoint", "https://hel1.your-objectstorage.com", "--bucket", "flx"]
S3_ENV = {"AWS_ACCESS_KEY_ID": "sample-key", "AWS_SECRET_ACCESS_KEY": "example-secret"}


# @lat: [[installation#S3 directory selection]]
def test_configure_s3_uses_only_selected_folder(tmp_path):
    current = make_install(tmp_path / "current", "full")
    other = make_install(tmp_path / "other", "full")
    env = dict(S3_ENV, FLUXOMNI_DIR=str(other))
    output = "object-storage/external.env"
    assert ctl.main(S3_ARGS, environ=env, cwd=current) == 0
    assert (other / output).is_file()
    assert not (current / output).exists()
    assert ctl.main(S3_ARGS, environ=S3_ENV, cwd=current) == 0
    assert (current / output).is_file()
    assert ctl.main(["--dir", "new", *S3_ARGS], environ=env, cwd=tmp_path) == 0
    assert (tmp_path / "new" / output).is_file()


def test_configure_s3_refuses_unrelated_node_and_garage(home):
    full = make_install(home / "fluxomni", "full")
    node = make_install(home / "node", "media-node")
    env = dict(S3_ENV, HOME=str(home))
    for folder in (home, node):
        assert ctl.main(S3_ARGS, environ=env, cwd=folder) == 1
        assert not (folder / "object-storage").exists()
    assert not (full / "object-storage").exists()
    garage = full / "object-storage/config.toml"
    garage.parent.mkdir()
    garage.write_text("existing")
    assert ctl.main(S3_ARGS, environ=env, cwd=full) == 1
    assert garage.read_text() == "existing"
    assert not (garage.parent / "external.env").exists()


# @lat: [[installation#Shell completion tests]]
@pytest.mark.parametrize("shell", [
    "bash",
    pytest.param("zsh", marks=pytest.mark.skipif(not shutil.which("zsh"), reason="zsh is unavailable")),
])
def test_completion_candidates(shell, tmp_path):
    script = ctl.completion_script(ctl.build_parser(), shell)
    if shell == "bash":
        setup = ""
        query = """
        COMP_WORDS=(fluxomnictl "$@")
        COMP_CWORD=$((${#COMP_WORDS[@]} - 1))
        _fluxomnictl
        printf '%s\\n' "${COMPREPLY[@]}"
        """
    else:
        setup = 'compdef() { :; }; compadd() { shift; print -l -- "$@"; }'
        query = """
        words=(fluxomnictl "$@")
        CURRENT=${#words[@]}
        _fluxomnictl
        """
    for args, expected in [
        ([], "configure-s3"),
        (["--dir", "my install", "configure-s3"], "--bucket"),
        (["configure-s3", "--region"], "hel1"),
        (["configure-s3", "--endpoint"], "https://hel1.your-objectstorage.com"),
        (["upgrade", "--garage"], "off"),
        (["preparation", "check"], "--enable-controllers"),
        (["--target"], "media-node"),
    ]:
        result = subprocess.run([shell, "-c", setup + "\n" + script + "\n" + query, shell, *args, ""],
                                check=True, capture_output=True, text=True, cwd=tmp_path)
        assert expected in result.stdout.splitlines()


# @lat: [[installation#Service health checks]]
@pytest.mark.parametrize("ps", [(1, "denied"), (0, ""), (0, "[]"),
                                (0, '{"Service":"media-node","State":"running","Health":"unhealthy"}')])
def test_unhealthy_or_unknown_service_status(tmp_path, ps):
    install = doctor_install(tmp_path, "media-node", extra_env="FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=t\n")
    host = doctor_host()
    host.commands["docker compose"] = lambda args: ps if args[2] == "ps" else (0, "media-node")
    assert ctl.doctor(install, host, environ={}) == 1
    assert ctl.main([], cwd=install.path, environ={}, host=host) == 1


def test_doctor_checks_saved_port_and_daemon_access(tmp_path, capsys):
    install = doctor_install(tmp_path, extra_env="FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=t\nFLUXOMNI_FRONTEND_HTTP_PORT=127.0.0.1:19001\n")
    host = doctor_host()
    host.commands["docker version"] = (1, "denied")
    host.commands["lsof"] = (127, "")
    assert ctl.doctor(install, host, environ={}) == 1
    assert any("-iTCP:19001" in args for args in host.ran)
    assert "Port 19001 (Web UI) available" not in capsys.readouterr().out


@pytest.mark.parametrize("key", ["FLUXOMNI_UPGRADE_GARAGE", "FLUXOMNI_UPGRADE_HTTPS",
                                 "WITH_AUTO_HTTPS", "FLUXOMNI_OBJECT_STORAGE_ENABLED"])
def test_hidden_upgrade_override_stops_before_launch(home, tmp_path, key):
    folder = make_install(home / "fluxomni", "full")
    script = installer_file(tmp_path / "install.sh")
    result, runner = upgrade_main(home, folder, ["--installer", str(script), "--version", "v26.4.1",
                                                "--capacity-upgrade", "drained", "--yes"], environ={key: "1"})
    assert result == 1
    assert not runner.calls


def test_hetzner_stages_without_replacing_garage(tmp_path, capsys):
    root = make_install(tmp_path / "full", "full")
    storage = root / "object-storage"
    storage.mkdir()
    config = storage / "config.toml"
    config.write_text("original")
    args = ["storage", "configure", "hetzner", "--region", "hel1", "--bucket", "flx"]
    assert ctl.main(args, environ=S3_ENV, cwd=root) == 0
    assert (storage / "destination.env").stat().st_mode & 0o777 == 0o600
    assert "endpoint_url=https://hel1.your-objectstorage.com" in (storage / "destination.env").read_text()
    assert not (storage / "external.env").exists()
    assert config.read_text() == "original"
    assert "example-secret" not in capsys.readouterr().out


# @lat: [[installation#S3 copy verification]]
@pytest.mark.parametrize("corrupt", [False, True])
def test_copy_reads_back_even_when_length_matches(corrupt):
    from io import BytesIO

    class Bucket:
        def get_object(self, **args):
            data = self.data
            if args["Bucket"] == "new" and corrupt:
                data = b"bad"
            return {"ContentLength": 3, "Body": BytesIO(data), "Metadata": {"label": "ok"}}

        def put_object(self, **args):
            self.data = args["Body"]
            assert args["Metadata"] == {"label": "ok"}

        def head_object(self, **args):
            return {"ETag": "new-version"}

    source, target = Bucket(), Bucket()
    source.data = b"abc"
    args = (source, target, "old", "new", "files/test", 3, "old-version")
    if corrupt:
        with pytest.raises(ctl.CtlError, match="SHA-256"):
            storage_cli.copy_object(*args)
    else:
        assert storage_cli.copy_object(*args)[0] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert source.data == b"abc"


def test_storage_preflight_refuses_claims_and_enabled_routes(tmp_path):
    import sqlite3

    (tmp_path / "data").mkdir()
    with sqlite3.connect(tmp_path / "data/state.db") as db:
        db.executescript("""
        CREATE TABLE execution_control(singleton,capacity_initialized);
        INSERT INTO execution_control VALUES (1,1);
        CREATE TABLE capacity_claims(id);
        INSERT INTO capacity_claims VALUES (1);
        CREATE TABLE restreams(payload);
        CREATE TABLE files(payload);
        INSERT INTO files VALUES ('{"artifact":{"lookup":{"object_key":"sources/abc"}}}');
        """)
        with pytest.raises(ctl.CtlError, match="reservations"):
            storage_cli.library_keys(tmp_path, drained=True)
        db.executescript("""DELETE FROM capacity_claims; INSERT INTO restreams VALUES ('{"enabled":true}');""")
        with pytest.raises(ctl.CtlError, match="routes"):
            storage_cli.library_keys(tmp_path, drained=True)
        db.executescript("DELETE FROM restreams;")
        assert storage_cli.library_keys(tmp_path, drained=True) == {"sources/abc"}
        for table in ("recording_preservations", "slideshow_revisions"):
            db.execute(f"CREATE TABLE {table}(id INTEGER)")
            db.commit()
            assert storage_cli.library_keys(tmp_path, drained=True) == {"sources/abc"}
            db.execute(f"INSERT INTO {table} VALUES (1)")
            db.commit()
            with pytest.raises(ctl.CtlError, match="history requires a separate storage migration"):
                storage_cli.library_keys(tmp_path, drained=True)
            db.execute(f"DELETE FROM {table}")
            db.commit()


def test_failed_switch_restores_garage_configuration(tmp_path, monkeypatch):
    storage = tmp_path / "object-storage"
    storage.mkdir()
    backup = tmp_path / "backup"
    backup.mkdir()
    files = {
        ".env": b"FLUXOMNI_OBJECT_STORAGE_ENABLED=1\n",
        "docker-compose.yml": b"      - docker-compose.object-storage.yml\n",
        "object-storage/config.toml": b"original",
        "object-storage/credentials.env": b"private",
        "object-storage/destination.env": b"AWS_ACCESS_KEY_ID=test\n",
    }
    for name, value in files.items():
        (tmp_path / name).write_bytes(value)
        if "/" not in name:
            (backup / name).write_bytes(value)

    def compose(root, operation, *args):
        if operation == "config":
            assert (storage / "external.env").is_file()
            raise ctl.CtlError("invalid project")
        assert operation in ("stop", "rm")

    monkeypatch.setattr(storage_cli, "compose", compose)
    monkeypatch.setattr(ctl.os, "sync", lambda: None)
    with pytest.raises(ctl.CtlError, match="invalid project"):
        storage_cli.switch_storage(tmp_path, backup, files["object-storage/destination.env"])
    for name, value in files.items():
        assert (tmp_path / name).read_bytes() == value
    assert not (storage / "external.env").exists()
    assert not (tmp_path / "compose.external-s3.yml").exists()
    assert not (tmp_path / ".storage-migration-pending").exists()


@pytest.mark.parametrize("exported", [True, False])
def test_migration_refuses_automatic_update_profile(tmp_path, monkeypatch, exported):
    monkeypatch.delenv("COMPOSE_PROFILES", raising=False)
    if exported:
        monkeypatch.setenv("COMPOSE_PROFILES", "auto-update")
    else:
        (tmp_path / ".env").write_text("COMPOSE_PROFILES=auto-update\n")
    def unexpected_docker(*args, **kwargs):
        raise AssertionError("Docker called")

    monkeypatch.setattr(ctl.subprocess, "check_output", unexpected_docker)
    with pytest.raises(ctl.CtlError, match="COMPOSE_PROFILES"):
        storage_cli.active_garage(tmp_path, ())


@pytest.mark.skipif(not shutil.which("zsh"), reason="zsh is unavailable")
def test_zsh_autoload(tmp_path):
    (tmp_path / "_fluxomnictl").write_text(ctl.completion_script(ctl.build_parser(), "zsh-autoload"))
    result = subprocess.run(["zsh", "-fc", """
        fpath=("$PWD" $fpath)
        autoload -Uz _fluxomnictl
        compadd() { shift; print -l -- "$@"; }
        words=(fluxomnictl self-update "")
        CURRENT=3
        _fluxomnictl
    """], cwd=tmp_path, check=True, capture_output=True, text=True)
    assert "--rollback" in result.stdout.splitlines()


# @lat: [[installation#Control port report]]
@pytest.mark.parametrize("binding,external", [("", False), ("127.0.0.1:50052", False), ("0.0.0.0:50052", True), ("50052", True)])
def test_doctor_reports_whether_external_nodes_can_connect(tmp_path, capsys, binding, external):
    install = doctor_install(tmp_path, extra_env=f"FLUXOMNI_CONTROL_PLANE_INTERNAL_AUTH_TOKEN=t\nFLUXOMNI_CONTROL_PLANE_RPC_PORT={binding}\n")
    assert ctl.doctor(install, doctor_host(), environ={}) == 0
    assert ("open for external nodes" in capsys.readouterr().out) is external
