"""
Startup tour for first-time or occasional users.
Explains the next steps and can launch the New Batch wizard directly.
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton, QDialogButtonBox,
    QCheckBox, QFrame,
)


class WelcomeTourDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._start_now = False
        self.setWindowTitle("Welcome to Snapitty")
        self.setMinimumWidth(560)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        title = QLabel("<b>Snapitty quick tour</b>")
        title.setStyleSheet("font-size: 18px;")
        layout.addWidget(title)

        intro = QLabel(
            "Use Snapitty to capture QA evidence step by step. "
            "The usual flow is short and repeatable."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        steps = QFrame()
        steps.setFrameShape(QFrame.StyledPanel)
        steps_layout = QVBoxLayout(steps)
        for text in [
            "1. Click New Batch Run and enter the Jira ticket, build, and environment.",
            "2. Add one or more test cases to the queue.",
            "3. Select a test case from the left panel.",
            "4. Click Capture for each proof screenshot you need.",
            "5. Mark the case as Pass, Fail, or Skip, then continue to the next block.",
            "6. When finished, export the evidence pack as DOCX.",
        ]:
            label = QLabel(text)
            label.setWordWrap(True)
            steps_layout.addWidget(label)
        layout.addWidget(steps)

        note = QLabel(
            "Tip: if no case is selected, capture will not run. "
            "Start by choosing a case in the left list."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)

        self._show_on_startup = QCheckBox("Show this tour when Snapitty starts")
        self._show_on_startup.setChecked(True)
        layout.addWidget(self._show_on_startup)

        buttons = QDialogButtonBox()
        self._btn_start = QPushButton("Start New Batch")
        self._btn_start.clicked.connect(self._accept_start)
        buttons.addButton(self._btn_start, QDialogButtonBox.AcceptRole)

        self._btn_close = QPushButton("Close")
        self._btn_close.clicked.connect(self.accept)
        buttons.addButton(self._btn_close, QDialogButtonBox.RejectRole)
        layout.addWidget(buttons)

    def _accept_start(self) -> None:
        self._start_now = True
        self.accept()

    def start_new_batch(self) -> bool:
        return self._start_now

    def show_on_startup(self) -> bool:
        return self._show_on_startup.isChecked()
