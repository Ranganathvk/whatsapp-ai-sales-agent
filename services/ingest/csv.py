"""CSV catalogue parser (RAG_DESIGN §4.3–4.4)."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass

from pydantic import ValidationError

from pkg.models.knowledge import CatalogueItemRow, ParseReport, ParseRowError

CANONICAL_COLUMNS = (
    "item_id",
    "item_type",
    "name",
    "category",
    "price_or_fee",
    "size_or_duration",
    "target_audience",
    "description",
    "key_details",
    "source_url",
)

HEADER_ALIASES: dict[str, str] = {
    "tem_id": "item_id",
}

_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002700-\U000027BF"
    "\U0001F600-\U0001F64F"
    "\U00002600-\U000026FF"
    "]+",
    flags=re.UNICODE,
)
_HASHTAG_RE = re.compile(r"#\w+", flags=re.UNICODE)


@dataclass(frozen=True, slots=True)
class ParseCatalogueResult:
    rows: list[CatalogueItemRow]
    report: ParseReport


def _normalize_header(name: str) -> str:
    key = name.strip().lower()
    return HEADER_ALIASES.get(key, key)


def _empty_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    return trimmed if trimmed else None


def clean_description(text: str | None) -> str | None:
    """Strip hashtags and emoji from catalogue description (§4.4)."""
    cleaned = _empty_to_none(text)
    if cleaned is None:
        return None
    without_tags = _HASHTAG_RE.sub("", cleaned)
    without_emoji = _EMOJI_RE.sub("", without_tags)
    collapsed = re.sub(r"\s+", " ", without_emoji).strip()
    return collapsed or None


def _map_headers(raw_fieldnames: list[str] | None) -> tuple[dict[str, str], list[str]]:
    """Build canonical→file header map; columns outside ``CANONICAL_COLUMNS`` are ignored."""
    if not raw_fieldnames:
        return {}, list(CANONICAL_COLUMNS)
    by_canonical: dict[str, str] = {}
    for raw in raw_fieldnames:
        if raw is None:
            continue
        canonical = _normalize_header(raw)
        if canonical in CANONICAL_COLUMNS and canonical not in by_canonical:
            by_canonical[canonical] = raw
    missing = [col for col in CANONICAL_COLUMNS if col not in by_canonical]
    return by_canonical, missing


def _row_dict(
    record: dict[str, str | None], header_map: dict[str, str]
) -> dict[str, str | None]:
    return {
        canonical: record.get(original_header)
        for canonical, original_header in header_map.items()
    }


def parse_catalogue_csv(
    data: bytes | str,
    *,
    preview_limit: int = 5,
) -> ParseCatalogueResult:
    """Parse CSV bytes; skip invalid data rows and aggregate a parse report (RAG-010).

    Files may include extra header columns or trailing row values; only
    ``CANONICAL_COLUMNS`` are mapped into ``CatalogueItemRow`` (extras are ignored).
    """
    text = data.decode("utf-8-sig") if isinstance(data, bytes) else data
    # csv discards row values past the header width when restkey is unset.
    reader = csv.DictReader(io.StringIO(text, newline=""))
    header_map, missing = _map_headers(reader.fieldnames)

    if missing:
        report = ParseReport(
            rows_total=0,
            rows_ok=0,
            rows_skipped=0,
            errors=[
                ParseRowError(
                    row_number=1,
                    message=f"missing required columns: {', '.join(missing)}",
                )
            ],
            preview=[],
        )
        return ParseCatalogueResult(rows=[], report=report)

    rows: list[CatalogueItemRow] = []
    errors: list[ParseRowError] = []
    seen_external_ids: set[str] = set()
    rows_total = 0

    for row_number, record in enumerate(reader, start=2):
        rows_total += 1
        cells = _row_dict(record, header_map)  # unknown record keys / extra columns skipped
        external_id = _empty_to_none(cells.get("item_id"))
        if external_id is None:
            errors.append(
                ParseRowError(row_number=row_number, message="item_id is required")
            )
            continue
        if external_id in seen_external_ids:
            errors.append(
                ParseRowError(
                    row_number=row_number,
                    message=f"duplicate item_id {external_id!r} in file",
                )
            )
            continue

        name = _empty_to_none(cells.get("name"))
        if name is None:
            errors.append(
                ParseRowError(row_number=row_number, message="name is required")
            )
            continue

        item_type_raw = _empty_to_none(cells.get("item_type"))
        if item_type_raw is None:
            errors.append(
                ParseRowError(row_number=row_number, message="item_type is required")
            )
            continue

        payload = {
            "external_item_id": external_id,
            "item_type": item_type_raw,
            "name": name,
            "category": _empty_to_none(cells.get("category")),
            "price_or_fee": _empty_to_none(cells.get("price_or_fee")),
            "size_or_duration": _empty_to_none(cells.get("size_or_duration")),
            "target_audience": _empty_to_none(cells.get("target_audience")),
            "description": clean_description(cells.get("description")),
            "key_details": _empty_to_none(cells.get("key_details")),
            "source_url": _empty_to_none(cells.get("source_url")),
        }
        try:
            parsed = CatalogueItemRow.model_validate(payload)
        except ValidationError as exc:
            errors.append(
                ParseRowError(
                    row_number=row_number,
                    message=_first_validation_message(exc),
                )
            )
            continue

        seen_external_ids.add(external_id)
        rows.append(parsed)

    preview = rows[:preview_limit]
    report = ParseReport(
        rows_total=rows_total,
        rows_ok=len(rows),
        rows_skipped=len(errors),
        errors=errors,
        preview=preview,
    )
    return ParseCatalogueResult(rows=rows, report=report)


def _first_validation_message(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "invalid row"
    first = errors[0]
    loc = first.get("loc", ())
    label = ".".join(str(part) for part in loc) if loc else "row"
    return f"{label}: {first.get('msg', 'invalid')}"