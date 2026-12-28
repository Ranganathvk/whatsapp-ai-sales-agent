"""Catalogue CSV ingest job (parse + chunk text). Deploy as cron or on-demand."""

from services.ingest.chunk_text import build_chunk_texts
from services.ingest.csv import parse_catalogue_csv

__all__ = ["build_chunk_texts", "parse_catalogue_csv"]