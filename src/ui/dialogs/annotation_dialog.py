"""
Post-capture annotation editor.

Tools: Arrow, Rectangle, Text, Numbered Callout, Blur/Redact.

Coordinates are stored in original image pixels.
The canvas scales them to screen coords for painting and inverts
on mouse input.  On Apply, all annotations are flattened into the
PNG via Pillow and the file is overwritten in place.
"""
from __future__ import annotations

import math
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QDialog, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QButtonGroup, QLabel, QInputDialog,
    QSizePolicy, QFrame, QSpinBox, QColorDialog,
)
from PySide6.QtCore import Qt, QPoint, QRect, QRectF, QSize
from PySide6.QtGui import (
    QColor, QPainter, QPen, QBrush, QPixmap, QPolygonF,
    QFont, QFontMetrics,
)

from ..icons import get_asset_icon

log = logging.getLogger(__name__)

# ── Annotation data model ──────────────────────────────────────────────────

TOOL_ARROW    = "arrow"
TOOL_RECT     = "rect"
TOOL_TEXT     = "text"
TOOL_CALLOUT  = "callout"
TOOL_BLUR     = "blur"

_DEFAULT_COLOR = "#EF5350"   # red
_CALLOUT_BG    = "#EF5350"
_BLUR_COLOR    = "#222222"


@dataclass
class AnnotationShape:
    tool: str
    x1: int
    y1: int
    x2: int
    y2: int
    color: str = _DEFAULT_COLOR
    text: str = ""
    number: int = 0
    stroke: int = 3


# ── Canvas widget ──────────────────────────────────────────────────────────

