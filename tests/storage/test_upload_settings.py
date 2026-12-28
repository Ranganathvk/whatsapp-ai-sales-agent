"""Upload settings from environment."""

from __future__ import annotations

from pathlib import Path

import pytest

from pkg.config import UploadSettings
from pkg.config.settings import _DEFAULT_UPLOAD_MAX_BYTES


def test_upload_settings_default_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UPLOAD_ROOT", raising=False)
    monkeypatch.delenv("UPLOAD_MAX_BYTES", raising=False)
    settings = UploadSettings(_env_file=None)
    assert settings.upload_root == Path("uploads")
    assert settings.upload_max_bytes == _DEFAULT_UPLOAD_MAX_BYTES


def test_upload_settings_reads_upload_root_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UPLOAD_MAX_BYTES", raising=False)
    monkeypatch.setenv("UPLOAD_ROOT", "C:/data/uploads")
    settings = UploadSettings(_env_file=None)
    assert settings.upload_root == Path("C:/data/uploads")


def test_upload_settings_reads_upload_max_bytes_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UPLOAD_ROOT", raising=False)
    monkeypatch.setenv("UPLOAD_MAX_BYTES", "1048576")
    settings = UploadSettings(_env_file=None)
    assert settings.upload_max_bytes == 1_048_576