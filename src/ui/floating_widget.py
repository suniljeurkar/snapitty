"""
Floating capture button — always-on-top, draggable, frameless.
Variant C "Heads-up display" layout:
  - HUD header: state dot + case ID + step + elapsed timer
  - Action row: giant Capture + Crop
  - Tray: 4 icon-only buttons (pause/stop/finish/more)
On Windows: attempts to exclude itself from screen capture via Win32 API.
"""
import time
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QPushButton, QVBoxLayout, QLabel, QMenu, QHBoxLayout,
    QApplication, QFrame, QGraphicsDropShadowEffect,
)
from PySide6.QtCore import Qt, Signal, QPoint, QSettings, QEvent, QTimer
from PySide6.QtGui import QAction, QColor

from ..utils.platform_compat import set_window_capture_excluded
from .icons import get_app_icon, get_asset_icon

_DOT_COLORS = {
    "idle":   "#6E7B93",
    "active": "#4C8DFF",
    "paused": "#F2B23C",
}

_GLOW = {
    # (QColor, blur_radius, x_offset, y_offset)
    "idle":   (QColor(0, 0, 0, 160),       28, 0, 6),
    "active": (QColor(76, 141, 255, 80),   26, 0, 0),
    "paused": (QColor(242, 178, 60, 70),   22, 0, 0),
}


