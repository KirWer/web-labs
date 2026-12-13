import subprocess
import sys
from pathlib import Path

import pytest


pytestmark = pytest.mark.integration

BASE_DIR = Path(__file__).resolve().parents[1]


def test_real_cli_export():

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.smoke_export",
        ],
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )

    output = result.stdout + "\n" + result.stderr

    assert result.returncode == 0, output

    assert "JSON records: 3" in output

    assert "CSV records: 3" in output

    assert "JSON after overwrite: 3" in output

    assert "CSV after overwrite: 3" in output

    assert "Required fields: 6" in output

    assert "Encoding: UTF-8" in output

    assert "JSON EXPORT TEST PASSED" in output

    assert "CSV EXPORT TEST PASSED" in output

    assert "EXPORT CONSISTENCY TEST PASSED" in output

    assert "UNICODE TEST PASSED" in output

    assert "OUTPUT OVERWRITE TEST PASSED" in output

    assert "LOGGING TEST PASSED" in output

    assert "REAL CLI EXPORT TEST PASSED" in output

    assert "Traceback (most recent call last)" not in output