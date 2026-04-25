"""
WF-09: Settings dialog — capture, naming, hotkeys, startup.
"""
import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog, QTabWidget, QWidget, QFormLayout, QVBoxLayout, QHBoxLayout,
    QComboBox, QCheckBox, QLineEdit, QLabel, QDialogButtonBox,
    QSpinBox, QSlider, QPushButton, QFileDialog,
)
from PySide6.QtCore import Qt

from ...storage import repositories as repo
from ...utils.platform_compat import IS_WINDOWS, set_startup_on_login
from ...utils.paths import default_captures_root, default_exports_root


def _safe_int(value: str, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _startup_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    script = Path(sys.argv[0]).resolve()
    return f'"{sys.executable}" "{script}"'


def _resolution_label(value: str) -> str:
    normalized = (value or "").strip().lower().replace("×", "x").replace("Ã—", "x")
    mapping = {
        "1920x1080": "1920x1080",
        "1600x900": "1600x900",
        "1280x720": "1280x720",
    }
    return mapping.get(normalized, "Original")


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumSize(520, 400)
        self._build_ui()
        self._load_settings()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._capture_tab(), "Capture")
        tabs.addTab(self._naming_tab(), "Naming")
        tabs.addTab(self._storage_tab(), "Storage")
        tabs.addTab(self._appearance_tab(), "Appearance")
        tabs.addTab(self._hotkeys_tab(), "Hotkeys")
        tabs.addTab(self._updates_tab(), "Updates")
        tabs.addTab(self._startup_tab(), "Startup")
        layout.addWidget(tabs)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save_and_close)
        buttons.rejected.connect(self.reject)
        if save_btn := buttons.button(QDialogButtonBox.Save):
            save_btn.setObjectName("primary")
        layout.addWidget(buttons)

    # ------------------------------------------------------------------
    # Tabs
    # ------------------------------------------------------------------

    def _capture_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self._title_mode = QComboBox()
        self._title_mode.addItems(["After capture", "Before capture", "No prompt"])
        form.addRow("Title Prompt", self._title_mode)

        self._capture_delay = QSpinBox()
        self._capture_delay.setRange(0, 5)
        self._capture_delay.setSuffix("s delay")
        form.addRow("Capture Delay", self._capture_delay)

        self._monitor_idx = QSpinBox()
        self._monitor_idx.setRange(1, 8)
        form.addRow("Monitor (1=primary)", self._monitor_idx)

        self._capture_mode = QComboBox()
        self._capture_mode.addItems(["Full Screen", "Active Window"])
        self._capture_mode.setToolTip(
            "Active Window: captures only the focused application window.\n"
            "Requires xdotool on Linux; uses Win32 on Windows."
        )
        form.addRow("Capture Mode", self._capture_mode)

        self._hide_on_capture = QCheckBox("Hide workspace window during capture")
        self._hide_on_capture.setToolTip(
            "Automatically hides the Snapitty workspace before taking a screenshot\n"
            "to prevent it from appearing in the captured image."
        )
        form.addRow("Auto-hide", self._hide_on_capture)

        self._hide_delay = QSpinBox()
        self._hide_delay.setRange(0, 1000)
        self._hide_delay.setSingleStep(50)
        self._hide_delay.setSuffix(" ms")
        self._hide_delay.setToolTip(
            "Milliseconds to wait after hiding the workspace before taking the screenshot.\n"
            "Increase if the window is still visible in captures (default: 300)."
        )
        form.addRow("Hide Delay", self._hide_delay)

        self._annotate_on_capture = QCheckBox("Open annotation editor after each capture")
        form.addRow("Annotate", self._annotate_on_capture)

        # --- Image Quality section ---
        form.addRow(QLabel(""))
        form.addRow(QLabel("<b>Image Quality</b>"))

        self._image_format = QComboBox()
        self._image_format.addItems(["PNG (lossless)", "JPEG (smaller, lossy)"])
        self._image_format.setToolTip(
            "PNG: lossless, larger files.\n"
            "JPEG: lossy compression, significantly smaller — good for most QA evidence."
        )
        self._image_format.currentIndexChanged.connect(self._toggle_quality_slider)
        form.addRow("Image Format", self._image_format)

        quality_row = QHBoxLayout()
        self._quality_slider = QSlider(Qt.Horizontal)
        self._quality_slider.setRange(50, 95)
        self._quality_slider.setTickInterval(5)
        self._quality_slider.setTickPosition(QSlider.TicksBelow)
        self._quality_lbl = QLabel("82%")
        self._quality_slider.valueChanged.connect(
            lambda v: self._quality_lbl.setText(f"{v}%")
        )
        quality_row.addWidget(self._quality_slider)
        quality_row.addWidget(self._quality_lbl)
        self._quality_widget = QWidget()
        self._quality_widget.setLayout(quality_row)
        self._quality_widget.setToolTip(
            "JPEG compression quality: higher = better looking, larger file.\n"
            "82% is a good balance between quality and size."
        )
        form.addRow("JPEG Quality", self._quality_widget)

        self._max_resolution = QComboBox()
        self._max_resolution.addItems(["Original", "1920x1080", "1600x900", "1280x720"])
        self._max_resolution.setToolTip(
            "Downscale captured images to this maximum resolution.\n"
            "Original keeps the full screen resolution."
        )
        form.addRow("Max Resolution", self._max_resolution)

        return w

    def _toggle_quality_slider(self, index: int) -> None:
        self._quality_widget.setVisible(index == 1)  # visible only for JPEG

    def _naming_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self._split_fmt = QLineEdit()
        self._split_fmt.setPlaceholderText("{jira_id}_{case_id}_{short_title}")
        form.addRow("Split filename", self._split_fmt)

        self._combined_fmt = QLineEdit()
        self._combined_fmt.setPlaceholderText("{jira_id}_{jira_short_name}")
        form.addRow("Combined filename", self._combined_fmt)

        return w

    def _storage_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        capture_row = QHBoxLayout()
        self._output_root = QLineEdit()
        self._output_root.setPlaceholderText(str(default_captures_root()))
        capture_row.addWidget(self._output_root)
        btn_capture = QPushButton("Browse...")
        btn_capture.clicked.connect(lambda: self._browse_folder(self._output_root))
        capture_row.addWidget(btn_capture)
        form.addRow("Capture Folder", capture_row)

        export_row = QHBoxLayout()
        self._export_root = QLineEdit()
        self._export_root.setPlaceholderText(str(default_exports_root()))
        export_row.addWidget(self._export_root)
        btn_export = QPushButton("Browse...")
        btn_export.clicked.connect(lambda: self._browse_folder(self._export_root))
        export_row.addWidget(btn_export)
        form.addRow("Export Folder", export_row)

        form.addRow(QLabel(""))
        form.addRow(QLabel("<b>Data Retention</b>"))

        self._purge_enabled = QCheckBox("Automatically purge completed runs")
        self._purge_enabled.toggled.connect(lambda _checked: self._toggle_purge_controls(self._purge_never.isChecked()))
        form.addRow("Auto Purge", self._purge_enabled)

        self._purge_days = QSpinBox()
        self._purge_days.setRange(1, 3650)
        self._purge_days.setSuffix(" days")
        form.addRow("Keep Data For", self._purge_days)

        self._purge_never = QCheckBox("Never purge capture data")
        self._purge_never.toggled.connect(self._toggle_purge_controls)
        form.addRow("", self._purge_never)

        note = QLabel("Default retention is 60 days. Exported documents use the export folder above.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        form.addRow("", note)

        return w

    def _hotkeys_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self._override_prtsc = QCheckBox("Override Print Screen key")
        if not IS_WINDOWS:
            self._override_prtsc.setEnabled(False)
            self._override_prtsc.setToolTip("Win32 only")
        form.addRow("Capture", self._override_prtsc)

        self._hotkey_status = QLabel("Hotkey status: unknown")
        form.addRow("", self._hotkey_status)

        return w

    def _appearance_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self._theme = QComboBox()
        self._theme.addItems(["Snapitty Dark", "System"])
        self._theme.setToolTip(
            "Snapitty Dark is the default. System uses your Windows/app theme where possible."
        )
        form.addRow("Theme", self._theme)

        form.addRow(QLabel(""))
        form.addRow(QLabel("<b>Display</b>"))

        self._show_capture_times_app = QCheckBox("Show capture times in the application")
        form.addRow("Capture Times", self._show_capture_times_app)

        self._show_capture_times_export = QCheckBox("Include capture times in exported documents")
        form.addRow("Export Times", self._show_capture_times_export)

        note = QLabel("Some capture/editor controls keep Snapitty styling for contrast and consistency.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        form.addRow("", note)
        return w

    def _browse_folder(self, target: QLineEdit) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Folder", target.text().strip())
        if folder:
            target.setText(folder)

    def _toggle_purge_controls(self, never: bool) -> None:
        self._purge_enabled.setEnabled(not never)
        self._purge_days.setEnabled(not never and self._purge_enabled.isChecked())

    def _updates_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self._ota_update_url = QLineEdit()
        self._ota_update_url.setPlaceholderText("https://updates.example.com/snapitty.json")
        self._ota_update_url.setToolTip(
            "Update manifest endpoint used by Snapitty update checks."
        )
        form.addRow("OTA Update URL", self._ota_update_url)

        note = QLabel(
            "Leave blank to use the bundled update channel."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        form.addRow("", note)

        return w

    def _startup_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)

        self._launch_on_login = QCheckBox("Launch on login")
        if not IS_WINDOWS:
            self._launch_on_login.setEnabled(False)
            self._launch_on_login.setToolTip("Win32 only — configure startup manually on this platform")
        form.addRow("Startup", self._launch_on_login)

        self._start_minimized = QCheckBox("Start minimized to tray")
        form.addRow("", self._start_minimized)

        self._restore_last = QCheckBox("Restore last active batch on startup")
        form.addRow("", self._restore_last)

        self._show_tour = QCheckBox("Show welcome tour on startup")
        form.addRow("", self._show_tour)

        return w

    # ------------------------------------------------------------------
    # Load / Save
    # ------------------------------------------------------------------

    def _load_settings(self) -> None:
        g = repo.get_setting
        self._title_mode.setCurrentText(g("title_mode", "After capture"))
        self._capture_delay.setValue(_safe_int(g("capture_delay", "0"), 0))
        self._monitor_idx.setValue(_safe_int(g("monitor_index", "1"), 1))
        self._split_fmt.setText(g("naming_split", ""))
        self._combined_fmt.setText(g("naming_combined", ""))
        self._output_root.setText(g("output_root", ""))
        self._export_root.setText(g("export_root", ""))
        mode_map = {"active_window": "Active Window"}
        self._capture_mode.setCurrentText(
            mode_map.get(g("capture_mode", "full_screen"), "Full Screen")
        )
        self._hide_on_capture.setChecked(g("hide_on_capture", "true") == "true")
        self._hide_delay.setValue(_safe_int(g("hide_delay_ms", "300"), 300))
        self._annotate_on_capture.setChecked(g("annotate_on_capture", "false") == "true")
        fmt_map = {"jpeg": "JPEG (smaller, lossy)"}
        self._image_format.setCurrentText(
            fmt_map.get(g("image_format", "png"), "PNG (lossless)")
        )
        self._quality_slider.setValue(_safe_int(g("image_quality", "82"), 82))
        self._quality_lbl.setText(f"{self._quality_slider.value()}%")
        self._toggle_quality_slider(self._image_format.currentIndex())
        self._max_resolution.setCurrentText(_resolution_label(g("image_max_resolution", "Original")))
        self._override_prtsc.setChecked(g("override_prtsc", "true") == "true")
        self._launch_on_login.setChecked(g("launch_on_login", "false") == "true")
        self._start_minimized.setChecked(g("start_minimized", "true") == "true")
        self._restore_last.setChecked(g("restore_last", "true") == "true")
        self._show_tour.setChecked(g("show_welcome_tour", "true") == "true")
        self._ota_update_url.setText(g("ota_update_url", ""))
        theme_map = {"system": "System"}
        self._theme.setCurrentText(theme_map.get(g("theme", "snapitty_dark"), "Snapitty Dark"))
        self._show_capture_times_app.setChecked(g("show_capture_times_app", "false") == "true")
        self._show_capture_times_export.setChecked(g("show_capture_times_export", "false") == "true")
        self._purge_days.setValue(_safe_int(g("purge_days", "60"), 60))
        self._purge_enabled.setChecked(g("purge_enabled", "true") == "true")
        self._purge_never.setChecked(g("purge_enabled", "true") == "never")
        self._toggle_purge_controls(self._purge_never.isChecked())

    def _save_and_close(self) -> None:
        s = repo.set_setting
        s("title_mode", self._title_mode.currentText())
        s("capture_delay", str(self._capture_delay.value()))
        s("monitor_index", str(self._monitor_idx.value()))
        s("naming_split", self._split_fmt.text().strip())
        s("naming_combined", self._combined_fmt.text().strip())
        s("output_root", self._output_root.text().strip())
        s("export_root", self._export_root.text().strip())
        mode_val = "active_window" if self._capture_mode.currentText() == "Active Window" else "full_screen"
        s("capture_mode", mode_val)
        s("hide_on_capture", "true" if self._hide_on_capture.isChecked() else "false")
        s("hide_delay_ms", str(self._hide_delay.value()))
        s("annotate_on_capture", "true" if self._annotate_on_capture.isChecked() else "false")
        fmt_val = "jpeg" if "JPEG" in self._image_format.currentText() else "png"
        s("image_format", fmt_val)
        s("image_quality", str(self._quality_slider.value()))
        s("image_max_resolution", self._max_resolution.currentText())
        s("override_prtsc", "true" if self._override_prtsc.isChecked() else "false")
        s("launch_on_login", "true" if self._launch_on_login.isChecked() else "false")
        if IS_WINDOWS:
            set_startup_on_login(
                "Snapitty",
                _startup_command(),
                self._launch_on_login.isChecked(),
            )
        s("start_minimized", "true" if self._start_minimized.isChecked() else "false")
        s("restore_last", "true" if self._restore_last.isChecked() else "false")
        s("show_welcome_tour", "true" if self._show_tour.isChecked() else "false")
        s("ota_update_url", self._ota_update_url.text().strip())
        s("theme", "system" if self._theme.currentText() == "System" else "snapitty_dark")
        s("show_capture_times_app", "true" if self._show_capture_times_app.isChecked() else "false")
        s("show_capture_times_export", "true" if self._show_capture_times_export.isChecked() else "false")
        if self._purge_never.isChecked():
            s("purge_enabled", "never")
        else:
            s("purge_enabled", "true" if self._purge_enabled.isChecked() else "false")
        s("purge_days", str(self._purge_days.value()))
        self.accept()
