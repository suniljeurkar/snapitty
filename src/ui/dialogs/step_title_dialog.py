"""
WF-06: Quick step title editor — shown before or after capture.
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QTextEdit,
    QPushButton, QLabel, QDialogButtonBox, QCheckBox,
)
from PySide6.QtCore import Qt


class StepTitleDialog(QDialog):
    def __init__(self, step_number: int, suggestions: list[str] | None = None,
                 title: str = "", note: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Step {step_number:03d} — Enter Title")
        self.setMinimumWidth(440)
        self._build_ui(step_number, suggestions or [], title, note)

    def _build_ui(self, step_number: int, suggestions: list[str], title: str, note: str) -> None:
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(f"<b>Step {step_number:03d}</b> — Enter a title for this snap:"))

        self._title = QLineEdit()
        self._title.setPlaceholderText("e.g. Login page loaded, Error on wrong PIN …")
        self._title.setText(title)
        layout.addWidget(self._title)

        if suggestions:
            layout.addWidget(QLabel("Quick suggestions:"))
            chip_row = QHBoxLayout()
            for s in suggestions[:5]:
                btn = QPushButton(s)
                btn.setFlat(True)
                btn.setStyleSheet("border: 1px solid #ccc; border-radius: 4px; padding: 2px 8px;")
                btn.clicked.connect(lambda checked, v=s: self._title.setText(v))
                chip_row.addWidget(btn)
            chip_row.addStretch()
            layout.addLayout(chip_row)

        layout.addWidget(QLabel("Optional note:"))
        self._note = QTextEdit()
        self._note.setFixedHeight(60)
        self._note.setPlainText(note)
        layout.addWidget(self._note)

        self._skip_next = QCheckBox("Skip title prompt for subsequent steps")
        layout.addWidget(self._skip_next)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._title.setFocus()

    def get_title(self) -> str:
        return self._title.text().strip()

    def get_note(self) -> str:
        return self._note.toPlainText().strip()

    def skip_future_prompts(self) -> bool:
        return self._skip_next.isChecked()

    # Legacy compatibility — called by some app.py versions
    def start_new_batch(self) -> bool:
        return False

    def show_on_startup(self) -> bool:
        return False
