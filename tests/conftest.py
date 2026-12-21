"""Local stand-in for the immutable pre-release script."""
import hashlib
import re
from pathlib import Path

import pytest


@pytest.fixture
def bootstrap_cli():
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    script = f"""#!/usr/bin/env python3
import sys
sys.path.insert(0, {str(scripts)!r})
import fluxomnictl
sys.exit(fluxomnictl.main())
"""
    digest = hashlib.sha256(script.encode()).hexdigest()
    helper = re.sub(r"(?m)^BOOTSTRAP_SHA256 = .*", f'BOOTSTRAP_SHA256 = "{digest}"',
                    (scripts / "cli_release.py").read_text())
    return helper, script
