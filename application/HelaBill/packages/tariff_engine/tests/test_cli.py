from __future__ import annotations

import json
from pathlib import Path

import pytest

from tariff_engine.cli import main

from .conftest import FIXTURES


def test_cli_prints_result(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "--tariffs",
            str(FIXTURES),
            "--start",
            "2025-03-01",
            "--end",
            "2025-03-31",
            "--units",
            "31",
        ]
    )
    assert code == 0
    assert json.loads(capsys.readouterr().out)["total"] == "369.00"


def test_cli_reports_engine_errors(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        ["--tariffs", str(FIXTURES), "--start", "2020-01-01", "--end", "2020-01-31", "--units", "5"]
    )
    assert code == 1
    assert "NO_TARIFF_FOR_DATE" in capsys.readouterr().err


def test_cli_reports_bad_arguments(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--tariffs", str(FIXTURES), "--start", "x", "--end", "y", "--units", "5"])
    assert code == 2


def test_cli_lists_skipped_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "draft.yaml").write_text("id: X\nrate: '<TRANSCRIBE>'\n", encoding="utf-8")
    code = main(
        ["--tariffs", str(tmp_path), "--start", "2025-03-01", "--end", "2025-03-31", "--units", "5"]
    )
    assert code == 1
    assert "skipped" in capsys.readouterr().err
