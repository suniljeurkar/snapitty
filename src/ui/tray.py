"""
System tray icon and context menu.
Signals decouple tray actions from the main window.
"""
from PySide6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PySide6.QtGui import QIcon, QAction
from PySide6.QtCore import Signal, QObject

from .icons import get_app_icon


class TrayController(QObject):
    sig_new_batch = Signal()
    sig_resume = Signal()
    sig_open_workspace = Signal()
    sig_settings = Signal()
    sig_open_output = Signal()
    sig_quit = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tray = QSystemTrayIcon(parent)
        self._tray.setIcon(get_app_icon())
        self._tray.setToolTip("Snapitty — QA Evidence Capture")
        self._build_menu()
        self._tray.activated.connect(self._on_activated)

    def _build_menu(self) -> None:
        menu = QMenu()

        self._act_new = QAction("New Batch Run", menu)
        self._act_new.triggered.connect(self.sig_new_batch)
        menu.addAction(self._act_new)

        self._act_resume = QAction("Resume Active Run", menu)
        self._act_resume.triggered.connect(self.sig_resume)
        self._act_resume.setEnabled(False)
        menu.addAction(self._act_resume)

        menu.addSeparator()

        self._act_workspace = QAction("Open Workspace", menu)
        self._act_workspace.triggered.connect(self.sig_open_workspace)
        menu.addAction(self._act_workspace)

        self._act_output = QAction("Open Output Folder", menu)
        self._act_output.triggered.connect(self.sig_open_output)
        menu.addAction(self._act_output)

        menu.addSeparator()

        self._act_settings = QAction("Settings", menu)
        self._act_settings.triggered.connect(self.sig_settings)
        menu.addAction(self._act_settings)

        menu.addSeparator()

        act_exit = QAction("Exit", menu)
        act_exit.triggered.connect(self.sig_quit)
        menu.addAction(act_exit)

        self._tray.setContextMenu(menu)

    def show(self) -> None:
        self._tray.show()

    def set_resume_available(self, available: bool) -> None:
        self._act_resume.setEnabled(available)

    def set_status(self, text: str) -> None:
        self._tray.setToolTip(f"Snapitty — {text}")

    def notify(self, title: str, message: str) -> None:
        self._tray.showMessage(title, message, QSystemTrayIcon.Information, 3000)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.DoubleClick:
            self.sig_open_workspace.emit()
