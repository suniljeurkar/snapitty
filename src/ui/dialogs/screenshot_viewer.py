"""
Screenshot viewer and editor for a single evidence step.

Adaptation from the original spec:
- A step uses one EvidenceItem with multiple attachments, not multiple EvidenceItems
  with the same step number. The viewer navigates those attachments as shots.
- Image edits are staged in temp working copies and committed on Save so
  "Close (no save)" can safely discard them.
"""
from __future__ import annotations

import copy
import math
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt, QSize, Signal, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QShortcut,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtSvg import QSvgRenderer

from ...models import EvidenceAttachment, EvidenceItem
from ...services.capture_service import capture_timestamp, crop_image, generate_thumbnail, recapture_image
from ...storage import repositories as repo
from ..icons import get_asset_icon
from .crop_selector_dialog import CropSelectorDialog

TOOL_SELECT = "select"
TOOL_HIGHLIGHT = "highlight"
TOOL_HIGHLIGHT_BLOCK = "highlight_block"
TOOL_RECT = "rect"
TOOL_ELLIPSE = "ellipse"
TOOL_ARROW = "arrow"
TOOL_TEXT = "text"
TOOL_CROP = "crop"

_TOOL_ORDER = [
    (TOOL_SELECT, "Select"),
    (TOOL_TEXT, "Text"),
    (TOOL_HIGHLIGHT, "Pen Highlight"),
    (TOOL_HIGHLIGHT_BLOCK, "Block Highlight"),
    (TOOL_RECT, "Rectangle"),
    (TOOL_ELLIPSE, "Ellipse"),
    (TOOL_ARROW, "Arrow"),
    (TOOL_CROP, "Crop"),
]

_TOOL_SVG_FILES = {
    TOOL_SELECT: "select.svg",
    TOOL_TEXT: "text.svg",
    TOOL_HIGHLIGHT: "highlight-pen.svg",
    TOOL_HIGHLIGHT_BLOCK: "highlight-block.svg",
    TOOL_RECT: "rectangle.svg",
    TOOL_ELLIPSE: "ellipse.svg",
    TOOL_ARROW: "arrow.svg",
    TOOL_CROP: "crop.svg",
}

_COLORS = [
    "#F2B23C",
    "#F2556A",
    "#3DD17F",
    "#4C8DFF",
    "#FFFFFF",
]

_STROKES = [2, 4, 7, 12]

_DEFAULT_TEXT_SIZE = 24
_ASSET_DIR = Path(__file__).resolve().parents[1] / "assets"
_SVG_TEMPLATE_CACHE: dict[str, str | None] = {}


def _tool_svg_template(tool: str) -> str | None:
    if tool in _SVG_TEMPLATE_CACHE:
        return _SVG_TEMPLATE_CACHE[tool]
    filename = _TOOL_SVG_FILES.get(tool)
    if not filename:
        _SVG_TEMPLATE_CACHE[tool] = None
        return None
    path = _ASSET_DIR / filename
    try:
        template = path.read_text(encoding="utf-8")
    except OSError:
        template = None
    _SVG_TEMPLATE_CACHE[tool] = template
    return template


@dataclass
class Annotation:
    kind: str
    x1: float
    y1: float
    x2: float
    y2: float
    color: str
    stroke: int
    text: str = ""
    text_size: int = _DEFAULT_TEXT_SIZE
    points: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class ShotSnapshot:
    annotations: list[Annotation]
    image_bytes: bytes | None
    captured_at: str
    screen_width: int
    screen_height: int
    image_dirty: bool


@dataclass
class ShotState:
    attachment: EvidenceAttachment
    actual_image_path: Path
    actual_thumbnail_path: Path
    working_image_path: Path
    working_thumbnail_path: Path
    backup_image_path: Path
    annotations: list[Annotation] = field(default_factory=list)
    undo_stack: list[ShotSnapshot] = field(default_factory=list)
    redo_stack: list[ShotSnapshot] = field(default_factory=list)
    image_dirty: bool = False
    captured_at: str = ""
    screen_width: int = 0
    screen_height: int = 0
    original_captured_at: str = ""
    original_screen_width: int = 0
    original_screen_height: int = 0
    last_saved_size: tuple[int, int] = (0, 0)


class ToolIconButton(QPushButton):
    def __init__(self, tool: str, tooltip: str, parent=None):
        super().__init__(parent)
        self._tool = tool
        self._svg_template = _tool_svg_template(tool)
        self.setCheckable(True)
        self.setToolTip(tooltip)
        self.setProperty("tool_name", tool)
        self.setFixedSize(44, 44)
        self.setStyleSheet(
            """
            QPushButton {
                background: #172235;
                border: 1px solid #2C3A55;
                border-radius: 7px;
            }
            QPushButton:hover {
                background: #22304A;
                border-color: #4C8DFF;
            }
            QPushButton:checked {
                background: #3B82F6;
                border-color: #BBD7FF;
            }
            QPushButton:pressed {
                background: #2563D9;
                padding-top: 2px;
            }
            """
        )

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor("#F8FBFF" if self.isChecked() else "#9FB1CC")
        pen = QPen(color, 2)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        icon_size = min(self.width(), self.height()) - 16
        rect = QRectF(
            (self.width() - icon_size) / 2,
            (self.height() - icon_size) / 2,
            icon_size,
            icon_size,
        )
        center = rect.center()

        if self._svg_template:
            svg = self._svg_template.replace("currentColor", color.name())
            renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
            if renderer.isValid():
                renderer.render(painter, QRectF(rect))
                return

        if self._tool == TOOL_SELECT:
            path = QPainterPath()
            path.moveTo(rect.left() + 2, rect.top() + 2)
            path.lineTo(rect.left() + 2, rect.bottom() - 3)
            path.lineTo(rect.left() + 8, rect.bottom() - 8)
            path.lineTo(rect.left() + 12, rect.bottom() - 1)
            path.lineTo(rect.left() + 16, rect.bottom() - 3)
            path.lineTo(rect.left() + 12, rect.bottom() - 10)
            path.lineTo(rect.right() - 2, rect.bottom() - 10)
            path.closeSubpath()
            painter.setBrush(color)
            painter.drawPath(path)
        elif self._tool == TOOL_TEXT:
            font = QFont("Arial", 17)
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(self.rect(), Qt.AlignCenter, "T")
        elif self._tool == TOOL_HIGHLIGHT:
            marker = QRectF(rect.left() + 2, center.y() - 4, rect.width() - 4, 8)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(242, 178, 60, 120))
            painter.drawRoundedRect(marker, 1, 1)
            painter.setPen(QPen(color, 2))
            painter.drawLine(marker.topLeft(), marker.topRight())
        elif self._tool == TOOL_HIGHLIGHT_BLOCK:
            marker = QRectF(rect.left() + 2, center.y() - 4, rect.width() - 4, 8)
            fill = QColor(color)
            fill.setAlpha(70)
            painter.setPen(QPen(color, 2))
            painter.setBrush(fill)
            painter.drawRoundedRect(marker, 2, 2)
        elif self._tool == TOOL_RECT:
            painter.drawRect(rect.adjusted(2, 3, -2, -3))
        elif self._tool == TOOL_ELLIPSE:
            painter.drawEllipse(rect.adjusted(2, 2, -2, -2))
        elif self._tool == TOOL_ARROW:
            start = QPointF(rect.left() + 3, rect.bottom() - 3)
            end = QPointF(rect.right() - 3, rect.top() + 3)
            painter.drawLine(start, end)
            painter.drawLine(end, QPointF(end.x() - 9, end.y() + 1))
            painter.drawLine(end, QPointF(end.x() - 1, end.y() + 9))
        elif self._tool == TOOL_CROP:
            painter.drawLine(rect.left() + 3, rect.top() + 7, rect.right() - 3, rect.top() + 7)
            painter.drawLine(rect.left() + 7, rect.top() + 3, rect.left() + 7, rect.bottom() - 3)
            painter.drawLine(rect.right() - 7, rect.top() + 7, rect.right() - 7, rect.bottom() - 3)
            painter.drawLine(rect.left() + 7, rect.bottom() - 7, rect.right() - 3, rect.bottom() - 7)


