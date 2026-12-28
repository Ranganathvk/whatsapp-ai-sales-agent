"""Local disk upload storage (Task 5)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from pkg.storage.local import (
    content_sha256,
    ensure_upload_size,
    resolve_under_upload_root,
    safe_basename,
    store_upload_bytes,
)


def test_safe_basename_strips_directory_components() -> None:
    assert safe_basename(r"..\..\etc\passwd") == "passwd"
    assert safe_basename("products.csv") == "products.csv"


def test_safe_basename_rejects_empty_or_dot_names() -> None:
    with pytest.raises(ValueError, match="invalid filename"):
        safe_basename("")
    with pytest.raises(ValueError, match="invalid filename"):
        safe_basename(".")


def test_content_sha256_is_deterministic() -> None:
    data = b"catalogue,row\n"
    assert content_sha256(data) == hashlib.sha256(data).hexdigest()


def test_store_upload_bytes_writes_under_root_with_uuid_dir(tmp_path: Path) -> None:
    data = b"item_id,item_type,name\n"

    stored = store_upload_bytes(
        tmp_path, original_name="catalogue.csv", data=data, max_bytes=1024
    )

    assert stored.content_hash == content_sha256(data)
    assert stored.original_name == "catalogue.csv"
    assert stored.size_bytes == len(data)
    full = tmp_path / stored.storage_ref
    assert full.is_file()
    assert full.read_bytes() == data
    assert "/" in stored.storage_ref
    assert stored.storage_ref.endswith("catalogue.csv")


def test_resolve_under_upload_root_rejects_traversal(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="upload root"):
        resolve_under_upload_root(tmp_path, "..", "outside.csv")


def test_store_upload_uses_distinct_dirs_per_call(tmp_path: Path) -> None:
    a = store_upload_bytes(tmp_path, original_name="a.csv", data=b"1", max_bytes=1024)
    b = store_upload_bytes(tmp_path, original_name="a.csv", data=b"2", max_bytes=1024)
    assert a.storage_ref != b.storage_ref


def test_ensure_upload_size_rejects_payload_over_limit() -> None:
    with pytest.raises(ValueError, match="exceeds max size"):
        ensure_upload_size(b"x" * 11, max_bytes=10)


def test_store_upload_bytes_accepts_payload_at_exact_limit(tmp_path: Path) -> None:
    data = b"x" * 10
    stored = store_upload_bytes(
        tmp_path, original_name="at-limit.csv", data=data, max_bytes=10
    )
    assert stored.size_bytes == 10


def test_store_upload_bytes_rejects_payload_over_limit(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="exceeds max size"):
        store_upload_bytes(
            tmp_path, original_name="big.csv", data=b"x" * 11, max_bytes=10
        )