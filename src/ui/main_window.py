"""
Main workspace window — shown when user opens from tray.
Hosts the capture workspace, case navigation, and tab bar for multiple open runs.
"""
from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QListWidget, QListWidgetItem,
    QSplitter, QStatusBar, QFrame, QLineEdit, QStackedLayout,
    QTabBar, QMenu, QMessageBox, QGridLayout, QSizePolicy,
)
from PySide6.QtCore import Qt, Signal, Slot, QSize, QEvent
from PySide6.QtGui import QColor, QKeySequence, QShortcut, QPixmap

from ..models import BatchRun, BatchCase, EvidenceItem
from ..storage import repositories as repo
from .icons import get_app_icon, get_asset_icon


class _ClickableLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class _InlineChipEditor(QWidget):
    value_committed = Signal(str)

    def __init__(self, prefix: str, placeholder: str = "", parent=None):
        super().__init__(parent)
        self._prefix = prefix
        self._placeholder = placeholder
        self._value = ""
        self._cancel_edit = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._stack = QStackedLayout()
        layout.addLayout(self._stack)

        self._label = _ClickableLabel()
        self._label.setToolTip("Click to edit")
        self._label.setStyleSheet(
            "QLabel { background: #1F2A3D; color: #E6ECF5; border: 1px solid #2A3752; "
            "border-radius: 6px; padding: 4px 9px; font-size: 11px; font-weight: 500; }"
            "QLabel:hover { border-color: #4C8DFF; background: #24314A; }"
        )
        self._label.clicked.connect(self._start_edit)
        self._stack.addWidget(self._label)

        self._edit = QLineEdit()
        self._edit.setPlaceholderText(placeholder)
        self._edit.setStyleSheet(
            "QLineEdit { border: 1px solid #4C8DFF; border-radius: 6px; padding: 4px 9px; "
            "background: #0E1520; color: #E6ECF5; font-size: 11px; }"
        )
        self._edit.installEventFilter(self)
        self._edit.editingFinished.connect(self._finish_edit)
        self._stack.addWidget(self._edit)

        self.set_value("")

    def set_value(self, value: str) -> None:
        self._value = value.strip()
        display = self._value or self._placeholder or "click to set"
        val_color = "#E6ECF5" if self._value else "#6E7B93"
        self._label.setText(
            f"<span style='color:#6E7B93;font-family:monospace;font-size:10px;"
            f"text-transform:uppercase;letter-spacing:1px'>{self._prefix}</span>"
            f"&nbsp; <span style='color:{val_color};font-weight:500'>{display}</span>"
        )

    def value(self) -> str:
        return self._value

    def mouseDoubleClickEvent(self, event) -> None:
        self._start_edit()
        super().mouseDoubleClickEvent(event)

    def eventFilter(self, obj, event) -> bool:
        if obj is self._edit and event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape:
            self._cancel_edit = True
            self._stack.setCurrentWidget(self._label)
            self._edit.clearFocus()
            return True
        return super().eventFilter(obj, event)

    def _start_edit(self) -> None:
        if not self.isEnabled():
            return
        self._cancel_edit = False
        self._edit.setText(self._value)
        self._stack.setCurrentWidget(self._edit)
        self._edit.setFocus()
        self._edit.selectAll()

    def _finish_edit(self) -> None:
        if self._stack.currentWidget() is not self._edit:
            return
        self._stack.setCurrentWidget(self._label)
        if self._cancel_edit:
            self._cancel_edit = False
            return
        new_value = self._edit.text().strip()
        if new_value == self._value:
            return
        self.set_value(new_value)
        self.value_committed.emit(new_value)