class StrokeButton(QPushButton):
    def __init__(self, width: int, parent=None):
        super().__init__(parent)
        self._width = width
        self.setCheckable(True)
        self.setToolTip(f"{width}px stroke")
        self.setFixedSize(50, 34)
        self.setStyleSheet(
            """
            QPushButton {
                background: #172235;
                border: 1px solid #2C3A55;
                border-radius: 7px;
            }
            QPushButton:hover {
                background: #22304A;
                border-color: #4C8DFF;
            }
            QPushButton:checked {
                background: #E6F0FF;
                border-color: #4C8DFF;
            }
            """
        )

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor("#111827" if self.isChecked() else "#9FB1CC")
        pen = QPen(color, self._width)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        y = self.rect().center().y()
        painter.drawLine(9, y, self.width() - 9, y)


class TextSizeButton(QPushButton):
    def __init__(self, label: str, tooltip: str, parent=None):
        super().__init__(label, parent)
        self.setToolTip(tooltip)
        self.setFixedSize(44, 34)
        self.setStyleSheet(
            """
            QPushButton {
                background: #172235;
                color: #D9E7FF;
                border: 1px solid #2C3A55;
                border-radius: 7px;
                font-size: 13px;
                font-weight: 700;
                padding: 0;
            }
            QPushButton:hover {
                background: #22304A;
                border-color: #4C8DFF;
                color: #FFFFFF;
            }
            QPushButton:pressed {
                background: #1A2435;
                padding-top: 2px;
            }
            QPushButton:disabled {
                color: #6E7B93;
                background: #131B2A;
                border-color: #1F2A40;
            }
            """
        )


