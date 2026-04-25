"""
WF-08: Export Center dialog.
"""
import subprocess
import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QProgressBar, QCheckBox, QLineEdit, QFileDialog,
)
from PySide6.QtCore import Qt, QThread, Signal

from ...models import BatchRun
from ...services.export_service import run_export
from ...storage import repositories as repo
from ...utils.paths import default_exports_root
from ..icons import get_asset_icon


class _ExportWorker(QThread):
    finished = Signal(str, str)     # status, output_path

    def __init__(self, run: BatchRun, mode: str, export_root: str = ""):
        super().__init__()
        self._run = run
        self._mode = mode
        self._export_root = export_root

    def run(self) -> None:
        job = run_export(self._run, self._mode, self._export_root)
        self.finished.emit(job.status, job.output_path)


class ExportCenterDialog(QDialog):
    def __init__(self, run: BatchRun, parent=None):
        super().__init__(parent)
        self._run = run
        self.setWindowTitle("Export Evidence")
        self.setMinimumWidth(520)
        self._worker: _ExportWorker | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(
            f"<b>{self._run.jira_id}</b> — {self._run.jira_name}"
        ))

        default_folder = Path(repo.get_setting("export_root", "").strip() or default_exports_root())
        destination = QLabel(f"Default destination: {default_folder}")
        destination.setObjectName("muted")
        destination.setWordWrap(True)
        layout.addWidget(destination)

        form_row = QHBoxLayout()
        form_row.addWidget(QLabel("Export Mode:"))
        self._mode = QComboBox()
        self._mode.addItems(["split", "combined", "hybrid"])
        self._mode.setCurrentText(self._run.export_mode)
        form_row.addWidget(self._mode)
        layout.addLayout(form_row)

        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Output Folder:"))
        self._out_path = QLineEdit("")
        self._out_path.setPlaceholderText(str(default_folder))
        out_row.addWidget(self._out_path)
        btn_browse = QPushButton("Browse…")
        btn_browse.setToolTip("Choose a custom folder where exported files will be saved")
        btn_browse.clicked.connect(self._browse)
        out_row.addWidget(btn_browse)
        layout.addLayout(out_row)

        self._open_after = QCheckBox("Open output folder when done")
        self._open_after.setChecked(True)
        layout.addWidget(self._open_after)

        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        self._progress.hide()
        layout.addWidget(self._progress)

        self._status_lbl = QLabel("")
        layout.addWidget(self._status_lbl)

        btn_row = QHBoxLayout()
        self._btn_export = QPushButton("Export")
        self._btn_export.setObjectName("primary")
        self._btn_export.setIcon(get_asset_icon("Export.svg"))
        self._btn_export.setDefault(True)
        self._btn_export.setToolTip(
            "Generate Word documents from the captured evidence\n"
            "Split: one file per test case\n"
            "Combined: all cases in one file\n"
            "Hybrid: both formats packaged as a ZIP"
        )
        self._btn_export.clicked.connect(self._start_export)
        btn_row.addWidget(self._btn_export)

        btn_close = QPushButton("Close")
        btn_close.setObjectName("ghost")
        btn_close.setToolTip("Close this dialog")
        btn_close.clicked.connect(self.reject)
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if folder:
            self._out_path.setText(folder)

    def _start_export(self) -> None:
        self._btn_export.setEnabled(False)
        self._progress.show()
        self._status_lbl.setText("Exporting…")
        mode = self._mode.currentText()
        export_root = self._out_path.text().strip()
        self._worker = _ExportWorker(self._run, mode, export_root)
        self._worker.finished.connect(self._on_done)
        self._worker.start()

    def _on_done(self, status: str, output_path: str) -> None:
        self._progress.hide()
        self._btn_export.setEnabled(True)
        if status == "done":
            self._status_lbl.setText(f"Export complete: {output_path}")
            if self._open_after.isChecked() and output_path:
                self._open_folder(output_path)
        else:
            self._status_lbl.setText("Export failed - check logs")

    def _open_folder(self, path: str) -> None:
        folder = str(Path(path).parent if Path(path).is_file() else Path(path))
        if sys.platform == "win32":
            subprocess.Popen(["explorer", folder])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])
