"""
WF-07: Start Next Case dialog, shown after finishing a case.
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QFrame,
)
from PySide6.QtCore import Qt

from ...models import BatchCase
from ..icons import get_asset_icon


class NextBlockDialog(QDialog):
    def __init__(self, finished_case: BatchCase, next_case: BatchCase | None,
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("Case Complete")
        self.setMinimumWidth(480)
        self._choice = "next"
        self._build_ui(finished_case, next_case)

    def _build_ui(self, finished: BatchCase, next_case: BatchCase | None) -> None:
        layout = QVBoxLayout(self)

        # Finished case summary
        done_frame = QFrame()
        done_frame.setFrameShape(QFrame.StyledPanel)
        done_layout = QVBoxLayout(done_frame)
        done_layout.addWidget(QLabel(
            f"<b>Completed:</b> {finished.display_id} — {finished.test_case_name}"
        ))
        outcome_color = {
            "pass": "#3DD17F",
            "fail": "#F2556A",
            "skipped": "#F2B23C",
            "blocked": "#B58BFF",
        }
        color = outcome_color.get(finished.outcome, "#A7B3C7")
        done_layout.addWidget(QLabel(
            f"Outcome: <span style='color:{color};font-weight:bold'>"
            f"{finished.outcome.upper() if finished.outcome else 'Not set'}</span>"
        ))
        layout.addWidget(done_frame)

        # Next case preview
        if next_case:
            layout.addWidget(QLabel(
                f"<b>Next:</b> {next_case.display_id} — {next_case.test_case_name}"
            ))
        else:
            layout.addWidget(QLabel("<i>This was the last queued case.</i>"))

        self._auto_start = QCheckBox("Auto-start next case without this dialog")
        layout.addWidget(self._auto_start)

        # Action buttons
        btn_row = QHBoxLayout()
        if next_case:
            btn_next = QPushButton("Start Next Case")
            btn_next.setObjectName("primary")
            btn_next.setIcon(get_asset_icon("next-case.svg"))
            btn_next.setDefault(True)
            btn_next.setToolTip(
                f"Move to the next test case: {next_case.display_id} — {next_case.test_case_name}"
            )
            btn_next.clicked.connect(lambda: self._close("next"))
            btn_row.addWidget(btn_next)

        btn_return = QPushButton("Return to Current")
        btn_return.setIcon(get_asset_icon("previous-shot.svg"))
        btn_return.setToolTip("Go back to the current test case to add more evidence or correct the outcome")
        btn_return.clicked.connect(lambda: self._close("return"))
        btn_row.addWidget(btn_return)

        btn_finish = QPushButton("Finish Batch")
        btn_finish.setObjectName("success")
        btn_finish.setIcon(get_asset_icon("stop-finish-batch.svg"))
        btn_finish.setToolTip("Mark the entire batch run as complete and stop capturing")
        btn_finish.clicked.connect(lambda: self._close("finish"))
        btn_row.addWidget(btn_finish)

        btn_pause = QPushButton("Pause")
        btn_pause.setObjectName("ghost")
        btn_pause.setIcon(get_asset_icon("pause.svg"))
        btn_pause.setToolTip("Pause the batch — progress is saved and you can resume later from the tray")
        btn_pause.clicked.connect(lambda: self._close("pause"))
        btn_row.addWidget(btn_pause)

        layout.addLayout(btn_row)

    def _close(self, choice: str) -> None:
        self._choice = choice
        self.accept()

    def get_choice(self) -> str:
        return self._choice

    def should_auto_start(self) -> bool:
        return self._auto_start.isChecked()
