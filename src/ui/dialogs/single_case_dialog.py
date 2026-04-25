"""
Minimal data-entry flow for organizing a single captured screenshot.
"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QDialogButtonBox, QLabel,
)


class SingleCaseDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("One Test Case")
        self.setMinimumWidth(460)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        intro = QLabel(
            "Fill only the basics. Snapitty will create the run and attach the snap for you."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()

        self._jira_id = QLineEdit()
        self._jira_id.setPlaceholderText("Optional, e.g. JIRA-184")
        form.addRow("Jira / Ticket ID", self._jira_id)

        self._jira_name = QLineEdit()
        self._jira_name.setPlaceholderText("Optional summary")
        form.addRow("Ticket Title", self._jira_name)

        self._case_name = QLineEdit()
        self._case_name.setPlaceholderText("Required, e.g. Login happy path")
        form.addRow("Test Case Name", self._case_name)

        layout.addLayout(form)

        note = QLabel(
            "If you leave the Jira field blank, Snapitty will save this under an ad-hoc bucket."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_button = buttons.button(QDialogButtonBox.Ok)
        ok_button.setText("Save And Open Case")
        cancel_button = buttons.button(QDialogButtonBox.Cancel)
        cancel_button.setText("Cancel")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._case_name.setFocus()

    def get_values(self) -> dict:
        jira_id = self._jira_id.text().strip() or "ADHOC"
        return {
            "jira_id": jira_id,
            "jira_name": self._jira_name.text().strip(),
            "test_case_name": self._case_name.text().strip(),
        }
