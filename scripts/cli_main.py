"""Entry point for the packaged CLI."""

import os
import sys
from pathlib import Path

import cli_release
import fluxomnictl

VERSION = "0.1.0"


def main():
    if getattr(sys, "frozen", False):
        # Host commands must use the system libraries.
        if "LD_LIBRARY_PATH_ORIG" in os.environ:
            os.environ["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH_ORIG"]
        else:
            os.environ.pop("LD_LIBRARY_PATH", None)
    return fluxomnictl.main(release=sys.modules[__name__])


def register(parser, commands):
    parser.add_argument("--version", action="version", version=f"fluxomnictl {VERSION}")
    update = commands.add_parser("self-update", help="replace only the standalone CLI")
    group = update.add_mutually_exclusive_group()
    group.add_argument("--version", help="CLI version, e.g. v0.1.0")
    group.add_argument("--rollback", action="store_true", help="restore the previous executable")


def update(args, environ, cwd):
    if not getattr(sys, "frozen", False):
        raise fluxomnictl.CtlError("run install.sh tools or use the package manager that installed this CLI")
    executable = Path(sys.executable)
    paths = [Path(args.dir or environ.get("FLUXOMNI_DIR") or cwd or Path.cwd())]
    for base in (Path.home(), Path("/opt")):
        paths.extend(base / folder for folder in fluxomnictl.DEFAULT_FOLDERS.values())
    installs = list(dict.fromkeys(path.resolve() for path in paths if fluxomnictl.install_target(path)))
    if (args.dir or environ.get("FLUXOMNI_DIR")) and not fluxomnictl.install_target(paths[0]):
        raise fluxomnictl.CtlError("invalid installation directory")
    try:
        cli_release.replace(executable, installs, args.version, args.rollback, current=VERSION)
    except cli_release.ERRORS as error:
        raise fluxomnictl.CtlError(str(error)) from None
    return 0


if __name__ == "__main__":
    sys.exit(main())
