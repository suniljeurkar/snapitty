"""
WF-02 + WF-03: New Batch Run wizard.
Page 1 — shared metadata.
Page 2 — test case queue builder.
"""
from PySide6.QtWidgets import (
    QDialog, QWizard, QWizardPage, QFormLayout, QLineEdit,
    QComboBox, QCheckBox, QLabel, QTableWidget, QTableWidgetItem,
    QHBoxLayout, QVBoxLayout, QPushButton, QHeaderView, QTextEdit,
    QFileDialog, QMessageBox, QDialogButtonBox,
)
from PySide6.QtCore import Qt

from ...storage import repositories as repo
from ..icons import get_asset_icon
from ...services.import_service import parse_csv_file, parse_csv_text


def _set_combo_text(combo: QComboBox, value: str) -> None:
    if value:
        combo.setCurrentText(value)


class BatchWizard(QWizard):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("New Batch Run")
        self.setMinimumSize(720, 520)
        self.addPage(MetadataPage())
        self.addPage(QueueBuilderPage())

    def get_metadata(self) -> dict:
        return self.page(0).get_values()

    def get_cases(self) -> list[dict]:
        return self.page(1).get_cases()


class MetadataPage(QWizardPage):
    def __init__(self):
        super().__init__()
        self.setTitle("Step 1 — Batch Details")
        self.setSubTitle("Enter shared metadata for this test run. These values apply to all test cases.")

        form = QFormLayout(self)

        self._jira_id = QLineEdit()
        self._jira_id.setPlaceholderText("e.g. JIRA-184")
        form.addRow("Jira ID *", self._jira_id)

        self._jira_name = QLineEdit()
        self._jira_name.setPlaceholderText("e.g. User Login Regression")
        self._jira_name.setText(repo.get_setting("default_jira_name", ""))
        form.addRow("Jira Title", self._jira_name)

        self._build = QLineEdit()
        self._build.setText(repo.get_setting("default_build_number", ""))
        form.addRow("Build Number", self._build)

        self._release = QLineEdit()
        self._release.setText(repo.get_setting("default_release_sprint", ""))
        form.addRow("Release / Sprint", self._release)

        self._env = QComboBox()
        self._env.setEditable(True)
        self._env.addItems(repo.list_lookups("environment") or ["UAT", "Staging", "Prod"])
        _set_combo_text(self._env, repo.get_setting("default_environment", ""))
        form.addRow("Environment", self._env)

        self._facility = QComboBox()
        self._facility.setEditable(True)
        self._facility.addItems(repo.list_lookups("facility") or [])
        _set_combo_text(self._facility, repo.get_setting("default_facility", ""))
        form.addRow("Facility / Store", self._facility)

        self._module = QComboBox()
        self._module.setEditable(True)
        self._module.addItems(repo.list_lookups("module") or [])
        _set_combo_text(self._module, repo.get_setting("default_app_module", ""))
        form.addRow("Module / Feature", self._module)

        self._tester = QLineEdit()
        self._tester.setText(repo.get_setting("last_tester", ""))
        form.addRow("Tester Name", self._tester)

        self._export_mode = QComboBox()
        self._export_mode.addItems(["split", "combined", "hybrid"])
        export_default = repo.get_setting("default_export_mode", "")
        if export_default in {"split", "combined", "hybrid"}:
            self._export_mode.setCurrentText(export_default)
        form.addRow("Export Mode", self._export_mode)

        self._remember = QCheckBox("Remember these values as defaults")
        form.addRow("", self._remember)

        self.registerField("jira_id*", self._jira_id)

    def get_values(self) -> dict:
        values = {
            "jira_id": self._jira_id.text().strip(),
            "jira_name": self._jira_name.text().strip(),
            "build_number": self._build.text().strip(),
            "release_sprint": self._release.text().strip(),
            "environment": self._env.currentText().strip(),
            "facility": self._facility.currentText().strip(),
            "app_module": self._module.currentText().strip(),
            "tester_name": self._tester.text().strip(),
            "export_mode": self._export_mode.currentText(),
        }
        if self._remember.isChecked():
            repo.set_setting("default_jira_name", values["jira_name"])
            repo.set_setting("default_build_number", values["build_number"])
            repo.set_setting("default_release_sprint", values["release_sprint"])
            repo.set_setting("default_environment", values["environment"])
            repo.set_setting("default_facility", values["facility"])
            repo.set_setting("default_app_module", values["app_module"])
            repo.set_setting("last_tester", values["tester_name"])
            repo.set_setting("default_export_mode", values["export_mode"])
        return values


