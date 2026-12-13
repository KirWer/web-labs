import subprocess
import sys
from pathlib import Path

import pytest


pytestmark = pytest.mark.integration

BASE_DIR = Path(__file__).resolve().parents[1]


def test_real_scrapy_pipeline_chain():
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.smoke_pipelines",
        ],
        cwd=BASE_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )

    output = result.stdout + "\n" + result.stderr

    assert result.returncode == 0, output

    assert (
        "REAL SCRAPY PIPELINE TEST PASSED"
        in output
    ), output

    assert "TypeError" not in output
    assert "Traceback (most recent call last)" not in output