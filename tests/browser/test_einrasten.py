"""Magnetisches Einrasten im Editor: bindet snap_tests.py ein (eigener Chromium, CDP)."""
import os
import subprocess
import sys
from pathlib import Path


def test_einrasten(admin):  # admin: stellt sicher, dass das Startkonto nutzbar ist
    lauf = subprocess.run([sys.executable, str(Path(__file__).with_name("snap_tests.py"))],
                          capture_output=True, text=True, timeout=150,
                          env={**os.environ, "CHROMIUM": os.environ.get("CHROMIUM", "/usr/bin/chromium")})
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