class ScreenshotCanvas(QWidget):
    crop_requested = Signal(object)
    zoom_requested = Signal(float)
    dirty_changed = Signal()
    selection_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state: ShotState | None = None
        self._pixmap = QPixmap()
        self._zoom = 1.0
        self._tool = TOOL_SELECT
        self._color = _COLORS[0]
        self._stroke = 4
        self._text_size = _DEFAULT_TEXT_SIZE
        self._current: Annotation | None = None
        self._selected_index: int | None = None
        self._move_anchor: tuple[float, float] | None = None
        self._move_original: Annotation | None = None
        self._move_pushed = False
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self._apply_cursor()

    def set_state(self, state: ShotState) -> None:
        self._state = state
        self._selected_index = None
        self._current = None
        self._move_anchor = None
        self._move_original = None
        self._move_pushed = False
        self.reload_image()
        self.selection_changed.emit()

    def reload_image(self) -> None:
        if self._state:
            self._pixmap = QPixmap(str(self._state.working_image_path))
        else:
            self._pixmap = QPixmap()
        self._update_size()
        self.update()

    def set_tool(self, tool: str) -> None:
        previous_selection = self._selected_index
        self._tool = tool
        self._selected_index = None if tool != TOOL_SELECT else self._selected_index
        self._apply_cursor()
        self.update()
        if previous_selection != self._selected_index or tool == TOOL_TEXT:
            self.selection_changed.emit()

    def set_color(self, color: str) -> None:
        self._color = color
        self._update_selected_style(color=color)

    def set_stroke(self, stroke: int) -> None:
        self._stroke = stroke
        self._update_selected_style(stroke=stroke)

    def text_size(self) -> int:
        return self._text_size

    def tool(self) -> str:
        return self._tool

    def selected_text_size(self) -> int | None:
        annotation = self._selected_annotation()
        if annotation and annotation.kind == TOOL_TEXT:
            return annotation.text_size
        return None

    def has_text_size_context(self) -> bool:
        return self._tool == TOOL_TEXT or self.selected_text_size() is not None

    def set_text_size(self, size: int) -> None:
        self._text_size = max(10, min(96, size))
        self._update_selected_style(text_size=self._text_size)

    def zoom(self) -> float:
        return self._zoom

    def set_zoom(self, zoom: float) -> None:
        self._zoom = max(0.05, min(4.0, zoom))
        self._update_size()
        self.update()

    def fit_zoom(self, viewport_size: QSize) -> float:
        if self._pixmap.isNull():
            return 1.0
        zoom = min(
            viewport_size.width() / self._pixmap.width(),
            viewport_size.height() / self._pixmap.height(),
        )
        return max(0.05, min(4.0, zoom))

    def push_annotation_snapshot(self) -> None:
        self._push_snapshot(include_image=False)

    def push_image_snapshot(self) -> None:
        self._push_snapshot(include_image=True)

    def undo(self) -> None:
        self._restore_snapshot(from_stack="undo")

    def redo(self) -> None:
        self._restore_snapshot(from_stack="redo")

    def clear_selection(self) -> None:
        self._selected_index = None
        self._current = None
        self.update()
        self.selection_changed.emit()

    def clear_annotations(self) -> None:
        if not self._state:
            return
        self.push_annotation_snapshot()
        self._state.annotations.clear()
        self._selected_index = None
        self.update()
        self.dirty_changed.emit()
        self.selection_changed.emit()

    def _apply_cursor(self) -> None:
        if self._tool == TOOL_SELECT:
            self.setCursor(Qt.ArrowCursor)
        elif self._tool == TOOL_TEXT:
            self.setCursor(Qt.IBeamCursor)
        elif self._tool in (TOOL_HIGHLIGHT, TOOL_HIGHLIGHT_BLOCK):
            self.setCursor(Qt.PointingHandCursor)
        else:
            self.setCursor(Qt.CrossCursor)

    def _update_selected_style(
        self,
        color: str | None = None,
        stroke: int | None = None,
        text_size: int | None = None,
    ) -> None:
        if not self._state or self._selected_index is None:
            return
        annotation = self._state.annotations[self._selected_index]
        self.push_annotation_snapshot()
        if color is not None:
            annotation.color = color
        if stroke is not None:
            annotation.stroke = stroke
        if text_size is not None and annotation.kind == TOOL_TEXT:
            annotation.text_size = text_size
        self.update()
        self.dirty_changed.emit()

    def delete_selected(self) -> None:
        if not self._state or self._selected_index is None:
            return
        self.push_annotation_snapshot()
        del self._state.annotations[self._selected_index]
        self._selected_index = None
        self.update()
        self.dirty_changed.emit()
        self.selection_changed.emit()

    def _selected_annotation(self) -> Annotation | None:
        if (
            not self._state
            or self._selected_index is None
            or self._selected_index < 0
            or self._selected_index >= len(self._state.annotations)
        ):
            return None
        return self._state.annotations[self._selected_index]

    def sizeHint(self) -> QSize:
        if self._pixmap.isNull():
            return QSize(900, 600)
        return QSize(
            max(1, int(self._pixmap.width() * self._zoom)),
            max(1, int(self._pixmap.height() * self._zoom)),
        )

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#111827"))
        if self._pixmap.isNull():
            painter.setPen(QColor("#d1d5db"))
            painter.drawText(self.rect(), Qt.AlignCenter, "Snap not available")
            return

        target = QRectF(0, 0, self.width(), self.height())
        source = QRectF(0, 0, self._pixmap.width(), self._pixmap.height())
        painter.drawPixmap(target, self._pixmap, source)

        painter.save()
        painter.scale(self._zoom, self._zoom)
        annotations = list(self._state.annotations) if self._state else []
        for index, annotation in enumerate(annotations):
            self._paint_annotation(painter, annotation, selected=index == self._selected_index)
        if self._current:
            self._paint_annotation(painter, self._current, selected=False)
        painter.restore()

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y()
        if delta:
            self.zoom_requested.emit(0.1 if delta > 0 else -0.1)
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.delete_selected()
            return
        if event.key() == Qt.Key_Escape:
            self.clear_selection()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton or not self._state or self._pixmap.isNull():
            return
        self.setFocus(Qt.MouseFocusReason)
        point = self._to_image(event.position())

        if self._tool == TOOL_TEXT:
            text, ok = QInputDialog.getText(self, "Add Text", "Enter annotation text:")
            if ok and text.strip():
                self.push_annotation_snapshot()
                self._state.annotations.append(
                    Annotation(
                        kind=TOOL_TEXT,
                        x1=point.x(),
                        y1=point.y(),
                        x2=point.x(),
                        y2=point.y(),
                        color=self._color,
                        stroke=self._stroke,
                        text=text.strip(),
                        text_size=self._text_size,
                    )
                )
                self._selected_index = len(self._state.annotations) - 1
                self.update()
                self.dirty_changed.emit()
                self.selection_changed.emit()
            return

        if self._tool == TOOL_SELECT:
            previous_selection = self._selected_index
            self._selected_index = self._hit_test(point)
            self._move_anchor = (point.x(), point.y()) if self._selected_index is not None else None
            self._move_original = (
                copy.deepcopy(self._state.annotations[self._selected_index])
                if self._selected_index is not None
                else None
            )
            self._move_pushed = False
            self.update()
            if previous_selection != self._selected_index:
                self.selection_changed.emit()
            return

        self._selected_index = None
        self._current = Annotation(
            kind=self._tool,
            x1=point.x(),
            y1=point.y(),
            x2=point.x(),
            y2=point.y(),
            color=self._color,
            stroke=self._stroke,
        )
        if self._tool == TOOL_HIGHLIGHT:
            self._current.points = [(point.x(), point.y())]
        self.update()

    def mouseMoveEvent(self, event) -> None:
        if not self._state:
            return
        point = self._to_image(event.position())

        if self._tool == TOOL_SELECT and self._selected_index is not None and self._move_anchor and self._move_original:
            dx = point.x() - self._move_anchor[0]
            dy = point.y() - self._move_anchor[1]
            if not self._move_pushed and (abs(dx) > 0.5 or abs(dy) > 0.5):
                self.push_annotation_snapshot()
                self._move_pushed = True
            ann = copy.deepcopy(self._move_original)
            ann.x1 += dx
            ann.y1 += dy
            ann.x2 += dx
            ann.y2 += dy
            self._state.annotations[self._selected_index] = ann
            self.update()
            if self._move_pushed:
                self.dirty_changed.emit()
            return

        if self._current:
            if self._current.kind == TOOL_HIGHLIGHT:
                self._current.points.append((point.x(), point.y()))
            self._current.x2 = point.x()
            self._current.y2 = point.y()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.LeftButton or not self._state:
            return

        if self._tool == TOOL_SELECT:
            self._move_anchor = None
            self._move_original = None
            self._move_pushed = False
            return

        if not self._current:
            return
        self._current.x2 = self._to_image(event.position()).x()
        self._current.y2 = self._to_image(event.position()).y()

        if self._current.kind == TOOL_CROP:
            crop_rect = _normalized_rect(self._current)
            self._current = None
            self.update()
            if crop_rect.width() > 3 and crop_rect.height() > 3:
                self.crop_requested.emit(
                    (
                        int(crop_rect.left()),
                        int(crop_rect.top()),
                        int(crop_rect.right()),
                        int(crop_rect.bottom()),
                    )
                )
            return

        if self._current.kind == TOOL_HIGHLIGHT:
            if len(self._current.points) < 2:
                self._current = None
                self.update()
                return
        elif self._current.kind == TOOL_HIGHLIGHT_BLOCK:
            highlight_rect = _normalized_rect(self._current)
            if highlight_rect.width() < 3 or highlight_rect.height() < 3:
                self._current = None
                self.update()
                return
        elif abs(self._current.x2 - self._current.x1) < 2 and abs(self._current.y2 - self._current.y1) < 2:
            self._current = None
            self.update()
            return

        self.push_annotation_snapshot()
        self._state.annotations.append(copy.deepcopy(self._current))
        self._selected_index = len(self._state.annotations) - 1
        self._current = None
        self.update()
        self.dirty_changed.emit()
        self.selection_changed.emit()

    def _update_size(self) -> None:
        self.setMinimumSize(self.sizeHint())
        self.resize(self.sizeHint())
        self.updateGeometry()

    def _to_image(self, point: QPointF) -> QPointF:
        if self._zoom <= 0:
            return QPointF(point)
        x = max(0.0, min(point.x() / self._zoom, float(self._pixmap.width())))
        y = max(0.0, min(point.y() / self._zoom, float(self._pixmap.height())))
        return QPointF(x, y)

    def _hit_test(self, point: QPointF) -> int | None:
        if not self._state:
            return None
        tolerance = 8.0
        for index in range(len(self._state.annotations) - 1, -1, -1):
            ann = self._state.annotations[index]
            bounds = _annotation_bounds(ann)
            expanded = bounds.adjusted(-tolerance, -tolerance, tolerance, tolerance)
            if ann.kind == TOOL_ARROW:
                if _distance_to_segment(point, QPointF(ann.x1, ann.y1), QPointF(ann.x2, ann.y2)) <= max(tolerance, ann.stroke * 2):
                    return index
            elif expanded.contains(point):
                return index
        return None

    def _paint_annotation(self, painter: QPainter, ann: Annotation, selected: bool) -> None:
        if ann.kind == TOOL_HIGHLIGHT:
            _paint_highlight(painter, ann)
        elif ann.kind == TOOL_HIGHLIGHT_BLOCK:
            _paint_block_highlight(painter, ann)
        elif ann.kind == TOOL_RECT:
            pen = QPen(QColor(ann.color), ann.stroke)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(_normalized_rect(ann))
        elif ann.kind == TOOL_ELLIPSE:
            pen = QPen(QColor(ann.color), ann.stroke)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(_normalized_rect(ann))
        elif ann.kind == TOOL_ARROW:
            pen = QPen(QColor(ann.color), ann.stroke)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(ann.x1, ann.y1), QPointF(ann.x2, ann.y2))
            _draw_arrowhead(painter, ann)
        elif ann.kind == TOOL_TEXT:
            font = QFont("Arial", ann.text_size)
            painter.setFont(font)
            shadow_pen = QPen(QColor(0, 0, 0, 180))
            painter.setPen(shadow_pen)
            painter.drawText(QPointF(ann.x1 + 2, ann.y1 + 2), ann.text)
            painter.setPen(QPen(QColor(ann.color)))
            painter.drawText(QPointF(ann.x1, ann.y1), ann.text)
        elif ann.kind == TOOL_CROP:
            crop = _normalized_rect(ann)
            fill = QColor("#5BB9FF")
            fill.setAlpha(60)
            painter.fillRect(crop, fill)
            painter.setPen(QPen(QColor("#1D9BFF"), max(2, ann.stroke // 2)))
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(crop)

        if selected:
            _draw_selection_box(painter, ann)

    def _push_snapshot(self, include_image: bool) -> None:
        if not self._state:
            return
        snapshot = ShotSnapshot(
            annotations=copy.deepcopy(self._state.annotations),
            image_bytes=self._state.working_image_path.read_bytes() if include_image else None,
            captured_at=self._state.captured_at,
            screen_width=self._state.screen_width,
            screen_height=self._state.screen_height,
            image_dirty=self._state.image_dirty,
        )
        self._state.undo_stack.append(snapshot)
        if len(self._state.undo_stack) > 50:
            self._state.undo_stack.pop(0)
        self._state.redo_stack.clear()

    def _restore_snapshot(self, from_stack: str) -> None:
        if not self._state:
            return
        stack = self._state.undo_stack if from_stack == "undo" else self._state.redo_stack
        other_stack = self._state.redo_stack if from_stack == "undo" else self._state.undo_stack
        if not stack:
            return
        target = stack.pop()
        current = ShotSnapshot(
            annotations=copy.deepcopy(self._state.annotations),
            image_bytes=self._state.working_image_path.read_bytes() if target.image_bytes is not None else None,
            captured_at=self._state.captured_at,
            screen_width=self._state.screen_width,
            screen_height=self._state.screen_height,
            image_dirty=self._state.image_dirty,
        )
        other_stack.append(current)

        self._state.annotations = copy.deepcopy(target.annotations)
        if target.image_bytes is not None:
            self._state.working_image_path.write_bytes(target.image_bytes)
            self.reload_image()
        self._state.captured_at = target.captured_at
        self._state.screen_width = target.screen_width
        self._state.screen_height = target.screen_height
        self._state.image_dirty = target.image_dirty
        self._selected_index = None
        self._current = None
        self.update()
        self.dirty_changed.emit()
        self.selection_changed.emit()


class ScreenshotViewerDialog(QDialog):
    sig_saved = Signal()

    def __init__(
        self,
        run_root: Path,
        item: EvidenceItem,
        step_index: int,
        step_total: int,
        initial_shot_index: int = 0,
        parent=None,
    ):
        super().__init__(parent)
        self._run_root = Path(run_root)
        self._run_root.mkdir(parents=True, exist_ok=True)
        self._item = item
        self._step_index = step_index
        self._step_total = step_total
        self._attachments = item.attachments or []
        self._temp_root = self._run_root / "_snapitty_editor_tmp" / uuid.uuid4().hex
        self._temp_root.mkdir(parents=True, exist_ok=True)
        self._states: dict[str, ShotState] = {}
        self._current_shot_index = max(0, min(initial_shot_index, len(self._attachments) - 1)) if self._attachments else 0
        self._title_saved = item.title
        self._note_saved = item.note
        self._fit_locked = True

        self.setWindowTitle("Snap Editor")
        self.setMinimumSize(1100, 720)
        self.resize(1280, 820)
        self.setWindowState(self.windowState() | Qt.WindowMaximized)
        self._build_ui()
        self._load_current_shot()
        self._bind_shortcuts()

    def closeEvent(self, event) -> None:
        try:
            shutil.rmtree(self._temp_root, ignore_errors=True)
        finally:
            super().closeEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._fit_locked:
            QTimer.singleShot(0, self._fit_to_window)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._fit_locked:
            QTimer.singleShot(0, self._fit_to_window)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        header = QHBoxLayout()
        self._lbl_step = QLabel(self._step_label())
        self._lbl_step.setStyleSheet("font-size: 14px; font-weight: 700;")
        header.addWidget(self._lbl_step)

        self._title_edit = QLineEdit(self._item.title)
        self._title_edit.setPlaceholderText("Step title")
        header.addWidget(self._title_edit, 1)

        self._btn_save = QPushButton("Save")
        self._btn_save.setObjectName("primary")
        self._btn_save.setIcon(get_asset_icon("save.svg"))
        self._btn_save.clicked.connect(self._save_all)
        header.addWidget(self._btn_save)
        root.addLayout(header)

        self._nav_widget = QWidget()
        nav = QHBoxLayout(self._nav_widget)
        nav.setContentsMargins(0, 0, 0, 0)
        self._btn_prev = QPushButton("Prev Snap")
        self._btn_prev.setIcon(get_asset_icon("previous-shot.svg"))
        self._btn_prev.clicked.connect(lambda: self._change_shot(-1))
        nav.addWidget(self._btn_prev)

        self._lbl_shot = QLabel("")
        self._lbl_shot.setAlignment(Qt.AlignCenter)
        nav.addWidget(self._lbl_shot, 1)

        self._btn_next = QPushButton("Next Snap")
        self._btn_next.setIcon(get_asset_icon("next-shot.svg"))
        self._btn_next.clicked.connect(lambda: self._change_shot(1))
        nav.addWidget(self._btn_next)

        self._btn_recapture = QPushButton("Recapture")
        self._btn_recapture.setIcon(get_asset_icon("retake-screenshot.svg"))
        self._btn_recapture.clicked.connect(self._recapture_current_shot)
        nav.addWidget(self._btn_recapture)
        root.addWidget(self._nav_widget)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self._tool_group = QButtonGroup(self)
        self._btn_text_smaller = None
        self._btn_text_larger = None
        for tool, tooltip in _TOOL_ORDER:
            btn = ToolIconButton(tool, tooltip, self)
            btn.clicked.connect(lambda checked=False, name=tool: self._select_tool(name))
            self._tool_group.addButton(btn)
            toolbar.addWidget(btn)
            if tool == TOOL_SELECT:
                btn.setChecked(True)
            if tool == TOOL_TEXT:
                self._btn_text_smaller = TextSizeButton("A-", "Decrease text size", self)
                self._btn_text_smaller.setIcon(get_asset_icon("text-size-down.svg"))
                self._btn_text_smaller.setText("")
                self._btn_text_smaller.clicked.connect(lambda: self._change_text_size(-2))
                toolbar.addWidget(self._btn_text_smaller)

                self._btn_text_larger = TextSizeButton("A+", "Increase text size", self)
                self._btn_text_larger.setIcon(get_asset_icon("text-size-up.svg"))
                self._btn_text_larger.setText("")
                self._btn_text_larger.clicked.connect(lambda: self._change_text_size(2))
                toolbar.addWidget(self._btn_text_larger)

        toolbar.addSpacing(4)
        toolbar.addWidget(QLabel("Color:"))
        self._color_group = QButtonGroup(self)
        for color in _COLORS:
            btn = QPushButton("")
            btn.setFixedSize(30, 30)
            btn.setCheckable(True)
            btn.setStyleSheet(
                f"""
                QPushButton {{
                    background: {color};
                    border: 2px solid #263652;
                    border-radius: 9px;
                }}
                QPushButton:hover {{
                    border-color: #BBD7FF;
                }}
                QPushButton:checked {{
                    border: 3px solid #FFFFFF;
                }}
                QPushButton:pressed {{
                    padding-top: 2px;
                }}
                """
            )
            btn.clicked.connect(lambda checked=False, value=color: self._canvas.set_color(value))
            self._color_group.addButton(btn)
            toolbar.addWidget(btn)
            if color == _COLORS[0]:
                btn.setChecked(True)

        toolbar.addSpacing(4)
        self._stroke_group = QButtonGroup(self)
        for value in _STROKES:
            btn = StrokeButton(value, self)
            btn.clicked.connect(lambda checked=False, width=value: self._canvas.set_stroke(width))
            self._stroke_group.addButton(btn)
            toolbar.addWidget(btn)
            if value == 4:
                btn.setChecked(True)

        self._btn_reset = QPushButton("Reset")
        self._btn_reset.setIcon(get_asset_icon("retake-menu-item.svg"))
        self._btn_reset.clicked.connect(self._reset_current_shot)
        toolbar.addWidget(self._btn_reset)

        toolbar.addStretch()
        self._btn_zoom_out = QPushButton("-")
        self._btn_zoom_out.setFixedSize(44, 34)
        self._btn_zoom_out.setIcon(get_asset_icon("zoom-out.svg"))
        self._btn_zoom_out.setText("")
        self._btn_zoom_out.clicked.connect(lambda: self._on_zoom_requested(-0.1))
        toolbar.addWidget(self._btn_zoom_out)

        self._btn_fit = QPushButton("Fit")
        self._btn_fit.setFixedSize(56, 34)
        self._btn_fit.setIcon(get_asset_icon("fit.svg"))
        self._btn_fit.setText("")
        self._btn_fit.clicked.connect(self._fit_to_window)
        toolbar.addWidget(self._btn_fit)

        self._lbl_zoom = QLabel("100%")
        self._lbl_zoom.setMinimumWidth(46)
        self._lbl_zoom.setAlignment(Qt.AlignCenter)
        toolbar.addWidget(self._lbl_zoom)

        self._btn_zoom_in = QPushButton("+")
        self._btn_zoom_in.setFixedSize(44, 34)
        self._btn_zoom_in.setIcon(get_asset_icon("zoom-in.svg"))
        self._btn_zoom_in.setText("")
        self._btn_zoom_in.clicked.connect(lambda: self._on_zoom_requested(0.1))
        toolbar.addWidget(self._btn_zoom_in)

        self._btn_fullscreen = QPushButton("Full")
        self._btn_fullscreen.setIcon(get_asset_icon("fit.svg"))
        self._btn_fullscreen.clicked.connect(self._toggle_fullscreen)
        toolbar.addWidget(self._btn_fullscreen)
        root.addLayout(toolbar)

        self._canvas = ScreenshotCanvas(self)
        self._canvas.crop_requested.connect(self._apply_crop_to_current_shot)
        self._canvas.zoom_requested.connect(self._on_zoom_requested)
        self._canvas.dirty_changed.connect(self._update_buttons)
        self._canvas.selection_changed.connect(self._update_text_size_controls)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(False)
        self._scroll.setAlignment(Qt.AlignCenter)
        self._scroll.setBackgroundRole(self.backgroundRole())
        self._scroll.setWidget(self._canvas)
        root.addWidget(self._scroll, 1)

        footer = QHBoxLayout()
        footer.addWidget(QLabel("Note:"))
        self._note_edit = QTextEdit(self._item.note)
        self._note_edit.setFixedHeight(72)
        footer.addWidget(self._note_edit, 1)
        root.addLayout(footer)

        bottom = QHBoxLayout()
        self._lbl_status = QLabel("")
        self._lbl_status.setStyleSheet("color: #6b7280;")
        bottom.addWidget(self._lbl_status)
        bottom.addStretch()

        btn_close = QPushButton("Close (no save)")
        btn_close.setIcon(get_asset_icon("close.svg"))
        btn_close.clicked.connect(self.reject)
        bottom.addWidget(btn_close)
        root.addLayout(bottom)
        self._update_text_size_controls()

    def _bind_shortcuts(self) -> None:
        QShortcut(QKeySequence.Save, self, activated=self._save_all)
        QShortcut(QKeySequence.Undo, self, activated=self._undo)
        QShortcut(QKeySequence.Redo, self, activated=self._redo)
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, activated=self._redo)
        QShortcut(QKeySequence(Qt.Key_Left), self, activated=lambda: self._change_shot(-1))
        QShortcut(QKeySequence(Qt.Key_Right), self, activated=lambda: self._change_shot(1))
        QShortcut(QKeySequence("H"), self, activated=lambda: self._select_tool(TOOL_HIGHLIGHT))
        QShortcut(QKeySequence("R"), self, activated=lambda: self._select_tool(TOOL_RECT))
        QShortcut(QKeySequence("E"), self, activated=lambda: self._select_tool(TOOL_ELLIPSE))
        QShortcut(QKeySequence("A"), self, activated=lambda: self._select_tool(TOOL_ARROW))
        QShortcut(QKeySequence("T"), self, activated=lambda: self._select_tool(TOOL_TEXT))
        QShortcut(QKeySequence("B"), self, activated=lambda: self._select_tool(TOOL_HIGHLIGHT_BLOCK))
        QShortcut(QKeySequence("C"), self, activated=lambda: self._select_tool(TOOL_CROP))
        QShortcut(QKeySequence("S"), self, activated=lambda: self._select_tool(TOOL_SELECT))
        QShortcut(QKeySequence("F11"), self, activated=self._toggle_fullscreen)
        QShortcut(QKeySequence.ZoomIn, self, activated=lambda: self._on_zoom_requested(0.1))
        QShortcut(QKeySequence.ZoomOut, self, activated=lambda: self._on_zoom_requested(-0.1))
        QShortcut(QKeySequence(Qt.Key_Delete), self, activated=self._canvas.delete_selected)
        QShortcut(QKeySequence(Qt.Key_Backspace), self, activated=self._canvas.delete_selected)
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self._canvas.clear_selection)

    def _step_label(self) -> str:
        return f"Step {self._item.step_number:03d} of {self._step_total}"

    def _change_shot(self, delta: int) -> None:
        if not self._attachments:
            return
        new_index = self._current_shot_index + delta
        if 0 <= new_index < len(self._attachments):
            self._current_shot_index = new_index
            self._load_current_shot()

    def _load_current_shot(self) -> None:
        if not self._attachments:
            self._lbl_status.setText("No snaps attached to this step.")
            return
        state = self._current_state()
        self._canvas.set_state(state)
        self._fit_locked = True
        QTimer.singleShot(0, self._fit_to_window)
        self._lbl_shot.setText(f"Snap {self._current_shot_index + 1} of {len(self._attachments)}")
        multi_shot = len(self._attachments) > 1
        self._btn_prev.setVisible(multi_shot)
        self._btn_next.setVisible(multi_shot)
        self._lbl_shot.setVisible(multi_shot)
        self._btn_prev.setEnabled(multi_shot and self._current_shot_index > 0)
        self._btn_next.setEnabled(multi_shot and self._current_shot_index < len(self._attachments) - 1)
        self._update_buttons()

    def _current_attachment(self) -> EvidenceAttachment | None:
        if not self._attachments:
            return None
        return self._attachments[self._current_shot_index]

    def _current_state(self) -> ShotState:
        attachment = self._current_attachment()
        assert attachment is not None
        state = self._states.get(attachment.id)
        if state:
            return state

        temp_root = self._temp_root
        actual_image_path = self._run_root / attachment.image_path
        actual_thumb_path = self._run_root / attachment.thumbnail_path
        suffix = actual_image_path.suffix or ".png"
        safe_id = attachment.id.replace("/", "_")
        working_image_path = temp_root / f"{safe_id}_working{suffix}"
        backup_image_path = temp_root / f"{safe_id}_original{suffix}"
        working_thumb_path = temp_root / f"{safe_id}_thumb.jpg"

        if actual_image_path.exists():
            shutil.copy2(actual_image_path, working_image_path)
            shutil.copy2(actual_image_path, backup_image_path)
        else:
            working_image_path.parent.mkdir(parents=True, exist_ok=True)
            backup_image_path.parent.mkdir(parents=True, exist_ok=True)

        if actual_thumb_path.exists():
            shutil.copy2(actual_thumb_path, working_thumb_path)

        state = ShotState(
            attachment=attachment,
            actual_image_path=actual_image_path,
            actual_thumbnail_path=actual_thumb_path,
            working_image_path=working_image_path,
            working_thumbnail_path=working_thumb_path,
            backup_image_path=backup_image_path,
            captured_at=attachment.captured_at,
            screen_width=attachment.screen_width,
            screen_height=attachment.screen_height,
            original_captured_at=attachment.captured_at,
            original_screen_width=attachment.screen_width,
            original_screen_height=attachment.screen_height,
        )
        if actual_image_path.exists():
            pixmap = QPixmap(str(actual_image_path))
            if not pixmap.isNull():
                state.last_saved_size = (pixmap.width(), pixmap.height())
                if not state.screen_width or not state.screen_height:
                    state.screen_width = pixmap.width()
                    state.screen_height = pixmap.height()
                    state.original_screen_width = pixmap.width()
                    state.original_screen_height = pixmap.height()

        self._states[attachment.id] = state
        return state

    def _select_tool(self, tool: str) -> None:
        for button in self._tool_group.buttons():
            if button.property("tool_name") == tool:
                button.setChecked(True)
                break
        self._canvas.set_tool(tool)
        self._update_text_size_controls()

    def _set_zoom(self, zoom: float, keep_fit: bool = False) -> None:
        if not keep_fit:
            self._fit_locked = False
        self._canvas.set_zoom(zoom)
        self._lbl_zoom.setText(f"{int(round(self._canvas.zoom() * 100))}%")

    def _change_text_size(self, delta: int) -> None:
        if not self._canvas.has_text_size_context():
            return
        base_size = self._canvas.selected_text_size() or self._canvas.text_size()
        new_size = base_size + delta
        self._canvas.set_text_size(new_size)
        self._update_text_size_controls()

    def _update_text_size_controls(self) -> None:
        if self._btn_text_smaller is None or self._btn_text_larger is None:
            return
        visible = self._canvas.has_text_size_context() if hasattr(self, "_canvas") else False
        selected_size = self._canvas.selected_text_size() if visible else None
        size = selected_size or self._canvas.text_size()
        self._btn_text_smaller.setVisible(visible)
        self._btn_text_larger.setVisible(visible)
        self._btn_text_smaller.setToolTip(f"Decrease text size ({size}px)")
        self._btn_text_larger.setToolTip(f"Increase text size ({size}px)")

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showMaximized()
            self._btn_fullscreen.setText("Full")
        else:
            self.showFullScreen()
            self._btn_fullscreen.setText("Exit")

    def _fit_to_window(self) -> None:
        self._fit_locked = True
        viewport = self._scroll.viewport().size()
        self._set_zoom(self._canvas.fit_zoom(viewport), keep_fit=True)

    def _on_zoom_requested(self, delta: float) -> None:
        self._set_zoom(self._canvas.zoom() + delta)

    def _undo(self) -> None:
        self._canvas.undo()
        self._update_buttons()

    def _redo(self) -> None:
        self._canvas.redo()
        self._update_buttons()

    def _apply_crop_to_current_shot(self, crop_rect: tuple[int, int, int, int]) -> None:
        state = self._current_state()
        if QMessageBox.question(
            self,
            "Crop Snap",
            "Crop the current snap to this selection?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        ) != QMessageBox.Yes:
            return
        self._canvas.push_image_snapshot()
        width, height = crop_image(state.working_image_path, state.working_thumbnail_path, crop_rect)
        state.annotations.clear()
        state.screen_width = width
        state.screen_height = height
        state.image_dirty = True
        self._canvas.reload_image()
        self._update_buttons("Crop applied")

    def _reset_current_shot(self) -> None:
        state = self._current_state()
        if not state.image_dirty and not state.annotations:
            return
        if QMessageBox.question(
            self,
            "Reset Snap",
            "Reset this snap to the original captured file and clear unsaved annotations?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        if state.image_dirty:
            self._canvas.push_image_snapshot()
        elif state.annotations:
            self._canvas.push_annotation_snapshot()
        if state.backup_image_path.exists():
            shutil.copy2(state.backup_image_path, state.working_image_path)
        state.annotations.clear()
        state.screen_width = state.original_screen_width
        state.screen_height = state.original_screen_height
        state.captured_at = state.original_captured_at
        state.image_dirty = False
        self._canvas.clear_selection()
        self._canvas.reload_image()
        self._update_buttons("Reset to original")

    def _recapture_current_shot(self) -> None:
        state = self._current_state()
        crop = self._choose_recapture_crop()
        if crop is None:
            return
        previous_bytes = state.working_image_path.read_bytes() if state.working_image_path.exists() else None
        self._canvas.push_image_snapshot()
        delay_ms = _safe_int(repo.get_setting("hide_delay_ms", "300"), 300)
        hide_workspace = repo.get_setting("hide_on_capture", "true") == "true"
        parent_window = self.parentWidget()
        parent_visible = bool(parent_window and parent_window.isVisible())
        parent_minimized = bool(parent_window and parent_window.isMinimized())

        self.hide()
        if hide_workspace and parent_visible and parent_window is not None:
            parent_window.hide()
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)

        try:
            width, height = recapture_image(
                state.working_image_path,
                capture_mode=repo.get_setting("capture_mode", "full_screen"),
                monitor_index=max(1, _safe_int(repo.get_setting("monitor_index", "1"), 1)),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Recapture Failed", f"Could not recapture this snap.\n\n{exc}")
            return
        finally:
            if hide_workspace and parent_visible and parent_window is not None:
                if parent_minimized:
                    parent_window.showMinimized()
                else:
                    parent_window.showNormal()
            self.show()
            self.raise_()
            self.activateWindow()

        if crop:
            dlg = CropSelectorDialog(str(state.working_image_path), self)
            crop_rect = dlg.get_crop_rect()
            if not crop_rect:
                if previous_bytes is not None:
                    state.working_image_path.write_bytes(previous_bytes)
                self._canvas.reload_image()
                self._update_buttons("Recapture cancelled")
                return
            width, height = crop_image(
                state.working_image_path,
                state.working_thumbnail_path,
                crop_rect,
            )

        state.annotations.clear()
        state.screen_width = width
        state.screen_height = height
        state.captured_at = capture_timestamp()
        state.image_dirty = True
        self._canvas.reload_image()
        self._update_buttons("Recaptured current snap")

    def _choose_recapture_crop(self) -> bool | None:
        box = QMessageBox(self)
        box.setWindowTitle("Recapture Snap")
        box.setText("Recapture this snap as a full snap or a cropped snap?")
        full_btn = box.addButton("Full Snap", QMessageBox.AcceptRole)
        crop_btn = box.addButton("Cropped Snap", QMessageBox.AcceptRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(full_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked == full_btn:
            return False
        if clicked == crop_btn:
            return True
        return None

    def _save_all(self) -> None:
        title = self._title_edit.text().strip()
        note = self._note_edit.toPlainText().strip()
        title_changed = title != self._title_saved or note != self._note_saved
        changed_states = [state for state in self._states.values() if state.image_dirty or state.annotations]
        image_changed = bool(changed_states)

        if image_changed:
            choice = QMessageBox.warning(
                self,
                "Overwrite Snap",
                "This will permanently overwrite the captured snap with your edits. The original cannot be recovered. Continue?",
                QMessageBox.Yes | QMessageBox.Cancel,
                QMessageBox.Yes,
            )
            if choice != QMessageBox.Yes:
                return

        if title_changed:
            repo.update_evidence_title(self._item.id, title, note)
            self._item.title = title
            self._item.note = note
            self._title_saved = title
            self._note_saved = note

        try:
            for state in changed_states:
                self._save_state(state)
        except Exception as exc:
            QMessageBox.warning(self, "Save Failed", f"Could not save snap edits.\n\n{exc}")
            return

        if title_changed or image_changed:
            self.sig_saved.emit()
            self._lbl_status.setText("Saved")
        else:
            self._lbl_status.setText("No changes to save")
        self._update_buttons()
        self.accept()

    def _save_state(self, state: ShotState) -> None:
        image = QImage(str(state.working_image_path))
        if image.isNull():
            raise ValueError(f"Image file is not readable: {state.working_image_path}")
        if state.annotations:
            painter = QPainter(image)
            painter.setRenderHint(QPainter.Antialiasing)
            for ann in state.annotations:
                _paint_annotation_to_image(painter, ann)
            painter.end()
            _save_qimage_to_path(image, state.actual_image_path)
        elif state.image_dirty:
            state.actual_image_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(state.working_image_path, state.actual_image_path)
        else:
            return

        generate_thumbnail(state.actual_image_path, state.actual_thumbnail_path)
        width, height = image.width(), image.height()
        rel_image = str(state.actual_image_path.relative_to(self._run_root))
        rel_thumb = str(state.actual_thumbnail_path.relative_to(self._run_root))
        captured_at = state.captured_at

        if not state.attachment.id.startswith("legacy-"):
            repo.update_evidence_attachment_fields(
                state.attachment.id,
                rel_image,
                rel_thumb,
                width,
                height,
                captured_at,
            )
            state.attachment.image_path = rel_image
            state.attachment.thumbnail_path = rel_thumb
            state.attachment.screen_width = width
            state.attachment.screen_height = height
            state.attachment.captured_at = captured_at

        if state.attachment.display_order == 1 or self._item.image_path == state.attachment.image_path:
            repo.update_evidence_image_fields(
                self._item.id,
                rel_image,
                rel_thumb,
                width,
                height,
                captured_at,
            )
            self._item.image_path = rel_image
            self._item.thumbnail_path = rel_thumb
            self._item.screen_width = width
            self._item.screen_height = height
            self._item.captured_at = captured_at

        shutil.copy2(state.actual_image_path, state.working_image_path)
        shutil.copy2(state.actual_image_path, state.backup_image_path)
        state.annotations.clear()
        state.undo_stack.clear()
        state.redo_stack.clear()
        state.image_dirty = False
        state.original_captured_at = captured_at
        state.original_screen_width = width
        state.original_screen_height = height
        state.captured_at = captured_at
        state.screen_width = width
        state.screen_height = height
        state.last_saved_size = (width, height)
        if state is self._current_state():
            self._canvas.clear_selection()
            self._canvas.reload_image()

    def _update_buttons(self, status: str = "") -> None:
        if status:
            self._lbl_status.setText(status)
        state = self._current_state() if self._attachments else None
        if state:
            self._btn_reset.setEnabled(state.image_dirty or bool(state.annotations))
        else:
            self._btn_reset.setEnabled(False)


def _safe_int(value: str, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _normalized_rect(annotation: Annotation) -> QRectF:
    left = min(annotation.x1, annotation.x2)
    right = max(annotation.x1, annotation.x2)
    top = min(annotation.y1, annotation.y2)
    bottom = max(annotation.y1, annotation.y2)
    return QRectF(left, top, right - left, bottom - top)


def _annotation_bounds(annotation: Annotation) -> QRectF:
    if annotation.kind == TOOL_HIGHLIGHT and annotation.points:
        xs = [point[0] for point in annotation.points]
        ys = [point[1] for point in annotation.points]
        pad = max(8, annotation.stroke)
        return QRectF(
            min(xs) - pad,
            min(ys) - pad,
            max(xs) - min(xs) + pad * 2,
            max(ys) - min(ys) + pad * 2,
        )
    rect = _normalized_rect(annotation)
    if annotation.kind == TOOL_TEXT:
        width = max(70, len(annotation.text) * max(8, annotation.text_size * 0.62))
        height = max(24, annotation.text_size + 8)
        return QRectF(annotation.x1, annotation.y1 - height, width, height + 6)
    if rect.width() < 1:
        rect.setWidth(1)
    if rect.height() < 1:
        rect.setHeight(1)
    return rect


def _distance_to_segment(point: QPointF, start: QPointF, end: QPointF) -> float:
    vx = end.x() - start.x()
    vy = end.y() - start.y()
    wx = point.x() - start.x()
    wy = point.y() - start.y()
    c1 = vx * wx + vy * wy
    if c1 <= 0:
        return math.hypot(point.x() - start.x(), point.y() - start.y())
    c2 = vx * vx + vy * vy
    if c2 <= c1:
        return math.hypot(point.x() - end.x(), point.y() - end.y())
    b = c1 / c2
    pbx = start.x() + b * vx
    pby = start.y() + b * vy
    return math.hypot(point.x() - pbx, point.y() - pby)


def _draw_arrowhead(painter: QPainter, annotation: Annotation) -> None:
    dx = annotation.x2 - annotation.x1
    dy = annotation.y2 - annotation.y1
    length = math.hypot(dx, dy)
    if length < 1:
        return
    size = max(10, annotation.stroke * 4)
    angle = math.atan2(dy, dx)
    spread = math.pi / 6
    p1 = QPointF(
        annotation.x2 - size * math.cos(angle - spread),
        annotation.y2 - size * math.sin(angle - spread),
    )
    p2 = QPointF(
        annotation.x2 - size * math.cos(angle + spread),
        annotation.y2 - size * math.sin(angle + spread),
    )
    painter.setBrush(QColor(annotation.color))
    painter.drawPolygon(QPolygonF([QPointF(annotation.x2, annotation.y2), p1, p2]))


def _draw_selection_box(painter: QPainter, annotation: Annotation) -> None:
    bounds = _annotation_bounds(annotation).adjusted(-4, -4, 4, 4)
    pen = QPen(QColor("#ffffff"), 1, Qt.DashLine)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)
    painter.drawRect(bounds)
    handle_size = 6
    painter.setBrush(QColor("#ffffff"))
    painter.setPen(Qt.NoPen)
    for point in (
        bounds.topLeft(),
        bounds.topRight(),
        bounds.bottomLeft(),
        bounds.bottomRight(),
    ):
        painter.drawRect(
            QRectF(
                point.x() - handle_size / 2,
                point.y() - handle_size / 2,
                handle_size,
                handle_size,
            )
        )


def _paint_highlight(painter: QPainter, ann: Annotation) -> None:
    color = QColor(ann.color)
    color.setAlpha(95)
    pen = QPen(color, max(8, ann.stroke * 2))
    pen.setCapStyle(Qt.SquareCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    if len(ann.points) > 1:
        path = QPainterPath(QPointF(*ann.points[0]))
        for point in ann.points[1:]:
            path.lineTo(QPointF(*point))
        painter.drawPath(path)
    else:
        painter.drawLine(QPointF(ann.x1, ann.y1), QPointF(ann.x2, ann.y2))


def _paint_block_highlight(painter: QPainter, ann: Annotation) -> None:
    rect = _normalized_rect(ann)
    color = QColor(ann.color)
    color.setAlpha(90)
    painter.setPen(Qt.NoPen)
    painter.setBrush(color)
    painter.drawRect(rect)


def _paint_annotation_to_image(painter: QPainter, ann: Annotation) -> None:
    if ann.kind == TOOL_HIGHLIGHT:
        _paint_highlight(painter, ann)
        return

    if ann.kind == TOOL_HIGHLIGHT_BLOCK:
        _paint_block_highlight(painter, ann)
        return

    if ann.kind == TOOL_RECT:
        painter.setPen(QPen(QColor(ann.color), ann.stroke))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(_normalized_rect(ann))
        return

    if ann.kind == TOOL_ELLIPSE:
        painter.setPen(QPen(QColor(ann.color), ann.stroke))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(_normalized_rect(ann))
        return

    if ann.kind == TOOL_ARROW:
        pen = QPen(QColor(ann.color), ann.stroke)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(ann.x1, ann.y1), QPointF(ann.x2, ann.y2))
        _draw_arrowhead(painter, ann)
        return

    if ann.kind == TOOL_TEXT:
        font = QFont("Arial", ann.text_size)
        painter.setFont(font)
        painter.setPen(QPen(QColor(0, 0, 0, 180)))
        painter.drawText(QPointF(ann.x1 + 2, ann.y1 + 2), ann.text)
        painter.setPen(QPen(QColor(ann.color)))
        painter.drawText(QPointF(ann.x1, ann.y1), ann.text)


def _save_qimage_to_path(image: QImage, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        quality = _safe_int(repo.get_setting("image_quality", "82"), 82)
        ok = image.save(str(path), "JPEG", quality)
    else:
        ok = image.save(str(path), "PNG")
    if not ok:
        raise OSError(f"Could not write image: {path}")
