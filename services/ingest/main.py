"""Catalogue ingest job — on-demand or scheduled.

    python -m services.ingest.main parse-catalogue /path/to/file.csv

Exits 0 when the file has at least one valid row or zero data rows; non-zero on I/O errors
or when every data row failed (no valid rows and rows were present).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from services.ingest.csv import parse_catalogue_csv


def _parse_catalogue(path: Path) -> int:
    data = path.read_bytes()
    result = parse_catalogue_csv(data)
    summary = {
        "path": str(path),
        "rows_total": result.report.rows_total,
        "rows_ok": result.report.rows_ok,
        "rows_skipped": result.report.rows_skipped,
        "errors": [e.model_dump() for e in result.report.errors],
    }
    print(json.dumps(summary, indent=2))
    if result.report.rows_total > 0 and result.report.rows_ok == 0:
        return 1
    return 0


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="ingest", description="Catalogue CSV ingest job")
    commands = parser.add_subparsers(dest="command", required=True)
    parse_cmd = commands.add_parser("parse-catalogue", help="parse a catalogue CSV file")
    parse_cmd.add_argument("path", type=Path, help="UTF-8 CSV path")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.command == "parse-catalogue":
        if not args.path.is_file():
            print(f"not a file: {args.path}", file=sys.stderr)
            return 2
        return _parse_catalogue(args.path)
    return 2


if __name__ == "__main__":
    sys.exit(main())