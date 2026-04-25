"""
Prompt shown after an inbox capture when no active case is selected.
Lets the user decide how the new screenshot should be organized.
"""
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QFrame


class CaptureRoutingDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._choice = "inbox"
        self.setWindowTitle("What Next?")
        self.setMinimumWidth(480)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        title = QLabel("<b>Your snap is saved.</b>")
        title.setWordWrap(True)
        layout.addWidget(title)

        help_text = QLabel(
            "Choose the simplest path for what you want to do next."
        )
        help_text.setWordWrap(True)
        layout.addWidget(help_text)

        quick_frame = QFrame()
        quick_frame.setFrameShape(QFrame.StyledPanel)
        quick_layout = QVBoxLayout(quick_frame)

        btn_single = QPushButton("Use This For One Test Case")
        btn_single.clicked.connect(lambda: self._accept_choice("single"))
        quick_layout.addWidget(btn_single)

        single_help = QLabel(
            "Best for a quick, one-off proof. You will enter only the test case name and optional Jira info."
        )
        single_help.setWordWrap(True)
        single_help.setObjectName("muted")
        quick_layout.addWidget(single_help)
        layout.addWidget(quick_frame)

        batch_frame = QFrame()
        batch_frame.setFrameShape(QFrame.StyledPanel)
        batch_layout = QVBoxLayout(batch_frame)

        btn_batch = QPushButton("Start A Whole Jira Run")
        btn_batch.clicked.connect(lambda: self._accept_choice("batch"))
        batch_layout.addWidget(btn_batch)

        batch_help = QLabel(
            "Best for formal QA execution. You will create a Jira run and optionally add multiple test cases."
        )
        batch_help.setWordWrap(True)
        batch_help.setObjectName("muted")
        batch_layout.addWidget(batch_help)
        layout.addWidget(batch_frame)

        btn_inbox = QPushButton("Save It And Decide Later")
        btn_inbox.clicked.connect(lambda: self._accept_choice("inbox"))
        layout.addWidget(btn_inbox)

        inbox_help = QLabel(
            "The snap will stay in the inbox for later organization."
        )
        inbox_help.setWordWrap(True)
        inbox_help.setObjectName("muted")
        layout.addWidget(inbox_help)

    def _accept_choice(self, choice: str) -> None:
        self._choice = choice
        self.accept()

    def get_choice(self) -> str:
        return self._choice
