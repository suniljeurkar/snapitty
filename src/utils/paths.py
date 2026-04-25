"""Shared filesystem locations for Snapitty user data."""
from pathlib import Path


def documents_root() -> Path:
    docs = Path.home() / "Documents"
    return docs if docs.exists() else Path.home()


def default_snapitty_root() -> Path:
    return documents_root() / "Snapitty"


def default_captures_root() -> Path:
    return default_snapitty_root() / "Captures"


def default_exports_root() -> Path:
    return default_snapitty_root() / "Exports"
