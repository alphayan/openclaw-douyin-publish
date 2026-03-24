"""Optional subprocess smoke: CLI check-login exit code (same profile as E2E)."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest


@pytest.mark.e2e_douyin
def test_e2e_cli_check_login_smoke() -> None:
    """Requires logged-in profile; validates ``sys.executable -m douyin_publisher.cli check-login``."""
    profile = os.environ["DOUYIN_E2E_PROFILE_DIR"]
    env = {**os.environ, "DOUYIN_PY_NO_PAUSE": "1"}
    r = subprocess.run(
        [
            sys.executable,
            "-m",
            "douyin_publisher.cli",
            "--legacy-profile",
            "check-login",
            "--profile",
            profile,
        ],
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
    )
    assert r.returncode == 0, (
        f"check-login exited {r.returncode}; stderr={r.stderr!r} stdout={r.stdout!r}"
    )