class AnnotationCanvas(QWidget):
    def __init__(self, image_path: str, parent=None):
        super().__init__(parent)
        self._image_path = image_path
        self._pixmap = QPixmap(image_path)
        self._shapes: list[AnnotationShape] = []
        self._current: Optional[AnnotationShape] = None
        self._tool = TOOL_ARROW
        self._color = _DEFAULT_COLOR
        self._stroke = 3
        self._callout_counter = 1
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)

    # ------------------------------------------------------------------
    # Public interface (called by AnnotationDialog)
    # ------------------------------------------------------------------

    def set_tool(self, tool: str) -> None:
        self._tool = tool
        self.setCursor(Qt.IBeamCursor if tool == TOOL_TEXT else Qt.CrossCursor)

    def set_color(self, color: str) -> None:
        self._color = color

    def set_stroke(self, stroke: int) -> None:
        self._stroke = stroke

    def undo(self) -> None:
        if self._shapes:
            self._shapes.pop()
            self.update()

    def clear_all(self) -> None:
        self._shapes.clear()
        self._callout_counter = 1
        self.update()

    def has_changes(self) -> bool:
        return bool(self._shapes)

    # ------------------------------------------------------------------
    # Coordinate mapping
    # ------------------------------------------------------------------

    def _scale(self) -> float:
        if self._pixmap.isNull():
            return 1.0
        sw = self.width() / self._pixmap.width()
        sh = self.height() / self._pixmap.height()
        return min(sw, sh)

    def _offset(self) -> tuple[float, float]:
        if self._pixmap.isNull():
            return 0.0, 0.0
        s = self._scale()
        ox = (self.width()  - self._pixmap.width()  * s) / 2
        oy = (self.height() - self._pixmap.height() * s) / 2
        return ox, oy

    def _to_img(self, wx: float, wy: float) -> tuple[int, int]:
        ox, oy = self._offset()
        s = self._scale()
        return int((wx - ox) / s), int((wy - oy) / s)

    def _to_canvas(self, ix: float, iy: float) -> tuple[float, float]:
        ox, oy = self._offset()
        s = self._scale()
        return ix * s + ox, iy * s + oy

    # ------------------------------------------------------------------
    # Paint
    # ------------------------------------------------------------------

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#1a1a1a"))

        if not self._pixmap.isNull():
            s = self._scale()
            ox, oy = self._offset()
            target = QRect(int(ox), int(oy),
                           int(self._pixmap.width() * s),
                           int(self._pixmap.height() * s))
            p.drawPixmap(target, self._pixmap)

        for shape in self._shapes:
            self._paint_shape(p, shape)
        if self._current:
            self._paint_shape(p, self._current)

    def _paint_shape(self, p: QPainter, s: AnnotationShape) -> None:
        color = QColor(s.color)
        x1c, y1c = self._to_canvas(s.x1, s.y1)
        x2c, y2c = self._to_canvas(s.x2, s.y2)

        if s.tool == TOOL_ARROW:
            pen = QPen(color, max(1, s.stroke))
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(int(x1c), int(y1c), int(x2c), int(y2c))
            self._paint_arrowhead(p, x1c, y1c, x2c, y2c, color, s.stroke)

        elif s.tool == TOOL_RECT:
            pen = QPen(color, max(1, s.stroke))
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRect(int(min(x1c, x2c)), int(min(y1c, y2c)),
                             int(abs(x2c - x1c)), int(abs(y2c - y1c))))

        elif s.tool == TOOL_TEXT:
            font = QFont("Arial", max(8, int(14 * self._scale())))
            p.setFont(font)
            p.setPen(QPen(color))
            p.drawText(int(x1c), int(y1c), s.text)

        elif s.tool == TOOL_CALLOUT:
            r = max(10, int(18 * self._scale()))
            p.setBrush(QBrush(color))
            p.setPen(Qt.NoPen)
            p.drawEllipse(int(x2c) - r, int(y2c) - r, r * 2, r * 2)
            p.setPen(QPen(QColor("white"), max(1, s.stroke)))
            font = QFont("Arial", max(7, int(12 * self._scale())), QFont.Bold)
            p.setFont(font)
            p.drawText(
                QRect(int(x2c) - r, int(y2c) - r, r * 2, r * 2),
                Qt.AlignCenter, str(s.number),
            )

        elif s.tool == TOOL_BLUR:
            overlay = QColor(s.color)
            overlay.setAlpha(180)
            p.setBrush(QBrush(overlay))
            p.setPen(Qt.NoPen)
            p.drawRect(QRect(int(min(x1c, x2c)), int(min(y1c, y2c)),
                             int(abs(x2c - x1c)), int(abs(y2c - y1c))))
            p.setPen(QPen(QColor("white")))
            font = QFont("Arial", max(7, int(10 * self._scale())))
            p.setFont(font)
            cx = (min(x1c, x2c) + max(x1c, x2c)) / 2
            cy = (min(y1c, y2c) + max(y1c, y2c)) / 2
            p.drawText(int(cx) - 20, int(cy) + 5, "REDACTED")

    def _paint_arrowhead(self, p: QPainter, x1: float, y1: float,
                         x2: float, y2: float, color: QColor, stroke: int) -> None:
        dx, dy = x2 - x1, y2 - y1
        length = math.sqrt(dx * dx + dy * dy)
        if length < 2:
            return
        size = max(8, stroke * 4)
        angle = math.atan2(dy, dx)
        spread = math.pi / 6
        p1 = QPoint(int(x2 - size * math.cos(angle - spread)),
                    int(y2 - size * math.sin(angle - spread)))
        p2 = QPoint(int(x2 - size * math.cos(angle + spread)),
                    int(y2 - size * math.sin(angle + spread)))
        poly = QPolygonF([
            QPoint(int(x2), int(y2)).toPointF(),
            p1.toPointF(),
            p2.toPointF(),
        ])
        p.setBrush(QBrush(color))
        p.setPen(Qt.NoPen)
        p.drawPolygon(poly)

    # ------------------------------------------------------------------
    # Mouse interaction
    # ------------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        ix, iy = self._to_img(event.position().x(), event.position().y())

        if self._tool == TOOL_TEXT:
            text, ok = QInputDialog.getText(self, "Add Text", "Enter annotation text:")
            if ok and text:
                self._shapes.append(AnnotationShape(
                    tool=TOOL_TEXT, x1=ix, y1=iy, x2=ix, y2=iy,
                    color=self._color, text=text, stroke=self._stroke,
                ))
                self.update()
            return

        if self._tool == TOOL_CALLOUT:
            self._shapes.append(AnnotationShape(
                tool=TOOL_CALLOUT, x1=ix, y1=iy, x2=ix, y2=iy,
                color=self._color, number=self._callout_counter,
                stroke=self._stroke,
            ))
            self._callout_counter += 1
            self.update()
            return

        self._current = AnnotationShape(
            tool=self._tool, x1=ix, y1=iy, x2=ix, y2=iy,
            color=self._color, stroke=self._stroke,
        )

    def mouseMoveEvent(self, event) -> None:
        if self._current and (event.buttons() & Qt.LeftButton):
            ix, iy = self._to_img(event.position().x(), event.position().y())
            self._current.x2 = ix
            self._current.y2 = iy
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._current:
            ix, iy = self._to_img(event.position().x(), event.position().y())
            self._current.x2 = ix
            self._current.y2 = iy
            if abs(self._current.x2 - self._current.x1) > 2 or \
               abs(self._current.y2 - self._current.y1) > 2:
                self._shapes.append(self._current)
            self._current = None
            self.update()


