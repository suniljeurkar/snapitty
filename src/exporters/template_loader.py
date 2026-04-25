"""
Loads custom DOCX templates from the templates/ folder.
Falls back to a blank document if the template is missing.
"""
import logging
from pathlib import Path

from docx import Document

log = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).parent.parent.parent / "templates"


def load_template(name: str = "default_report.docx") -> Document:
    path = _TEMPLATE_DIR / name
    if path.exists():
        try:
            return Document(str(path))
        except Exception as exc:
            log.warning("Template load failed (%s): %s — using blank document", name, exc)
    else:
        log.info("Template not found: %s — using blank document", path)
    return Document()


def list_templates() -> list[str]:
    if not _TEMPLATE_DIR.exists():
        return []
    return [f.name for f in _TEMPLATE_DIR.iterdir() if f.suffix == ".docx"]
