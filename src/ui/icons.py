"""
Shared application icon helpers.
Loads the branded Snapitty icon first, then falls back to a Qt standard icon.
"""
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QStyle

_ASSETS_DIR = Path(__file__).parent / "assets"
_ICON_CANDIDATES = [
    _ASSETS_DIR / "snapitty_icon.png",
    _ASSETS_DIR / "snapitty_icon.svg",
]


def get_app_icon() -> QIcon:
    app = QApplication.instance()
    if app is None:
        return QIcon()
    for icon_path in _ICON_CANDIDATES:
        if icon_path.exists():
            icon = QIcon(str(icon_path))
            if not icon.isNull():
                return icon
    return app.style().standardIcon(QStyle.SP_ComputerIcon)


def get_asset_icon(name: str) -> QIcon:
    path = _ASSETS_DIR / name
    if not path.exists():
        return QIcon()
    if path.suffix.lower() == ".svg":
        try:
            svg = path.read_text(encoding="utf-8").replace("currentColor", _default_icon_color())
            renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
            if renderer.isValid():
                pixmap = QPixmap(20, 20)
                pixmap.fill(QColor(0, 0, 0, 0))
                painter = QPainter(pixmap)
                renderer.render(painter, QRectF(0, 0, 20, 20))
                painter.end()
                return QIcon(pixmap)
        except OSError:
            return QIcon()
    return QIcon(str(path))


def _default_icon_color() -> str:
    try:
        from ..storage import repositories as repo

        if repo.get_setting("theme", "snapitty_dark") == "system":
            return "#111827"
    except Exception:
        pass
    return "#E6ECF5"