# ── Pillow flattening ──────────────────────────────────────────────────────

def flatten_annotations(image_path: str, shapes: list[AnnotationShape]) -> None:
    """Render all annotation shapes onto the image and overwrite the file."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    from ...services.capture_service import save_processed_image

    with Image.open(image_path) as img:
        img = img.convert("RGB")
        draw = ImageDraw.Draw(img, "RGBA")

        for s in shapes:
            color = _hex_to_rgba(s.color)
            x1, y1, x2, y2 = s.x1, s.y1, s.x2, s.y2

            if s.tool == TOOL_ARROW:
                draw.line([(x1, y1), (x2, y2)], fill=color, width=s.stroke)
                _pillow_arrowhead(draw, x1, y1, x2, y2, color, s.stroke)

            elif s.tool == TOOL_RECT:
                for offset in range(s.stroke):
                    draw.rectangle(
                        [x1 - offset, y1 - offset, x2 + offset, y2 + offset],
                        outline=color,
                    )

            elif s.tool == TOOL_TEXT:
                try:
                    font = ImageFont.truetype("arial.ttf", 24)
                except Exception:
                    font = ImageFont.load_default()
                shadow = (0, 0, 0, 200)
                draw.text((x1 + 2, y1 + 2), s.text, fill=shadow, font=font)
                draw.text((x1, y1), s.text, fill=color, font=font)

            elif s.tool == TOOL_CALLOUT:
                r = 22
                cx, cy = x2, y2
                draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
                try:
                    font = ImageFont.truetype("arial.ttf", 20)
                except Exception:
                    font = ImageFont.load_default()
                label = str(s.number)
                bbox = draw.textbbox((0, 0), label, font=font)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                draw.text((cx - tw // 2, cy - th // 2), label,
                          fill=(255, 255, 255, 255), font=font)

            elif s.tool == TOOL_BLUR:
                left = min(x1, x2)
                top  = min(y1, y2)
                right  = max(x1, x2)
                bottom = max(y1, y2)
                if right > left and bottom > top:
                    region = img.crop((left, top, right, bottom))
                    blurred = region.filter(ImageFilter.GaussianBlur(radius=18))
                    img.paste(blurred, (left, top))
                    # Draw a thin border so it's obvious it's a redaction
                    draw2 = ImageDraw.Draw(img)
                    draw2.rectangle([left, top, right, bottom],
                                    outline=(80, 80, 80, 255), width=2)

        save_processed_image(img, Path(image_path), apply_max_resolution=False)


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple:
    c = QColor(hex_color)
    return (c.red(), c.green(), c.blue(), alpha)


def _pillow_arrowhead(draw, x1: int, y1: int, x2: int, y2: int,
                      color: tuple, stroke: int) -> None:
    dx, dy = x2 - x1, y2 - y1
    length = math.sqrt(dx * dx + dy * dy)
    if length < 2:
        return
    size = max(12, stroke * 5)
    angle = math.atan2(dy, dx)
    spread = math.pi / 6
    p1 = (x2 - size * math.cos(angle - spread),
          y2 - size * math.sin(angle - spread))
    p2 = (x2 - size * math.cos(angle + spread),
          y2 - size * math.sin(angle + spread))
    draw.polygon([(x2, y2), p1, p2], fill=color)


# ── Dialog ─────────────────────────────────────────────────────────────────

_TOOL_DEFS = [
    (TOOL_ARROW,   "Arrow",    "Draw a directional arrow"),
    (TOOL_RECT,    "Rectangle","Highlight an area with a border"),
    (TOOL_TEXT,    "Text",     "Add a text label"),
    (TOOL_CALLOUT, "Callout ①","Place a numbered callout circle"),
    (TOOL_BLUR,    "Redact",   "Blur / redact a sensitive area"),
]

_TOOL_ICONS = {
    TOOL_ARROW: "arrow.svg",
    TOOL_RECT: "rectangle.svg",
    TOOL_TEXT: "text.svg",
    TOOL_CALLOUT: "active-status-dot.svg",
    TOOL_BLUR: "highlight-block.svg",
}

_QUICK_COLORS = [
    ("#EF5350", "Red"),
    ("#FFC107", "Yellow"),
    ("#4CAF50", "Green"),
    ("#2196F3", "Blue"),
    ("#222222", "Black"),
]


class AnnotationDialog(QDialog):
    """
    Show the captured screenshot and let the user annotate it.
    On Accept, shapes are flattened into the image file via Pillow.
    On Reject, the original file is unchanged.
    """

    def __init__(self, image_path: str, parent=None):
        super().__init__(parent)
        self._image_path = image_path
        self.setWindowTitle("Annotate Snap")
        self.setMinimumSize(1000, 680)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_toolbar())

        right = QVBoxLayout()
        right.setContentsMargins(4, 4, 4, 4)
        right.setSpacing(4)

        self._canvas = AnnotationCanvas(self._image_path)
        right.addWidget(self._canvas)
        right.addLayout(self._build_bottom_bar())

        wrapper = QWidget()
        wrapper.setLayout(right)
        root.addWidget(wrapper)

    def _build_toolbar(self) -> QFrame:
        panel = QFrame()
        panel.setFixedWidth(160)
        panel.setFrameShape(QFrame.StyledPanel)
        panel.setStyleSheet("QFrame { background: #1e2a38; }")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 12, 8, 12)
        layout.setSpacing(6)

        layout.addWidget(QLabel("<b style='color:#aaa'>Tool</b>"))
        group = QButtonGroup(self)
        first_btn = None
        for tool, label, tip in _TOOL_DEFS:
            btn = QPushButton(label)
            btn.setIcon(get_asset_icon(_TOOL_ICONS.get(tool, "")))
            btn.setCheckable(True)
            btn.setToolTip(tip)
            btn.setStyleSheet(
                "QPushButton { color: #ddd; background: #2c3a4a; border: 1px solid #3a4a5a; "
                "border-radius: 4px; padding: 6px; text-align: left; }"
                "QPushButton:checked { background: #4CAF50; color: white; border-color: #4CAF50; }"
                "QPushButton:hover { background: #3a4a5a; }"
            )
            btn.clicked.connect(lambda checked, t=tool: self._canvas.set_tool(t))
            group.addButton(btn)
            layout.addWidget(btn)
            if first_btn is None:
                first_btn = btn
        if first_btn:
            first_btn.setChecked(True)

        layout.addSpacing(12)
        layout.addWidget(QLabel("<b style='color:#aaa'>Color</b>"))
        for hex_color, name in _QUICK_COLORS:
            btn = QPushButton(name)
            btn.setToolTip(f"Set annotation color to {name.lower()}  ({hex_color})")
            btn.setStyleSheet(
                f"QPushButton {{ background: {hex_color}; color: white; "
                f"border-radius: 4px; padding: 4px; border: none; }}"
                f"QPushButton:hover {{ opacity: 0.8; }}"
            )
            btn.clicked.connect(lambda checked, c=hex_color: self._canvas.set_color(c))
            layout.addWidget(btn)

        btn_custom = QPushButton("Custom…")
        btn_custom.setToolTip("Open color picker to choose any custom color")
        btn_custom.setStyleSheet(
            "QPushButton { color: #ddd; background: #2c3a4a; border: 1px solid #3a4a5a; "
            "border-radius: 4px; padding: 4px; }"
        )
        btn_custom.clicked.connect(self._pick_custom_color)
        layout.addWidget(btn_custom)

        layout.addSpacing(12)
        layout.addWidget(QLabel("<b style='color:#aaa'>Stroke</b>"))
        self._stroke_spin = QSpinBox()
        self._stroke_spin.setRange(1, 12)
        self._stroke_spin.setValue(3)
        self._stroke_spin.setStyleSheet("color: white; background: #2c3a4a;")
        self._stroke_spin.valueChanged.connect(self._canvas.set_stroke)
        layout.addWidget(self._stroke_spin)

        layout.addSpacing(12)
        btn_undo = QPushButton("Undo")
        btn_undo.setIcon(get_asset_icon("previous-shot.svg"))
        btn_undo.setToolTip("Remove the last annotation shape added")
        btn_undo.clicked.connect(self._canvas.undo)
        btn_undo.setStyleSheet(
            "QPushButton { color: #ddd; background: #2c3a4a; border: 1px solid #3a4a5a; "
            "border-radius: 4px; padding: 6px; }"
        )
        layout.addWidget(btn_undo)

        btn_clear = QPushButton("Clear All")
        btn_clear.setIcon(get_asset_icon("clear-all.svg"))
        btn_clear.setToolTip("Remove all annotations and reset callout numbering")
        btn_clear.clicked.connect(self._canvas.clear_all)
        btn_clear.setStyleSheet(
            "QPushButton { color: #ef9a9a; background: #2c3a4a; border: 1px solid #3a4a5a; "
            "border-radius: 4px; padding: 6px; }"
        )
        layout.addWidget(btn_clear)

        layout.addStretch()
        return panel

    def _build_bottom_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.addStretch()

        btn_apply = QPushButton("Apply & Save")
        btn_apply.setIcon(get_asset_icon("apply-save.svg"))
        btn_apply.setToolTip("Flatten all annotations onto the image and save — this overwrites the PNG permanently")
        btn_apply.setDefault(True)
        btn_apply.setStyleSheet(
            "QPushButton { background: #4CAF50; color: white; border: none; "
            "border-radius: 6px; padding: 8px 24px; font-weight: bold; }"
            "QPushButton:hover { background: #66BB6A; }"
        )
        btn_apply.clicked.connect(self._apply)
        bar.addWidget(btn_apply)

        btn_skip = QPushButton("Skip Annotation")
        btn_skip.setIcon(get_asset_icon("skip.svg"))
        btn_skip.setToolTip("Keep the snap as-is without any annotations")
        btn_skip.setStyleSheet(
            "QPushButton { background: #607D8B; color: white; border: none; "
            "border-radius: 6px; padding: 8px 16px; }"
        )
        btn_skip.clicked.connect(self.reject)
        bar.addWidget(btn_skip)
        return bar

    def _pick_custom_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._canvas._color), self)
        if color.isValid():
            self._canvas.set_color(color.name())

    def _apply(self) -> None:
        if not self._canvas.has_changes():
            self.accept()
            return
        try:
            flatten_annotations(self._image_path, self._canvas._shapes)
            log.info("Annotations saved to %s", self._image_path)
        except Exception as exc:
            log.error("Failed to flatten annotations: %s", exc)
        self.accept()