class FloatingWidget(QWidget):
    sig_capture = Signal()
    sig_capture_crop = Signal()
    sig_capture_more = Signal()
    sig_capture_more_crop = Signal()
    sig_finish_case = Signal(str)
    sig_new_batch = Signal()
    sig_open_workspace = Signal()
    sig_open_output = Signal()
    sig_settings = Signal()
    sig_stop_case = Signal()
    sig_pause_batch = Signal()
    sig_resume_batch = Signal()
    sig_finish_batch = Signal()
    sig_switch_batch = Signal()   # open Run Library for quick context switch
    sig_switch_to_run = Signal(str)   # switch to a specific open tab by run_id
    sig_quit = Signal()

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setObjectName("floatingWidget")
        self.setWindowIcon(get_app_icon())
        self._press_offset: QPoint | None = None
        self._press_global: QPoint | None = None
        self._dragging = False
        self._press_source = None
        self._status = "idle"
        self._jira_id = ""
        self._case_step = ""
        self._open_runs: list[tuple[str, str]] = []
        self._primary_capture_mode = self._load_capture_mode()
        # elapsed tracking
        self._active_start: float | None = None
        self._paused_accumulated: float = 0.0
        self._build_ui()
        self.setFixedWidth(196)
        self._restore_position()
        self._try_exclude_from_capture()

    def _build_ui(self) -> None:
        # Root layout has margin so the glow shadow isn't clipped
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(0)

        # Shell: the visible dark card with border + glow shadow
        self._shell = QFrame()
        self._shell.setObjectName("fwShell")
        root.addWidget(self._shell)

        # Drop-shadow effect for glow — mutated per state in _apply_style
        self._glow_fx = QGraphicsDropShadowEffect(self._shell)
        self._glow_fx.setOffset(0, 6)
        self._shell.setGraphicsEffect(self._glow_fx)
        self._shell.installEventFilter(self)

        outer = QVBoxLayout(self._shell)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)

        # ── HUD header ──────────────────────────────────────────────────
        hud = QHBoxLayout()
        hud.setSpacing(5)
        hud.setContentsMargins(4, 2, 4, 0)

        self._lbl_dot = QLabel("●")
        self._lbl_dot.setObjectName("fwDot")
        self._lbl_dot.setFixedWidth(10)
        hud.addWidget(self._lbl_dot)

        self._lbl_case_id = QLabel("")
        self._lbl_case_id.setObjectName("fwCaseId")
        hud.addWidget(self._lbl_case_id)

        self._lbl_step = QLabel("")
        self._lbl_step.setObjectName("fwStep")
        hud.addWidget(self._lbl_step)

        hud.addStretch()

        self._lbl_elapsed = QLabel("")
        self._lbl_elapsed.setObjectName("fwElapsed")
        hud.addWidget(self._lbl_elapsed)

        outer.addLayout(hud)

        # ── Action row ──────────────────────────────────────────────────
        action = QHBoxLayout()
        action.setSpacing(6)

        self._btn = QPushButton()
        self._btn.setObjectName("fwCapture")
        self._btn.clicked.connect(self._on_capture_clicked)
        self._btn.installEventFilter(self)
        action.addWidget(self._btn, stretch=1)

        self._btn_crop = QPushButton()
        self._btn_crop.setObjectName("fwCrop")
        self._btn_crop.setFixedWidth(38)
        self._btn_crop.clicked.connect(self._on_crop_clicked)
        self._btn_crop.installEventFilter(self)
        action.addWidget(self._btn_crop)

        outer.addLayout(action)

        # ── Icon tray ───────────────────────────────────────────────────
        tray_container = QWidget()
        tray_container.setObjectName("fwTray")
        tray_layout = QHBoxLayout(tray_container)
        tray_layout.setContentsMargins(2, 2, 2, 2)
        tray_layout.setSpacing(2)

        # \uFE0E = text variation selector — forces monochrome (non-emoji) on Windows
        self._btn_pause = QPushButton("")
        self._btn_pause.setObjectName("fwPause")
        self._btn_pause.setIcon(get_asset_icon("pause.svg"))
        self._btn_pause.setText("")
        self._btn_pause.setToolTip("Pause the batch run  ·  Shortcut: Ctrl+Alt+P")
        self._btn_pause.clicked.connect(self._on_pause_resume_clicked)
        self._btn_pause.installEventFilter(self)
        tray_layout.addWidget(self._btn_pause, stretch=1)

        self._btn_stop = QPushButton("")
        self._btn_stop.setObjectName("fwStop")
        self._btn_stop.setIcon(get_asset_icon("stop-finish-batch.svg"))
        self._btn_stop.setText("")
        self._btn_stop.setToolTip("Stop current test case — returns it to Pending")
        self._btn_stop.clicked.connect(self.sig_stop_case)
        self._btn_stop.installEventFilter(self)
        tray_layout.addWidget(self._btn_stop, stretch=1)

        self._btn_finish = QPushButton("")
        self._btn_finish.setObjectName("fwFinish")
        self._btn_finish.setIcon(get_asset_icon("finish.svg"))
        self._btn_finish.setText("")
        self._btn_finish.setToolTip("Finish test case — choose Pass, Fail, or Skip")
        self._btn_finish.clicked.connect(self._show_finish_menu_from_button)
        self._btn_finish.installEventFilter(self)
        tray_layout.addWidget(self._btn_finish, stretch=1)

        self._btn_more = QPushButton("\u2022\u2022\u2022")  # • • •
        self._btn_more.setObjectName("fwMore")
        self._btn_more.setIcon(get_asset_icon("more-menu.svg"))
        self._btn_more.setText("")
        self._btn_more.setToolTip("More options")
        self._btn_more.clicked.connect(self._show_more_menu_from_button)
        self._btn_more.installEventFilter(self)
        tray_layout.addWidget(self._btn_more, stretch=1)

        outer.addWidget(tray_container)

        # ── Elapsed QTimer ──────────────────────────────────────────────
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

        self._apply_style()
        self._update_capture_buttons()
        self._update_hud()

    def refresh_icons(self) -> None:
        self._btn.setIcon(get_asset_icon("crop.svg" if self._primary_capture_mode == "crop" else "capture.svg"))
        self._btn_crop.setIcon(get_asset_icon("capture.svg" if self._primary_capture_mode == "crop" else "crop.svg"))
        self._btn_pause.setIcon(get_asset_icon("start-resume.svg" if self._status == "paused" else "pause.svg"))
        self._btn_stop.setIcon(get_asset_icon("stop-finish-batch.svg"))
        self._btn_finish.setIcon(get_asset_icon("finish.svg"))
        self._btn_more.setIcon(get_asset_icon("more-menu.svg"))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_open_runs(self, runs: list[tuple[str, str]]) -> None:
        """Update the list of open tabs for the Switch Tab submenu.

        runs: list of (run_id, jira_id) for all currently open tabs.
        """
        self._open_runs: list[tuple[str, str]] = runs

    def set_status(
        self,
        status: str,
        jira_id: str = "",
        progress: str = "",
        case_label: str = "",
    ) -> None:
        prev = self._status
        self._status = status
        self._jira_id = jira_id.strip()
        # progress is e.g. "3 / 8" — keep for tooltip; case_label = step info
        self._case_step = case_label.strip()

        if status == "active":
            if prev != "active":
                # resuming from paused: keep accumulated, reset start
                self._active_start = time.monotonic()
            self._timer.start()
        elif status == "paused":
            if prev == "active" and self._active_start is not None:
                self._paused_accumulated += time.monotonic() - self._active_start
                self._active_start = None
            self._timer.stop()
        else:  # idle
            self._timer.stop()
            self._active_start = None
            self._paused_accumulated = 0.0

        self._apply_style()
        self._update_hud()

    def _on_pause_resume_clicked(self) -> None:
        if self._status == "paused":
            self.sig_resume_batch.emit()
        else:
            self.sig_pause_batch.emit()

    def _on_capture_clicked(self) -> None:
        crop = self._primary_capture_mode == "crop"
        if QApplication.keyboardModifiers() & Qt.ShiftModifier:
            (self.sig_capture_more_crop if crop else self.sig_capture_more).emit()
        else:
            (self.sig_capture_crop if crop else self.sig_capture).emit()

    def _on_crop_clicked(self) -> None:
        next_mode = "full" if self._primary_capture_mode == "crop" else "crop"
        self._set_primary_capture_mode(next_mode)

    def _load_capture_mode(self) -> str:
        value = QSettings("Snapitty", "Snapitty").value("floating_capture_mode", "full")
        return "crop" if value == "crop" else "full"

    def _set_primary_capture_mode(self, mode: str) -> None:
        self._primary_capture_mode = "crop" if mode == "crop" else "full"
        QSettings("Snapitty", "Snapitty").setValue(
            "floating_capture_mode",
            self._primary_capture_mode,
        )
        self._update_capture_buttons()

    def _update_capture_buttons(self) -> None:
        if self._primary_capture_mode == "crop":
            self._btn.setText("Crop")
            self._btn.setIcon(get_asset_icon("crop.svg"))
            self._btn.setToolTip(
                "Capture, then select a region to keep\n"
                "Shift-click: add cropped snap to current step\n"
                "Right-click for capture options"
            )
            self._btn_crop.setText("\u25A3\uFE0E")
            self._btn_crop.setIcon(get_asset_icon("capture.svg"))
            self._btn_crop.setText("")
            self._btn_crop.setToolTip("Switch main capture button to full snap")
        else:
            self._btn.setText("Capture")
            self._btn.setIcon(get_asset_icon("capture.svg"))
            self._btn.setToolTip(
                "Capture full snap and add as next evidence step\n"
                "Shortcut: Print Screen\n"
                "Shift-click: add snap to current step\n"
                "Right-click for capture options"
            )
            self._btn_crop.setText("\u2702\uFE0E")
            self._btn_crop.setIcon(get_asset_icon("crop.svg"))
            self._btn_crop.setText("")
            self._btn_crop.setToolTip("Switch main capture button to crop snap")

    # ------------------------------------------------------------------
    # Internal rendering
    # ------------------------------------------------------------------

    def _tick(self) -> None:
        self._update_elapsed_label()

    def _elapsed_seconds_total(self) -> float:
        total = self._paused_accumulated
        if self._active_start is not None:
            total += time.monotonic() - self._active_start
        return total

    def _update_elapsed_label(self) -> None:
        state = self._status if self._status in ("active", "paused") else "idle"
        if state == "idle":
            self._lbl_elapsed.setText("")
        elif state == "paused":
            self._lbl_elapsed.setText("PAUSED")
        else:
            secs = int(self._elapsed_seconds_total())
            self._lbl_elapsed.setText(f"{secs // 60:02d}:{secs % 60:02d}")

        self._lbl_elapsed.setProperty("state", state)
        self._lbl_elapsed.style().unpolish(self._lbl_elapsed)
        self._lbl_elapsed.style().polish(self._lbl_elapsed)

    def _update_hud(self) -> None:
        state = self._status if self._status in ("active", "paused") else "idle"
        dot_color = _DOT_COLORS[state]
        glow = f"0 0 8px {dot_color}" if state == "active" else "none"
        self._lbl_dot.setStyleSheet(f"color: {dot_color}; font-size: 8px;")

        if self._jira_id:
            self._lbl_case_id.setText(self._jira_id)
            self._lbl_case_id.setVisible(True)
        else:
            self._lbl_case_id.setVisible(False)

        if self._case_step:
            self._lbl_step.setText(f"· {self._case_step}")
            self._lbl_step.setVisible(True)
        else:
            self._lbl_step.setVisible(False)

        # Toggle pause ↔ resume glyph
        if self._status == "paused":
            self._btn_pause.setIcon(get_asset_icon("start-resume.svg"))
            self._btn_pause.setText("")
            self._btn_pause.setToolTip("Resume the batch run")
        else:
            self._btn_pause.setIcon(get_asset_icon("pause.svg"))
            self._btn_pause.setText("")
            self._btn_pause.setToolTip("Pause the batch run\nShortcut: Ctrl+Alt+P")

        self._update_elapsed_label()

    def _apply_style(self) -> None:
        state = self._status if self._status in ("active", "paused") else "idle"
        # Drive QSS border variant on the shell
        self._shell.setProperty("state", state)
        self._shell.style().unpolish(self._shell)
        self._shell.style().polish(self._shell)
        # Drive glow color + radius
        color, blur, ox, oy = _GLOW[state]
        self._glow_fx.setColor(color)
        self._glow_fx.setBlurRadius(blur)
        self._glow_fx.setOffset(ox, oy)

    # ------------------------------------------------------------------
    # Drag to reposition
    # ------------------------------------------------------------------

    def _all_interactive(self):
        return {
            getattr(self, n, None)
            for n in ("_btn", "_btn_crop", "_btn_pause", "_btn_stop",
                      "_btn_finish", "_btn_more", "_lbl_dot",
                      "_lbl_case_id", "_lbl_step", "_lbl_elapsed",
                      "_shell")
        }

    def eventFilter(self, obj, event) -> bool:
        if obj in self._all_interactive():
            if event.type() == QEvent.MouseButtonPress:
                if event.button() == Qt.LeftButton:
                    self._begin_drag(event.globalPosition().toPoint(), obj)
                    return False
                if event.button() == Qt.RightButton:
                    if obj == self._btn:
                        self._show_capture_menu(
                            event.globalPosition().toPoint(),
                            crop=self._primary_capture_mode == "crop",
                        )
                        return True
                    if obj == self._btn_crop:
                        self._show_capture_mode_menu(event.globalPosition().toPoint())
                        return True
                    self._show_context_menu(event.globalPosition().toPoint())
                    return True
            elif event.type() == QEvent.MouseMove:
                if self._handle_drag_move(event.globalPosition().toPoint(), event.buttons()):
                    return True
            elif event.type() == QEvent.MouseButtonRelease:
                if self._handle_drag_release():
                    return True
        return super().eventFilter(obj, event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._begin_drag(event.globalPosition().toPoint(), self)
        elif event.button() == Qt.RightButton:
            self._show_context_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event) -> None:
        self._handle_drag_move(event.globalPosition().toPoint(), event.buttons())

    def mouseReleaseEvent(self, event) -> None:
        self._handle_drag_release()

    def _begin_drag(self, global_pos: QPoint, source) -> None:
        self._press_offset = global_pos - self.frameGeometry().topLeft()
        self._press_global = global_pos
        self._press_source = source
        self._dragging = False

    def _handle_drag_move(self, global_pos: QPoint, buttons) -> bool:
        if self._press_offset is None or not (buttons & Qt.LeftButton):
            return False
        if self._press_global is not None and not self._dragging:
            if (global_pos - self._press_global).manhattanLength() >= QApplication.startDragDistance():
                self._dragging = True
        if self._dragging:
            self.move(global_pos - self._press_offset)
            return True
        return False

    def _handle_drag_release(self) -> bool:
        consumed = self._dragging
        if self._dragging:
            self._save_position()
            if isinstance(self._press_source, QPushButton):
                self._press_source.setDown(False)
        self._press_offset = None
        self._press_global = None
        self._press_source = None
        self._dragging = False
        return consumed

    # ------------------------------------------------------------------
    # Menus
    # ------------------------------------------------------------------

    _MENU_STYLE = """
        QMenu {
            background: #1e2533;
            color: #f0f0f0;
            border: 1px solid #3a4560;
            border-radius: 6px;
            padding: 4px;
        }
        QMenu::item {
            padding: 6px 20px 6px 12px;
            border-radius: 4px;
        }
        QMenu::item:selected {
            background: #3b5bdb;
            color: white;
        }
        QMenu::separator {
            height: 1px;
            background: #3a4560;
            margin: 4px 8px;
        }
    """

    def _show_finish_menu_from_button(self) -> None:
        pos = self._btn_finish.mapToGlobal(self._btn_finish.rect().bottomLeft())
        self._show_finish_menu(pos)

    def _show_more_menu_from_button(self) -> None:
        pos = self._btn_more.mapToGlobal(self._btn_more.rect().bottomLeft())
        self._show_context_menu(pos)

    def _show_finish_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(self._MENU_STYLE)
        for label, outcome in [("Mark Pass", "pass"), ("Mark Fail", "fail"), ("Mark Skip", "skipped")]:
            act = QAction(label, menu)
            act.triggered.connect(lambda checked=False, o=outcome: self.sig_finish_case.emit(o))
            menu.addAction(act)
        menu.exec(global_pos)

    def _show_capture_menu(self, global_pos: QPoint, crop: bool) -> None:
        self._handle_drag_release()
        menu = QMenu(self)
        menu.setStyleSheet(self._MENU_STYLE)
        for label, sig in [
            (
                "Capture New Step" if not crop else "Capture Cropped New Step",
                self.sig_capture if not crop else self.sig_capture_crop,
            ),
            (
                "Add To Current Step" if not crop else "Add Cropped To Current Step",
                self.sig_capture_more if not crop else self.sig_capture_more_crop,
            ),
        ]:
            act = QAction(label, menu)
            act.triggered.connect(sig)
            menu.addAction(act)
        menu.exec(global_pos)

    def _show_capture_mode_menu(self, global_pos: QPoint) -> None:
        self._handle_drag_release()
        menu = QMenu(self)
        menu.setStyleSheet(self._MENU_STYLE)

        full = QAction("Use Full Capture Button", menu)
        full.setCheckable(True)
        full.setChecked(self._primary_capture_mode == "full")
        full.triggered.connect(lambda _checked=False: self._set_primary_capture_mode("full"))
        menu.addAction(full)

        crop = QAction("Use Crop Capture Button", menu)
        crop.setCheckable(True)
        crop.setChecked(self._primary_capture_mode == "crop")
        crop.triggered.connect(lambda _checked=False: self._set_primary_capture_mode("crop"))
        menu.addAction(crop)

        menu.exec(global_pos)

    def _show_context_menu(self, global_pos: QPoint) -> None:
        self._handle_drag_release()
        menu = QMenu(self)
        menu.setStyleSheet(self._MENU_STYLE)

        mode_label = (
            "Set Main Button To Full Capture"
            if self._primary_capture_mode == "crop"
            else "Set Main Button To Crop Capture"
        )
        act_mode = QAction(mode_label, menu)
        act_mode.triggered.connect(lambda _checked=False: self._on_crop_clicked())
        menu.addAction(act_mode)
        menu.addSeparator()

        for label, sig in [
            ("Capture", self.sig_capture),
            ("Capture With Crop", self.sig_capture_crop),
            ("Add Snap To Current Step", self.sig_capture_more),
            ("Add Cropped Snap To Current Step", self.sig_capture_more_crop),
        ]:
            act = QAction(label, menu)
            act.triggered.connect(sig)
            menu.addAction(act)

        menu.addSeparator()

        for label, sig in [
            ("New Batch Run", self.sig_new_batch),
            ("Open Workspace", self.sig_open_workspace),
            ("Open Output Folder", self.sig_open_output),
        ]:
            act = QAction(label, menu)
            act.triggered.connect(sig)
            menu.addAction(act)

        # Switch Batch — always shown
        act_switch = QAction("Switch Batch…", menu)
        act_switch.triggered.connect(self.sig_switch_batch)
        menu.addAction(act_switch)

        # Switch Tab submenu — shown only when 2+ tabs are open
        if len(self._open_runs) >= 2:
            switch_tab_menu = QMenu("Switch Tab", menu)
            switch_tab_menu.setStyleSheet(self._MENU_STYLE)
            for run_id, jira_id in self._open_runs:
                tab_act = QAction(jira_id or run_id[:8], switch_tab_menu)
                tab_act.triggered.connect(
                    lambda *_, rid=run_id: self.sig_switch_to_run.emit(rid)
                )
                switch_tab_menu.addAction(tab_act)
            menu.addMenu(switch_tab_menu)

        menu.addSeparator()

        act_stop = QAction("Stop Current Test Case", menu)
        act_stop.triggered.connect(self.sig_stop_case)
        menu.addAction(act_stop)

        act_pause = QAction("Pause Batch", menu)
        act_pause.triggered.connect(self.sig_pause_batch)
        menu.addAction(act_pause)

        act_finish_case = QAction("Finish Test Case…", menu)
        act_finish_case.triggered.connect(lambda: self._show_finish_menu(global_pos))
        menu.addAction(act_finish_case)

        act_finish_batch = QAction("Finish Batch", menu)
        act_finish_batch.triggered.connect(self.sig_finish_batch)
        menu.addAction(act_finish_batch)

        menu.addSeparator()

        act_settings = QAction("Settings", menu)
        act_settings.triggered.connect(self.sig_settings)
        menu.addAction(act_settings)

        act_quit = QAction("Exit", menu)
        act_quit.triggered.connect(self.sig_quit)
        menu.addAction(act_quit)

        menu.exec(global_pos)

    # ------------------------------------------------------------------
    # Capture exclusion & position persistence
    # ------------------------------------------------------------------

    def _try_exclude_from_capture(self) -> None:
        if self.winId():
            set_window_capture_excluded(int(self.winId()), True)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._try_exclude_from_capture()

    def _save_position(self) -> None:
        s = QSettings("Snapitty", "Snapitty")
        s.setValue("floating/pos", self.pos())

    def _restore_position(self) -> None:
        s = QSettings("Snapitty", "Snapitty")
        pos = s.value("floating/pos")
        if pos:
            self.move(pos)
