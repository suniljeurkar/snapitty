"""Run Library dialog for reopening and exporting existing batches."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from ..icons import get_asset_icon


class RunLibraryDialog(QDialog):
    sig_open_current = Signal(str)
    sig_export = Signal(str)
    sig_open_folder = Signal(str)

    def __init__(self, runs: list[dict], parent=None):
        super().__init__(parent)
        self._runs = runs
        self.setWindowTitle("Run Library")
        self.setMinimumSize(720, 460)
        self._build_ui()
        self.load_runs(runs)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        title = QLabel("Run Library")
        title.setObjectName("heading")
        layout.addWidget(title)

        subtitle = QLabel(
            "Resume active batches, export completed work, or reopen previous captures for editing."
        )
        subtitle.setObjectName("muted")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        self._list = QListWidget()
        self._list.itemSelectionChanged.connect(self._update_buttons)
        self._list.itemDoubleClicked.connect(lambda _item: self._emit_open_current())
        layout.addWidget(self._list, 1)

        buttons = QHBoxLayout()
        buttons.addStretch()

        self._btn_open = QPushButton("Open Current")
        self._btn_open.setObjectName("primary")
        self._btn_open.setIcon(get_asset_icon("start-resume.svg"))
        self._btn_open.clicked.connect(self._emit_open_current)
        buttons.addWidget(self._btn_open)

        self._btn_export = QPushButton("Export")
        self._btn_export.setIcon(get_asset_icon("Export.svg"))
        self._btn_export.clicked.connect(self._emit_export)
        buttons.addWidget(self._btn_export)

        self._btn_folder = QPushButton("Folder")
        self._btn_folder.clicked.connect(self._emit_open_folder)
        buttons.addWidget(self._btn_folder)

        btn_close = QPushButton("Close")
        btn_close.setObjectName("ghost")
        btn_close.setIcon(get_asset_icon("close.svg"))
        btn_close.clicked.connect(self.reject)
        buttons.addWidget(btn_close)

        layout.addLayout(buttons)

    def load_runs(self, runs: list[dict]) -> None:
        self._list.clear()
        for run in runs:
            label = run.get("label", run.get("status", "")).upper()
            jira_id = run.get("jira_id", "Untitled")
            title = run.get("jira_name", "").strip() or "No title"
            meta = run.get("meta", "")
            text = f"{label}  {jira_id}  -  {title}"
            if meta:
                text = f"{text}\n{meta}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, run["id"])
            item.setData(Qt.UserRole + 1, run.get("can_export", False))
            item.setData(Qt.UserRole + 2, run.get("output_root", ""))
            item.setToolTip(run.get("output_root", ""))
            self._list.addItem(item)
        if self._list.count():
            self._list.setCurrentRow(0)
        self._update_buttons()

    def selected_run_id(self) -> str | None:
        item = self._list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def _selected_can_export(self) -> bool:
        item = self._list.currentItem()
        return bool(item and item.data(Qt.UserRole + 1))

    def _selected_folder(self) -> str:
        item = self._list.currentItem()
        return str(item.data(Qt.UserRole + 2) or "") if item else ""

    def _update_buttons(self) -> None:
        has_selection = self.selected_run_id() is not None
        self._btn_open.setEnabled(has_selection)
        self._btn_export.setEnabled(has_selection and self._selected_can_export())
        self._btn_folder.setEnabled(has_selection and bool(self._selected_folder()))

    def _emit_open_current(self) -> None:
        if run_id := self.selected_run_id():
            self.sig_open_current.emit(run_id)
            self.accept()

    def _emit_export(self) -> None:
        if run_id := self.selected_run_id():
            self.sig_export.emit(run_id)

    def _emit_open_folder(self) -> None:
        if run_id := self.selected_run_id():
            self.sig_open_folder.emit(run_id)
