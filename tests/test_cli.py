from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from bank_narration.cli import main

UPI = "UPI-RAMESH STORES-ramesh@okaxis-HDFC0001234-412345678901-PAYMENT"


def test_prints_json(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([UPI]) == 0
    assert json.loads(capsys.readouterr().out)["counterparty"] == "RAMESH STORES"


def test_adds_columns_to_csv(tmp_path: Path) -> None:
    source, target = tmp_path / "in.csv", tmp_path / "out.csv"
    source.write_text(f'Date,narration,Amount\n01/01/26,{UPI},"1,200.00"\n\n02/01/26\n', encoding="utf-8-sig")
    assert main(["--csv", str(source), "-o", str(target)]) == 0
    with target.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert [r["Date"] for r in rows] == ["01/01/26", "02/01/26"]
    assert rows[0]["Amount"] == "1,200.00"
    assert rows[0]["narration_reference"] == "412345678901"
    assert rows[1]["narration_channel"] == ""


def test_csv_to_standard_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "in.csv"
    source.write_text(f"Details\n{UPI}\n", encoding="utf-8")
    assert main(["--csv", str(source), "--column", "Details"]) == 0
    assert capsys.readouterr().out.splitlines()[1].startswith(f"{UPI},UPI,,RAMESH STORES,")


def test_bad_csv_leaves_the_output_alone(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source, target = tmp_path / "in.csv", tmp_path / "out.csv"
    source.write_text("Date,Details\n", encoding="utf-8")
    target.write_text("keep", encoding="utf-8")
    assert main(["--csv", str(source), "-o", str(target)]) == 1
    assert "'Narration', found: Date, Details" in capsys.readouterr().err
    assert target.read_text(encoding="utf-8") == "keep"
    assert main(["--csv", str(tmp_path / "missing.csv")]) == 1


@pytest.mark.parametrize("to_file", [True, False])
def test_row_with_more_cells_than_the_header_is_an_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], to_file: bool
) -> None:
    source, target = tmp_path / "in.csv", tmp_path / "out.csv"
    source.write_text(
        f"Date,Narration,Amount\n01/01/26,{UPI},40.00\n02/01/26,{UPI},1,200.00\n", encoding="utf-8"
    )
    target.write_text("keep", encoding="utf-8")
    assert main(["--csv", str(source), *(["-o", str(target)] if to_file else [])]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "line 3 has 4 cells, but the header has 3" in err
    assert target.read_text(encoding="utf-8") == "keep"


def test_empty_cells_after_the_last_column_are_dropped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "in.csv"
    source.write_text(f"Date,Narration\n01/01/26,{UPI},, \n02/01/26\n", encoding="utf-8")
    assert main(["--csv", str(source)]) == 0
    rows = list(csv.DictReader(capsys.readouterr().out.splitlines()))
    assert [row["narration_channel"] for row in rows] == ["UPI", ""]
    assert all(None not in row for row in rows)


@pytest.mark.parametrize("args", [[], ["x", "--csv", "y"], ["x", "-o", "y"]])
def test_needs_one_input(args: list[str]) -> None:
    with pytest.raises(SystemExit):
        main(args)


def test_module_runs_with_non_latin_text() -> None:
    command = [sys.executable, "-m", "bank_narration", "आशा"]
    done = subprocess.run(command, capture_output=True, encoding="utf-8", check=True)
    assert json.loads(done.stdout)["raw"] == "आशा"
