"""Parse one bank narration, or add the parsed fields as columns to a CSV file."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections.abc import Sequence
from dataclasses import fields
from pathlib import Path
from typing import TextIO

from . import Narration, __version__, parse

_COLUMNS = [f.name for f in fields(Narration) if f.name != "raw"]


def _add_columns(source: TextIO, target: TextIO, column: str) -> None:
    rows = csv.reader(source)
    header = next(rows, [])
    names = [name.strip().lower() for name in header]
    wanted = column.strip().lower()
    if names.count(wanted) != 1:
        raise ValueError(f"need exactly one column named {column!r}, found: {', '.join(header) or 'none'}")
    at = names.index(wanted)
    out = csv.writer(target, lineterminator="\n")
    out.writerow(header + [f"narration_{name}" for name in _COLUMNS])
    for row in rows:
        if not row:
            continue
        while len(row) > len(header) and not row[-1].strip():
            row.pop()
        if len(row) > len(header):
            raise ValueError(
                f"line {rows.line_num} has {len(row)} cells, but the header has {len(header)}: "
                "put quotes around any value that contains a comma"
            )
        row += [""] * (len(header) - len(row))
        found = parse(row[at]).to_dict()
        out.writerow(row + ["" if found[name] is None else found[name] for name in _COLUMNS])


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bank-narration", description=__doc__)
    parser.add_argument("narration", nargs="?", help="narration to parse, printed as JSON")
    parser.add_argument(
        "--csv", type=Path, metavar="FILE", help="CSV file to read, with its header on line 1"
    )
    parser.add_argument("--column", default="Narration", help="narration column (default: %(default)s)")
    parser.add_argument("-o", "--output", type=Path, help="CSV file to write (default: standard output)")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    if (args.narration is None) == (args.csv is None):
        parser.error("give either a narration or --csv FILE")
    if args.csv is None:
        if args.output:
            parser.error("--output needs --csv")
        print(json.dumps(parse(args.narration).to_dict(), indent=2, ensure_ascii=False))
        return 0
    try:
        # Build the result first, so a bad input never leaves a half-written file.
        result = io.StringIO()
        with args.csv.open(encoding="utf-8-sig", newline="") as source:
            _add_columns(source, result, args.column)
        if args.output is None:
            sys.stdout.write(result.getvalue())
        else:
            args.output.write_bytes(result.getvalue().encode("utf-8"))
    except (OSError, ValueError, csv.Error) as error:
        print(f"bank-narration: {error}", file=sys.stderr)
        return 1
    return 0


def run() -> None:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