class QueueBuilderPage(QWizardPage):
    _COLUMNS = ["Order", "Case ID", "Case Name", "Priority", "Group", "Expected Result", "Tags"]

    def __init__(self):
        super().__init__()
        self.setTitle("Step 2 — Test Case Queue")
        self.setSubTitle(
            "Add test cases manually or paste rows from Excel / CSV (tab-separated)."
        )
        layout = QVBoxLayout(self)

        # Toolbar
        toolbar = QHBoxLayout()
        btn_add = QPushButton("Add Row")
        btn_add.setIcon(get_asset_icon("new-batch-add-row.svg"))
        btn_add.setObjectName("primary")
        btn_add.setToolTip("Add a blank test case row to the queue")
        btn_add.clicked.connect(self._add_row)
        toolbar.addWidget(btn_add)

        btn_del = QPushButton("Remove Selected")
        btn_del.setIcon(get_asset_icon("delete-close-row.svg"))
        btn_del.setObjectName("danger")
        btn_del.setToolTip("Delete the currently selected row(s) from the queue")
        btn_del.clicked.connect(self._remove_row)
        toolbar.addWidget(btn_del)

        btn_paste = QPushButton("Paste from Clipboard")
        btn_paste.setIcon(get_asset_icon("paste.svg"))
        btn_paste.setToolTip(
            "Paste tab-separated rows from Excel or a copied spreadsheet\n"
            "Columns: Case ID, Case Name, Priority, Group, Expected Result, Tags"
        )
        btn_paste.clicked.connect(self._paste_rows)
        toolbar.addWidget(btn_paste)

        btn_renumber = QPushButton("Renumber")
        btn_renumber.setToolTip("Reset the Order column to sequential numbers (1, 2, 3…)")
        btn_renumber.clicked.connect(self._renumber)
        toolbar.addWidget(btn_renumber)

        btn_import = QPushButton("Import CSV...")
        btn_import.setIcon(get_asset_icon("import-csv.svg"))
        btn_import.setToolTip("Import test cases from a CSV file (snapitty template or any spreadsheet export)")
        btn_import.clicked.connect(self._import_csv)
        toolbar.addWidget(btn_import)

        toolbar.addStretch()
        layout.addLayout(toolbar)

        # Table
        self._table = QTableWidget(0, len(self._COLUMNS))
        self._table.setHorizontalHeaderLabels(self._COLUMNS)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        layout.addWidget(self._table)

    def _add_row(self) -> None:
        row = self._table.rowCount()
        self._table.insertRow(row)
        self._table.setItem(row, 0, QTableWidgetItem(str(row + 1)))

    def _remove_row(self) -> None:
        rows = {idx.row() for idx in self._table.selectedIndexes()}
        for row in sorted(rows, reverse=True):
            self._table.removeRow(row)
        self._renumber()

    def _paste_rows(self) -> None:
        from PySide6.QtWidgets import QApplication
        text = QApplication.clipboard().text()
        for line in text.strip().splitlines():
            parts = line.split("\t")
            row = self._table.rowCount()
            self._table.insertRow(row)
            for col, val in enumerate(parts[: len(self._COLUMNS) - 1], start=1):
                self._table.setItem(row, col, QTableWidgetItem(val.strip()))
        self._renumber()

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Test Cases from CSV",
            "", "CSV / TSV files (*.csv *.tsv *.txt);;All files (*)",
        )
        if not path:
            return
        try:
            cases = parse_csv_file(path, include_disabled=False)
        except Exception as exc:
            QMessageBox.warning(self, "Import Failed", str(exc))
            return
        if not cases:
            QMessageBox.information(self, "Nothing Imported",
                                    "No enabled test cases found in the file.")
            return
        self._load_cases_into_table(cases)
        QMessageBox.information(self, "Import Complete",
                                f"{len(cases)} test case(s) imported.")

    def _load_cases_into_table(self, cases: list[dict]) -> None:
        self._table.setRowCount(0)
        col_map = {
            0: "execution_order",
            1: "test_case_id",
            2: "test_case_name",
            3: "priority",
            4: "case_group",
            5: "expected_result",
            6: "tags",
        }
        for case in cases:
            row = self._table.rowCount()
            self._table.insertRow(row)
            for col, field in col_map.items():
                val = str(case.get(field, "") or "")
                self._table.setItem(row, col, QTableWidgetItem(val))

    def _renumber(self) -> None:
        for row in range(self._table.rowCount()):
            self._table.setItem(row, 0, QTableWidgetItem(str(row + 1)))

    def get_cases(self) -> list[dict]:
        cases = []
        for row in range(self._table.rowCount()):
            def cell(col: int) -> str:
                item = self._table.item(row, col)
                return item.text().strip() if item else ""

            try:
                order = int(cell(0) or row + 1)
            except ValueError:
                order = row + 1
            case_id = cell(1) or f"CASE-{order:03d}"
            cases.append({
                "execution_order": order,
                "test_case_id": case_id,
                "test_case_name": cell(2),
                "priority": cell(3),
                "case_group": cell(4),
                "expected_result": cell(5),
                "tags": cell(6),
            })
        return [c for c in cases if c["test_case_name"]]


class AddCasesDialog(QDialog):
    """Add more test cases to an already-active batch run."""

    def __init__(self, current_case_count: int = 0, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Test Cases")
        self.setMinimumSize(760, 500)
        self._offset = current_case_count

        layout = QVBoxLayout(self)

        info = QLabel(
            f"New cases will be appended after the existing {current_case_count} case(s)."
            if current_case_count else "Add test cases to the current batch run."
        )
        info.setObjectName("muted")
        layout.addWidget(info)

        self._queue = QueueBuilderPage()
        layout.addWidget(self._queue)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Add Cases")
        buttons.button(QDialogButtonBox.Ok).setObjectName("primary")
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        if not self._queue.get_cases():
            QMessageBox.warning(self, "No Cases", "Add at least one test case before proceeding.")
            return
        self.accept()

    def get_cases(self) -> list[dict]:
        cases = self._queue.get_cases()
        for i, case in enumerate(cases):
            case["execution_order"] = self._offset + i + 1
        return cases