class _EvidenceRowWidget(QWidget):
    def __init__(
        self,
        label: str,
        tooltip: str,
        thumbnail: Path | None,
        on_retake,
        on_edit,
        on_delete=None,
        delete_tooltip: str = "Delete this step",
        meta: str = "",
        thumbnail_text: str = "",
        compact: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(8)

        show_thumb = bool(thumbnail_text) or bool(thumbnail and thumbnail.exists())
        if show_thumb:
            thumb = QLabel()
            thumb.setFixedSize(72 if not compact else 42, 48 if not compact else 24)
            thumb.setAlignment(Qt.AlignCenter)
            thumb.setObjectName("stepThumb")
            if thumbnail and thumbnail.exists():
                pixmap = QPixmap(str(thumbnail))
                if not pixmap.isNull():
                    thumb.setPixmap(
                        pixmap.scaled(thumb.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    )
                else:
                    thumb.setText(thumbnail_text)
            else:
                thumb.setText(thumbnail_text)
            layout.addWidget(thumb, 0)

        title = QLabel(label)
        title.setToolTip(tooltip)
        title.setWordWrap(False)
        title.setObjectName("stepRowLabel")
        title.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)
        text_col.addWidget(title)
        if meta:
            meta_label = QLabel(meta)
            meta_label.setObjectName("stepRowMeta")
            meta_label.setWordWrap(False)
            text_col.addWidget(meta_label)
        layout.addLayout(text_col, 1)

        for icon_name, tip, callback, obj_name in [
            ("retake-screenshot.svg", "Retake snap", on_retake, "rowIcon"),
            ("edit-title-note.svg", "Edit title, note, or snap", on_edit, "rowIcon"),
        ]:
            btn = QPushButton("")
            btn.setObjectName(obj_name)
            btn.setToolTip(tip)
            btn.setFixedSize(30, 28)
            btn.setIcon(get_asset_icon(icon_name))
            btn.clicked.connect(callback)
            layout.addWidget(btn)

        if on_delete:
            btn_delete = QPushButton("")
            btn_delete.setObjectName("rowDanger")
            btn_delete.setToolTip(delete_tooltip)
            btn_delete.setFixedSize(30, 28)
            btn_delete.setIcon(get_asset_icon("delete-close-row.svg"))
            btn_delete.setText("")
            btn_delete.clicked.connect(on_delete)
            layout.addWidget(btn_delete)


# Tab status colours (text colour on the QTabBar)
_TAB_COLORS = {
    "active":    QColor("#4C8DFF"),
    "paused":    QColor("#F2B23C"),
    "completed": QColor("#3DD17F"),
    "abandoned": QColor("#6E7B93"),
}


class MainWindow(QMainWindow):
    sig_capture_requested = Signal()
    sig_capture_crop_requested = Signal()
    sig_paste_screenshot = Signal()
    sig_add_note = Signal()
    sig_finish_case = Signal(str)       # outcome
    sig_next_block = Signal()
    sig_edit_title = Signal(str)        # evidence item id
    sig_view_step = Signal(str, int)    # evidence item id, attachment index
    sig_export = Signal()
    sig_open_output = Signal()
    sig_new_batch = Signal()
    sig_add_cases = Signal()
    sig_run_library = Signal()
    sig_case_selected = Signal(str)     # batch case id
    sig_run_field_edited = Signal(str, str)
    # Tab signals
    sig_tab_changed = Signal(str)       # run_id of newly focused tab
    sig_tab_closed = Signal(str)        # run_id of closed tab
    # Direct case start
    sig_start_case = Signal(str)        # case_id
    # Evidence reorder: list of evidence_item IDs in new order (top-level only)
    sig_reorder_steps = Signal(list)
    # Retake the primary screenshot for a step (preserves title/note)
    sig_retake_step = Signal(str)       # evidence_item_id
    sig_retake_shot = Signal(str, int)  # evidence_item_id, attachment index
    sig_delete_step = Signal(str)       # evidence_item_id
    sig_delete_shot = Signal(str, int)  # evidence_item_id, attachment index
    sig_delete_case = Signal(str)       # batch case id

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Snapitty")
        self.setWindowIcon(get_app_icon())
        self.setMinimumSize(900, 600)
        self._run_root: Path | None = None
        self._current_run_id: str = ""
        self._build_ui()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Tab bar ──────────────────────────────────────────────────────
        self._tab_bar = QTabBar()
        self._tab_bar.setObjectName("runTabs")
        self._tab_bar.setTabsClosable(False)
        self._tab_bar.setMovable(False)
        self._tab_bar.setUsesScrollButtons(True)
        self._tab_bar.setExpanding(False)
        self._tab_bar.currentChanged.connect(self._on_tab_current_changed)
        self._tab_bar.tabCloseRequested.connect(self._on_tab_close_requested)
        self._tab_bar.hide()   # hidden until first tab is added
        root.addWidget(self._tab_bar)

        # ── Splitter (left panel + workspace) ───────────────────────────
        splitter_container = QWidget()
        splitter_layout = QVBoxLayout(splitter_container)
        splitter_layout.setContentsMargins(0, 0, 0, 0)
        splitter_layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)
        splitter_layout.addWidget(splitter)
        splitter.addWidget(self._build_left_panel())
        splitter.addWidget(self._build_workspace())
        splitter.setSizes([280, 620])
        root.addWidget(splitter_container, stretch=1)

        self.setStatusBar(QStatusBar())
        QShortcut(QKeySequence.StandardKey.Paste, self, activated=self.sig_paste_screenshot)

    def _build_left_panel(self) -> QWidget:
        panel = QFrame()
        panel.setFrameShape(QFrame.StyledPanel)
        layout = QVBoxLayout(panel)

        self._lbl_run_id = QLabel("No active batch")
        self._lbl_run_id.setObjectName("jiraBadge")
        self._lbl_run_id.setWordWrap(True)
        layout.addWidget(self._lbl_run_id)

        self._lbl_progress = QLabel("")
        self._lbl_progress.setObjectName("muted")
        self._lbl_progress.hide()
        layout.addWidget(self._lbl_progress)

        self._run_title_chip = _InlineChipEditor("Title", "Add Jira title")
        self._run_title_chip.setFixedHeight(36)
        self._run_title_chip.value_committed.connect(
            lambda value: self.sig_run_field_edited.emit("jira_name", value)
        )
        layout.addWidget(self._run_title_chip)

        run_meta_row = QHBoxLayout()
        run_meta_row.setSpacing(6)
        self._build_chip = _InlineChipEditor("Build", "Set build")
        self._build_chip.setFixedHeight(36)
        self._build_chip.value_committed.connect(
            lambda value: self.sig_run_field_edited.emit("build_number", value)
        )
        run_meta_row.addWidget(self._build_chip)

        self._env_chip = _InlineChipEditor("Env", "Set env")
        self._env_chip.setFixedHeight(36)
        self._env_chip.value_committed.connect(
            lambda value: self.sig_run_field_edited.emit("environment", value)
        )
        run_meta_row.addWidget(self._env_chip)
        layout.addLayout(run_meta_row)

        case_header = QHBoxLayout()
        lbl_cases = QLabel("TEST CASES")
        lbl_cases.setObjectName("sectionLabel")
        case_header.addWidget(lbl_cases)
        case_header.addStretch()

        self._btn_add_cases = QPushButton("+")
        self._btn_add_cases.setObjectName("rowIcon")
        self._btn_add_cases.setToolTip("Add test cases")
        self._btn_add_cases.setFixedSize(28, 24)
        self._btn_add_cases.setIcon(get_asset_icon("add-test-cases.svg"))
        self._btn_add_cases.setText("")
        self._btn_add_cases.clicked.connect(self.sig_add_cases)
        self._btn_add_cases.setEnabled(False)
        case_header.addWidget(self._btn_add_cases)

        self._btn_delete_case = QPushButton("")
        self._btn_delete_case.setObjectName("rowDanger")
        self._btn_delete_case.setToolTip("Delete selected test case")
        self._btn_delete_case.setFixedSize(28, 24)
        self._btn_delete_case.setIcon(get_asset_icon("delete-close-row.svg"))
        self._btn_delete_case.setText("")
        self._btn_delete_case.clicked.connect(self._confirm_delete_selected_case)
        self._btn_delete_case.setEnabled(False)
        case_header.addWidget(self._btn_delete_case)
        layout.addLayout(case_header)

        self._case_list = QListWidget()
        self._case_list.currentRowChanged.connect(self._on_case_selected)
        layout.addWidget(self._case_list)

        btn_new = QPushButton("New Batch Run")
        btn_new.setObjectName("primary")
        btn_new.setIcon(get_asset_icon("new-batch-add-row.svg"))
        btn_new.setToolTip("Start a new batch run — enter Jira ID, build info, and queue your test cases")
        btn_new.clicked.connect(self.sig_new_batch)

        self._btn_export = QPushButton("Export...")
        self._btn_export.setIcon(get_asset_icon("Export.svg"))
        self._btn_export.setToolTip("Export evidence as Word documents (split per test case, combined, or hybrid ZIP)")
        self._btn_export.clicked.connect(self.sig_export)

        btn_library = QPushButton("Run Library")
        btn_library.setToolTip("Resume, export, or open previous batches")
        btn_library.clicked.connect(self.sig_run_library)

        btn_open = QPushButton("Open Captures")
        btn_open.setToolTip("Open the capture folder for current and previous runs")
        btn_open.clicked.connect(self.sig_open_output)
        action_grid = QGridLayout()
        action_grid.setSpacing(6)
        action_grid.addWidget(btn_new, 0, 0)
        action_grid.addWidget(self._btn_export, 0, 1)
        action_grid.addWidget(btn_library, 1, 0)
        action_grid.addWidget(btn_open, 1, 1)
        layout.addLayout(action_grid)

        return panel

    def _build_workspace(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setSpacing(6)

        # ── Active-run context strip ─────────────────────────────────────
        self._context_strip = QFrame()
        self._context_strip.setObjectName("contextStrip")
        self._context_strip.setFixedHeight(28)
        self._context_strip.hide()
        strip_layout = QHBoxLayout(self._context_strip)
        strip_layout.setContentsMargins(10, 0, 10, 0)
        self._lbl_context = QLabel("")
        self._lbl_context.setObjectName("contextLabel")
        strip_layout.addWidget(self._lbl_context)
        strip_layout.addStretch()
        layout.addWidget(self._context_strip)

        # ── Case header row ──────────────────────────────────────────────
        case_header_row = QHBoxLayout()
        case_header_row.setSpacing(10)
        self._lbl_case = QLabel("Select a test case")
        self._lbl_case.setObjectName("heading")
        case_header_row.addWidget(self._lbl_case)
        self._lbl_status_pill = QLabel("")
        self._lbl_status_pill.setObjectName("statusPill")
        self._lbl_status_pill.hide()
        case_header_row.addWidget(self._lbl_status_pill)

        self._btn_start_case = QPushButton("Start This Case")
        self._btn_start_case.setObjectName("primary")
        self._btn_start_case.setIcon(get_asset_icon("start-resume.svg"))
        self._btn_start_case.setToolTip("Begin capturing evidence for this test case")
        self._btn_start_case.clicked.connect(self._on_start_case_clicked)
        self._btn_start_case.hide()
        case_header_row.addWidget(self._btn_start_case)

        case_header_row.addStretch()
        layout.addLayout(case_header_row)

        self._lbl_meta = QLabel("")
        self._lbl_meta.setObjectName("muted")
        layout.addWidget(self._lbl_meta)

        # ── Action buttons ───────────────────────────────────────────────
        btn_row = QHBoxLayout()
        self._btn_capture = QPushButton("Capture")
        self._btn_capture.setObjectName("primary")
        self._btn_capture.setIcon(get_asset_icon("capture.svg"))
        self._btn_capture.setToolTip(
            "Take a snap and add it as the next evidence step\n"
            "Shortcut: Print Screen  (or Ctrl+Alt+S if override is off)"
        )
        self._btn_capture.clicked.connect(self.sig_capture_requested)
        btn_row.addWidget(self._btn_capture)

        self._btn_capture_crop = QPushButton("")
        self._btn_capture_crop.setObjectName("fwCrop")
        self._btn_capture_crop.setFixedWidth(36)
        self._btn_capture_crop.setIcon(get_asset_icon("crop.svg"))
        self._btn_capture_crop.setText("")
        self._btn_capture_crop.setToolTip(
            "Capture then drag to select a region to crop\n"
            "Same as Capture but lets you pick the area to keep"
        )
        self._btn_capture_crop.clicked.connect(self.sig_capture_crop_requested)
        btn_row.addWidget(self._btn_capture_crop)

        self._btn_paste = QPushButton("Paste")
        self._btn_paste.setIcon(get_asset_icon("paste.svg"))
        self._btn_paste.setToolTip(
            "Add the current clipboard image as the next evidence snap  (Ctrl+V)"
        )
        self._btn_paste.clicked.connect(self.sig_paste_screenshot)
        btn_row.addWidget(self._btn_paste)

        self._btn_add_note = QPushButton("Note")
        self._btn_add_note.setObjectName("ghost")
        self._btn_add_note.setIcon(get_asset_icon("edit-title-note.svg"))
        self._btn_add_note.setToolTip(
            "Add a text-only note step — no snap required\n"
            "Useful for timing observations, console output, or negative results"
        )
        self._btn_add_note.clicked.connect(self.sig_add_note)
        btn_row.addWidget(self._btn_add_note)

        btn_row.addStretch()

        self._btn_pass = QPushButton("Pass")
        self._btn_pass.setObjectName("success")
        self._btn_pass.setIcon(get_asset_icon("pass-exported.svg"))
        self._btn_pass.setToolTip("Mark this test case as Passed and open the Next Case dialog")
        self._btn_pass.clicked.connect(lambda: self.sig_finish_case.emit("pass"))
        btn_row.addWidget(self._btn_pass)

        self._btn_fail = QPushButton("Fail")
        self._btn_fail.setObjectName("danger")
        self._btn_fail.setIcon(get_asset_icon("fail.svg"))
        self._btn_fail.setToolTip("Mark this test case as Failed and open the Next Case dialog")
        self._btn_fail.clicked.connect(lambda: self.sig_finish_case.emit("fail"))
        btn_row.addWidget(self._btn_fail)

        self._btn_skip = QPushButton("Skip")
        self._btn_skip.setObjectName("ghost")
        self._btn_skip.setIcon(get_asset_icon("skip.svg"))
        self._btn_skip.setToolTip("Mark this test case as Skipped (not executed) and open the Next Case dialog")
        self._btn_skip.clicked.connect(lambda: self.sig_finish_case.emit("skipped"))
        btn_row.addWidget(self._btn_skip)

        self._btn_next = QPushButton("Next Case")
        self._btn_next.setIcon(get_asset_icon("next-case.svg"))
        self._btn_next.setToolTip(
            "Advance to the next pending test case in the queue\n"
            "Shortcut: Ctrl+Alt+N"
        )
        self._btn_next.clicked.connect(self.sig_next_block)
        btn_row.addWidget(self._btn_next)
        layout.addLayout(btn_row)

        # Evidence step list
        self._step_list = QListWidget()
        self._step_list.setIconSize(QSize(72, 48))
        self._step_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self._step_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._step_list.itemDoubleClicked.connect(self._on_step_double_click)
        self._step_list.customContextMenuRequested.connect(self._on_step_context_menu)
        self._step_list.model().rowsMoved.connect(lambda *_: self._on_steps_reordered())
        layout.addWidget(self._step_list, 1)

        self.clear_run()
        self.clear_case()
        return panel

    # ------------------------------------------------------------------
    # Tab management (public API called by controller)
    # ------------------------------------------------------------------

    def add_run_tab(self, run_id: str, jira_id: str, status: str) -> None:
        """Add a tab for the given run (no-op if already present)."""
        if self._tab_index_for_run(run_id) >= 0:
            return
        idx = self._tab_bar.addTab(jira_id or run_id[:8])
        self._tab_bar.setTabData(idx, run_id)
        self._tab_bar.setTabTextColor(idx, _TAB_COLORS.get(status, _TAB_COLORS["abandoned"]))
        self._tab_bar.setTabToolTip(idx, f"{jira_id}  [{status}]")
        self._tab_bar.setTabButton(idx, QTabBar.ButtonPosition.RightSide, self._make_tab_close_button(run_id))
        if self._tab_bar.count() == 1:
            self._tab_bar.show()
        elif self._tab_bar.count() >= 2:
            self._tab_bar.show()

    def remove_run_tab(self, run_id: str) -> None:
        idx = self._tab_index_for_run(run_id)
        if idx >= 0:
            self._tab_bar.removeTab(idx)
        if self._tab_bar.count() == 0:
            self._tab_bar.hide()

    def focus_run_tab(self, run_id: str) -> None:
        idx = self._tab_index_for_run(run_id)
        if idx >= 0 and self._tab_bar.currentIndex() != idx:
            self._tab_bar.blockSignals(True)
            self._tab_bar.setCurrentIndex(idx)
            self._tab_bar.blockSignals(False)
            self._current_run_id = run_id

    def update_run_tab(self, run_id: str, jira_id: str, status: str) -> None:
        idx = self._tab_index_for_run(run_id)
        if idx >= 0:
            self._tab_bar.setTabText(idx, jira_id or run_id[:8])
            self._tab_bar.setTabTextColor(idx, _TAB_COLORS.get(status, _TAB_COLORS["abandoned"]))
            self._tab_bar.setTabToolTip(idx, f"{jira_id}  [{status}]")

    def refresh_icons(self) -> None:
        self._btn_add_cases.setIcon(get_asset_icon("add-test-cases.svg"))
        self._btn_delete_case.setIcon(get_asset_icon("delete-close-row.svg"))
        self._btn_export.setIcon(get_asset_icon("Export.svg"))
        self._btn_start_case.setIcon(get_asset_icon("start-resume.svg"))
        self._btn_capture.setIcon(get_asset_icon("capture.svg"))
        self._btn_capture_crop.setIcon(get_asset_icon("crop.svg"))
        self._btn_paste.setIcon(get_asset_icon("paste.svg"))
        self._btn_add_note.setIcon(get_asset_icon("edit-title-note.svg"))
        self._btn_pass.setIcon(get_asset_icon("pass-exported.svg"))
        self._btn_fail.setIcon(get_asset_icon("fail.svg"))
        self._btn_skip.setIcon(get_asset_icon("skip.svg"))
        self._btn_next.setIcon(get_asset_icon("next-case.svg"))
        for index in range(self._tab_bar.count()):
            run_id = self._tab_bar.tabData(index)
            if run_id:
                self._tab_bar.setTabButton(
                    index,
                    QTabBar.ButtonPosition.RightSide,
                    self._make_tab_close_button(run_id),
                )

    def open_run_ids(self) -> list[str]:
        """Return run_ids of all open tabs in order."""
        return [
            self._tab_bar.tabData(i)
            for i in range(self._tab_bar.count())
            if self._tab_bar.tabData(i)
        ]

    def _tab_index_for_run(self, run_id: str) -> int:
        for i in range(self._tab_bar.count()):
            if self._tab_bar.tabData(i) == run_id:
                return i
        return -1

    def _make_tab_close_button(self, run_id: str) -> QWidget:
        wrap = QWidget()
        layout = QHBoxLayout(wrap)
        layout.setContentsMargins(0, 0, 10, 0)
        layout.setSpacing(0)
        btn = QPushButton("")
        btn.setObjectName("tabClose")
        btn.setIcon(get_asset_icon("close.svg"))
        btn.setToolTip("Close this run tab")
        btn.setFixedSize(16, 16)
        btn.setFocusPolicy(Qt.NoFocus)
        btn.clicked.connect(lambda _checked=False, rid=run_id: self.sig_tab_closed.emit(rid))
        layout.addWidget(btn)
        return wrap

    @Slot(int)
    def _on_tab_current_changed(self, index: int) -> None:
        if index < 0:
            return
        run_id = self._tab_bar.tabData(index)
        if run_id and run_id != self._current_run_id:
            self._current_run_id = run_id
            self.sig_tab_changed.emit(run_id)

    @Slot(int)
    def _on_tab_close_requested(self, index: int) -> None:
        run_id = self._tab_bar.tabData(index)
        if run_id:
            self.sig_tab_closed.emit(run_id)

    # ------------------------------------------------------------------
    # Public update methods (called by the controller)
    # ------------------------------------------------------------------

    def load_run(self, run: BatchRun) -> None:
        self._run_root = Path(run.output_root) if run.output_root else None
        self._lbl_run_id.setText(run.jira_id or "Untitled batch")
        for chip in (self._run_title_chip, self._build_chip, self._env_chip):
            chip.setEnabled(True)
        self._run_title_chip.set_value(run.jira_name)
        self._build_chip.set_value(run.build_number)
        self._env_chip.set_value(run.environment)
        self._btn_add_cases.setEnabled(run.status in {"active", "paused"})
        self._update_case_delete_state()
        self._update_context_strip(run)

    def set_progress(self, done: int, total: int) -> None:
        if total > 0:
            self._lbl_progress.setText(f"{done} of {total} cases done")
            self._lbl_progress.show()
        else:
            self._lbl_progress.hide()

    def set_export_done(self, exported: bool) -> None:
        if exported:
            self._btn_export.setText("Exported")
            self._btn_export.setIcon(get_asset_icon("pass-exported.svg"))
            self._btn_export.setToolTip("This batch has already been exported — click to export again or in a different format")
        else:
            self._btn_export.setText("Export...")
            self._btn_export.setIcon(get_asset_icon("Export.svg"))
            self._btn_export.setToolTip("Export evidence as Word documents (split per test case, combined, or hybrid ZIP)")

    def load_cases(self, cases: list[BatchCase]) -> None:
        self._case_list.clear()
        for case in cases:
            tag, bg_color, fg_color, bold, italic = self._case_visuals(case)
            label = f"[{tag}] {case.display_id}  {case.test_case_name}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, case.id)
            item.setBackground(bg_color)
            item.setForeground(fg_color)
            font = item.font()
            font.setBold(bold)
            font.setItalic(italic)
            item.setFont(font)
            item.setToolTip(f"{case.display_id}\nStatus: {tag}\n{case.test_case_name}")
            self._case_list.addItem(item)
        self._update_case_delete_state()

    def load_case(self, case: BatchCase, run: BatchRun) -> None:
        self._step_list.show()
        self._lbl_case.setText(f"{case.display_id} — {case.test_case_name}")
        self._lbl_meta.setText(
            f"Priority: {case.priority or '—'}  ·  Env: {run.environment or '—'}  ·  "
            f"Build: {run.build_number or '—'}"
        )
        status_text = self._case_status_text(case)
        pill_state = self._pill_state(case)
        self._lbl_status_pill.setText(status_text)
        self._lbl_status_pill.setProperty("state", pill_state)
        self._lbl_status_pill.style().unpolish(self._lbl_status_pill)
        self._lbl_status_pill.style().polish(self._lbl_status_pill)
        self._lbl_status_pill.show()

        # Show "Start This Case" for cases that can be started
        can_start = case.status in {"pending"} and run.status in {"active", "paused"}
        self._btn_start_case.setVisible(can_start)
        self._btn_start_case.setProperty("_case_id", case.id)
        for btn in (
            self._btn_capture,
            self._btn_capture_crop,
            self._btn_paste,
            self._btn_add_note,
            self._btn_next,
        ):
            btn.setEnabled(True)

    def load_evidence(self, items: list[EvidenceItem]) -> None:
        self._step_list.clear()
        show_times = repo.get_setting("show_capture_times_app", "false") == "true"
        for item in items:
            snap_count = len(item.attachments) if item.attachments else (1 if item.image_path else 0)
            is_note_only = not item.image_path
            label = f"Step {item.step_number:03d} - {item.display_title}"
            meta_parts = []
            if snap_count:
                meta_parts.append(f"{snap_count} snap{'s' if snap_count != 1 else ''}")
            if is_note_only:
                meta_parts.append("Note")
            if show_times and item.captured_at:
                meta_parts.append(item.captured_at[11:19])
            meta = "  |  ".join(meta_parts)
            li = QListWidgetItem("")
            li.setData(Qt.UserRole, item.id)
            li.setData(Qt.UserRole + 1, 0)
            li.setData(Qt.UserRole + 2, True)   # marks this as a top-level step row
            li.setToolTip(item.note or item.display_title)
            li.setSizeHint(QSize(100, 78))
            if is_note_only:
                from PySide6.QtGui import QFont
                f = li.font()
                f.setItalic(True)
                li.setFont(f)
            first_attachment = item.attachments[0] if item.attachments else None
            thumb_path = None
            if self._run_root and not is_note_only:
                if snap_count > 1:
                    thumb_path = None
                elif first_attachment:
                    thumb_path = self._preview_path(first_attachment.thumbnail_path, first_attachment.image_path)
                else:
                    thumb_path = self._preview_path(item.thumbnail_path, item.image_path)
            self._step_list.addItem(li)
            top_widget = _EvidenceRowWidget(
                label,
                item.note or item.display_title,
                thumb_path,
                on_retake=lambda _checked=False, item_id=item.id: self.sig_retake_step.emit(item_id),
                on_edit=lambda _checked=False, item_id=item.id: self.sig_edit_title.emit(item_id),
                on_delete=lambda _checked=False, item_id=item.id: self._confirm_delete_step(item_id),
                meta=meta,
                thumbnail_text="NOTE" if is_note_only else "",
            )
            self._step_list.setItemWidget(li, top_widget)
            if len(item.attachments) > 1:
                for index, attachment in enumerate(item.attachments, start=1):
                    snap_label = f"Snap {index:02d}"
                    snap_meta = attachment.captured_at[11:19] if show_times and attachment.captured_at else ""
                    snap_item = QListWidgetItem("")
                    snap_item.setData(Qt.UserRole, item.id)
                    snap_item.setData(Qt.UserRole + 1, index - 1)
                    snap_item.setData(Qt.UserRole + 2, False)
                    snap_item.setSizeHint(QSize(100, 38 if not show_times else 50))
                    snap_item.setToolTip(f"Double-click to edit snap {index} of step {item.step_number:03d}")
                    self._step_list.addItem(snap_item)
                    snap_widget = _EvidenceRowWidget(
                        snap_label,
                        f"Edit snap {index} of step {item.step_number:03d}",
                        self._preview_path(attachment.thumbnail_path, attachment.image_path),
                        on_retake=lambda _checked=False, item_id=item.id, shot_index=index - 1: self.sig_retake_shot.emit(item_id, shot_index),
                        on_edit=lambda _checked=False, item_id=item.id, shot_index=index - 1: self.sig_view_step.emit(item_id, shot_index),
                        on_delete=lambda _checked=False, item_id=item.id, shot_index=index - 1: self._confirm_delete_shot(item_id, shot_index),
                        delete_tooltip="Delete this snap",
                        meta=snap_meta,
                        compact=True,
                        thumbnail_text="",
                    )
                    self._step_list.setItemWidget(snap_item, snap_widget)

        # Disable outcome buttons when no evidence has been captured yet
        has_steps = len(items) > 0
        if has_steps:
            self._btn_pass.setToolTip("Mark this test case as Passed and open the Next Case dialog")
            self._btn_fail.setToolTip("Mark this test case as Failed and open the Next Case dialog")
            self._btn_skip.setToolTip("Mark this test case as Skipped (not executed) and open the Next Case dialog")
        else:
            empty_tip = "Capture at least one snap before marking an outcome"
            self._btn_pass.setToolTip(empty_tip)
            self._btn_fail.setToolTip(empty_tip)
            self._btn_skip.setToolTip(empty_tip)
        for btn in (self._btn_pass, self._btn_fail, self._btn_skip):
            btn.setEnabled(has_steps)

    def set_status(self, msg: str) -> None:
        self.statusBar().showMessage(msg, 4000)

    def _preview_path(self, thumbnail_rel: str = "", image_rel: str = "") -> Path | None:
        if not self._run_root:
            return None
        for rel_path in (thumbnail_rel, image_rel):
            if rel_path:
                path = self._run_root / rel_path
                if path.exists():
                    return path
        return None

    def clear_run(self) -> None:
        self._run_root = None
        self._lbl_run_id.setText("No active batch")
        self._lbl_progress.hide()
        self._run_title_chip.set_value("")
        self._build_chip.set_value("")
        self._env_chip.set_value("")
        self._run_title_chip.setEnabled(False)
        self._build_chip.setEnabled(False)
        self._env_chip.setEnabled(False)
        self._btn_add_cases.setEnabled(False)
        self._btn_delete_case.setEnabled(False)
        self._btn_export.setText("Export...")
        self._btn_export.setIcon(get_asset_icon("Export.svg"))
        self._context_strip.hide()

    def clear_case(self) -> None:
        if self._run_root is None:
            self._lbl_case.setText("Start a batch or create a test case")
            self._lbl_meta.setText("Use New Batch Run to begin, or capture first and route it into a fresh test case.")
        else:
            self._lbl_case.setText("Select a test case")
            self._lbl_meta.setText("Choose a case from the left panel to start capturing evidence.")
        self._lbl_status_pill.hide()
        self._btn_start_case.hide()
        for btn in (
            self._btn_capture,
            self._btn_capture_crop,
            self._btn_paste,
            self._btn_add_note,
            self._btn_pass,
            self._btn_fail,
            self._btn_skip,
            self._btn_next,
        ):
            btn.setEnabled(False)
        if hasattr(self, "_step_list"):
            self._step_list.hide()

    # ------------------------------------------------------------------
    # Internal slots
    # ------------------------------------------------------------------

    @Slot(int)
    def _on_case_selected(self, row: int) -> None:
        self._update_case_delete_state()
        case_id = self.get_selected_case_id()
        if case_id:
            self.sig_case_selected.emit(case_id)

    def _on_step_context_menu(self, pos) -> None:
        item = self._step_list.itemAt(pos)
        if not item or not item.data(Qt.UserRole + 2):   # top-level steps only
            return
        item_id = item.data(Qt.UserRole)
        if not item_id:
            return
        menu = QMenu(self._step_list)
        act_retake = menu.addAction(get_asset_icon("retake-screenshot.svg"), "Retake Snap")
        act_retake.setToolTip("Capture a new snap and replace this one; title and note are kept")
        act_edit = menu.addAction(get_asset_icon("edit-title-note.svg"), "Edit Title / Note")
        act_edit.setToolTip("Edit the title and note for this step")
        act_delete = menu.addAction(get_asset_icon("delete-close-row.svg"), "Delete Step")
        act_delete.setToolTip("Delete this step and renumber the remaining steps")
        chosen = menu.exec(self._step_list.viewport().mapToGlobal(pos))
        if chosen == act_retake:
            self.sig_retake_step.emit(item_id)
        elif chosen == act_edit:
            self.sig_edit_title.emit(item_id)
        elif chosen == act_delete:
            self._confirm_delete_step(item_id)

    def _confirm_delete_step(self, item_id: str) -> None:
        choice = QMessageBox.warning(
            self,
            "Delete Step",
            "Delete this evidence step? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        if choice == QMessageBox.Yes:
            self.sig_delete_step.emit(item_id)

    def _confirm_delete_shot(self, item_id: str, shot_index: int) -> None:
        choice = QMessageBox.warning(
            self,
            "Delete Snap",
            "Delete this snap from the step? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        if choice == QMessageBox.Yes:
            self.sig_delete_shot.emit(item_id, shot_index)

    def _confirm_delete_selected_case(self) -> None:
        case_id = self.get_selected_case_id()
        if not case_id:
            return
        choice = QMessageBox.warning(
            self,
            "Delete Test Case",
            "Delete the selected test case and all its evidence? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        if choice == QMessageBox.Yes:
            self.sig_delete_case.emit(case_id)

    def _on_steps_reordered(self) -> None:
        ordered_ids = []
        for i in range(self._step_list.count()):
            item = self._step_list.item(i)
            if item and item.data(Qt.UserRole + 2):   # top-level step items only
                item_id = item.data(Qt.UserRole)
                if item_id:
                    ordered_ids.append(item_id)
        if ordered_ids:
            self.sig_reorder_steps.emit(ordered_ids)

    def _on_step_double_click(self, item: QListWidgetItem) -> None:
        item_id = item.data(Qt.UserRole)
        if item_id:
            shot_index = item.data(Qt.UserRole + 1)
            self.sig_view_step.emit(item_id, int(shot_index or 0))

    def _on_start_case_clicked(self) -> None:
        case_id = self._btn_start_case.property("_case_id")
        if case_id:
            self.sig_start_case.emit(case_id)

    def get_selected_case_id(self) -> str | None:
        item = self._case_list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def _update_case_delete_state(self) -> None:
        if hasattr(self, "_btn_delete_case"):
            self._btn_delete_case.setEnabled(self.get_selected_case_id() is not None)

    def select_case(self, case_id: str) -> None:
        for row in range(self._case_list.count()):
            item = self._case_list.item(row)
            if item and item.data(Qt.UserRole) == case_id:
                self._case_list.setCurrentRow(row)
                return

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _update_context_strip(self, run: BatchRun) -> None:
        status_map = {
            "active":    ("●", "#4C8DFF", "CAPTURING"),
            "paused":    ("⏸", "#F2B23C", "PAUSED"),
            "completed": ("◉", "#6E7B93", "COMPLETED"),
            "abandoned": ("◉", "#6E7B93", "ABANDONED"),
        }
        dot, color, label = status_map.get(run.status, ("◉", "#6E7B93", run.status.upper()))
        self._lbl_context.setText(
            f"<span style='color:{color}'>{dot} {label}</span>"
            f"&nbsp;&nbsp;<span style='color:#A7B3C7;font-weight:600'>{run.jira_id}</span>"
        )
        self._context_strip.setStyleSheet(
            f"QFrame#contextStrip {{ background: {color}18; border-bottom: 1px solid {color}40; }}"
        )
        self._context_strip.show()

    def _case_status_text(self, case: BatchCase) -> str:
        if case.status == "done" and case.outcome:
            return case.outcome.upper()
        return case.status.replace("_", " ").upper()

    def _pill_state(self, case: BatchCase) -> str:
        if case.status == "done":
            return case.outcome or "pending"
        if case.status == "in_progress":
            return "active"
        return case.status

    def _case_visuals(self, case: BatchCase) -> tuple[str, QColor, QColor, bool, bool]:
        if case.status == "in_progress":
            return "ACTIVE", QColor(41, 98, 255, 36), QColor("#E6ECF5"), True, False
        if case.status == "done":
            if case.outcome == "pass":
                return "PASS", QColor(46, 125, 50, 34), QColor("#D9FBE6"), False, False
            if case.outcome == "fail":
                return "FAIL", QColor(183, 28, 28, 34), QColor("#FFD7DE"), True, False
            return "DONE", QColor(96, 125, 139, 24), QColor("#E6ECF5"), False, False
        if case.status == "skipped":
            return "SKIP", QColor(97, 97, 97, 24), QColor("#A7B3C7"), False, True
        if case.status == "blocked":
            return "BLOCK", QColor(255, 143, 0, 32), QColor("#FFE4AD"), True, False
        return "PENDING", QColor(0, 0, 0, 0), QColor("#E6ECF5"), False, False
