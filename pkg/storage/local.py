"""Local disk storage for uploaded catalogue CSV bytes."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class StoredUpload:
    storage_ref: str
    content_hash: str
    original_name: str
    size_bytes: int


def content_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_basename(original_name: str) -> str:
    name = Path(original_name).name.strip()
    if not name or name in {".", ".."}:
        raise ValueError("invalid filename")
    return name


def resolve_under_upload_root(root: Path, *relative_parts: str) -> Path:
    base = root.resolve()
    target = base.joinpath(*relative_parts).resolve()
    if base != target and not target.is_relative_to(base):
        raise ValueError("path escapes upload root")
    return target


def ensure_upload_size(data: bytes, max_bytes: int) -> None:
    if max_bytes < 1:
        raise ValueError("max_bytes must be at least 1")
    if len(data) > max_bytes:
        raise ValueError(f"upload exceeds max size of {max_bytes} bytes")


def store_upload_bytes(
    root: Path,
    *,
    original_name: str,
    data: bytes,
    max_bytes: int,
) -> StoredUpload:
    """Write bytes under ``root/<uuid>/<basename>``; return relative ``storage_ref``."""
    ensure_upload_size(data, max_bytes)
    filename = safe_basename(original_name)
    upload_id = uuid.uuid4().hex
    storage_ref = f"{upload_id}/{filename}"
    destination = resolve_under_upload_root(root, upload_id, filename)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return StoredUpload(
        storage_ref=storage_ref,
        content_hash=content_sha256(data),
        original_name=filename,
        size_bytes=len(data),
    )


def read_upload_bytes(root: Path, storage_ref: str) -> bytes:
    """Load bytes previously written under ``root`` via ``storage_ref``."""
    parts = Path(storage_ref).parts
    if not parts or ".." in parts:
        raise ValueError("invalid storage_ref")
    path = resolve_under_upload_root(root, *parts)
    if not path.is_file():
        raise FileNotFoundError(storage_ref)
    return path.read_bytes()