"""Ingest package: CSV reading, downloading metadata, and pdf downloads."""

from .downloader import ingest_from_csv

__all__ = ["ingest_from_csv"]
