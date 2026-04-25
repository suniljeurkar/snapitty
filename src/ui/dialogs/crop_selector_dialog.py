"""
Fullscreen crop selector shown over a captured screenshot.
Returns a rectangle in original image coordinates.
"""
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QDialog, QRubberBand


class CropSelectorDialog(QDialog):
    def __init__(self, image_path: str, parent=None):
        super().__init__(parent)
        self._pixmap = QPixmap(image_path)
        self._rubber_band = QRubberBand(QRubberBand.Rectangle, self)
        self._origin = QPoint()
        self._selection = QRect()
        self.setWindowTitle("Select Capture Area")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog | Qt.WindowStaysOnTopHint)
        self.setWindowState(Qt.WindowFullScreen)
        self.setCursor(Qt.CrossCursor)

    def get_crop_rect(self) -> tuple[int, int, int, int] | None:
        if self._pixmap.isNull() or self.exec() != QDialog.Accepted or self._selection.isNull():
            return None
        display_rect = self._display_rect()
        clipped = self._selection.intersected(display_rect)
        if clipped.width() < 4 or clipped.height() < 4:
            return None
        scale_x = self._pixmap.width() / display_rect.width()
        scale_y = self._pixmap.height() / display_rect.height()
        left = int((clipped.left() - display_rect.left()) * scale_x)
        top = int((clipped.top() - display_rect.top()) * scale_y)
        right = int((clipped.right() + 1 - display_rect.left()) * scale_x)
        bottom = int((clipped.bottom() + 1 - display_rect.top()) * scale_y)
        right = min(right, self._pixmap.width())
        bottom = min(bottom, self._pixmap.height())
        return left, top, right, bottom

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 180))
        if self._pixmap.isNull():
            return
        target = self._display_rect()
        painter.drawPixmap(target, self._pixmap)
        painter.setPen(QPen(QColor("#4dc8f0"), 2))
        painter.drawRect(target)

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        self._origin = event.position().toPoint()
        self._rubber_band.setGeometry(QRect(self._origin, self._origin))
        self._rubber_band.show()

    def mouseMoveEvent(self, event) -> None:
        if self._rubber_band.isVisible():
            current = event.position().toPoint()
            self._rubber_band.setGeometry(QRect(self._origin, current).normalized())

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.LeftButton or not self._rubber_band.isVisible():
            return
        self._selection = self._rubber_band.geometry().normalized()
        self._rubber_band.hide()
        self.accept()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def _display_rect(self) -> QRect:
        if self._pixmap.isNull():
            return self.rect()
        scaled = self._pixmap.size().scaled(self.size(), Qt.KeepAspectRatio)
        left = (self.width() - scaled.width()) // 2
        top = (self.height() - scaled.height()) // 2
        return QRect(left, top, scaled.width(), scaled.height())
