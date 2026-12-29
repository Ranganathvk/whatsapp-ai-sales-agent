"""Ingest job CLI (`services.ingest.main`) tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from services.ingest.main import main

_CSV_HEADER = (
    "item_id,item_type,name,category,price_or_fee,size_or_duration,"
    "target_audience,description,key_details,source_url\n"
)
_VALID_ROW = (
    "ABH-001,Product,Serum,Skincare,1499,30ml,All,Desc,Key,https://example.com\n"
)


def test_main_requires_a_subcommand() -> None:
    with pytest.raises(SystemExit):
        main([])


def test_parse_catalogue_reads_utf8_bom_file(tmp_path: Path, capsys) -> None:
    path = tmp_path / "bom.csv"
    path.write_bytes(_CSV_HEADER.encode("utf-8-sig") + _VALID_ROW.encode("utf-8"))

    assert main(["parse-catalogue", str(path)]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["rows_ok"] == 1


def test_parse_catalogue_exits_zero_and_prints_summary(tmp_path: Path, capsys) -> None:
    path = tmp_path / "catalogue.csv"
    path.write_text(_CSV_HEADER + _VALID_ROW, encoding="utf-8")

    code = main(["parse-catalogue", str(path)])

    assert code == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["rows_total"] == 1
    assert summary["rows_ok"] == 1
    assert summary["rows_skipped"] == 0
    assert summary["errors"] == []


def test_parse_catalogue_exits_zero_when_only_header_present(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text(_CSV_HEADER, encoding="utf-8")

    assert main(["parse-catalogue", str(path)]) == 0


def test_parse_catalogue_exits_one_when_every_data_row_fails(tmp_path: Path) -> None:
    path = tmp_path / "bad.csv"
    path.write_text(
        _CSV_HEADER + "ABH-001,Webinar,Serum,Skincare,1499,30ml,All,Desc,Key,\n",
        encoding="utf-8",
    )

    assert main(["parse-catalogue", str(path)]) == 1


def test_parse_catalogue_exits_two_when_file_missing(capsys) -> None:
    missing = Path("/nonexistent/path/catalogue.csv")

    code = main(["parse-catalogue", str(missing)])

    assert code == 2
    assert "not a file" in capsys.readouterr().err


def test_main_serve_starts_uvicorn_with_ingest_app(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple] = []

    def fake_run(app: str, **kwargs: object) -> None:
        calls.append((app, kwargs))

    monkeypatch.setattr("services.ingest.main.uvicorn.run", fake_run)
    assert main(["serve"]) == 0
    assert calls == [
        (
            "services.ingest.app:app",
            {"host": "0.0.0.0", "port": 8001, "factory": False},
        )
    ]


def test_parse_catalogue_partial_success_exits_zero(tmp_path: Path, capsys) -> None:
    path = tmp_path / "mixed.csv"
    path.write_text(
        _CSV_HEADER
        + "ABH-001,Webinar,Bad,Skincare,1,1,All,Desc,Key,\n"
        + _VALID_ROW,
        encoding="utf-8",
    )

    code = main(["parse-catalogue", str(path)])

    assert code == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["rows_ok"] == 1
    assert summary["rows_skipped"] == 1