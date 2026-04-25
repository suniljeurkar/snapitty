"""
Snapitty — application entrypoint and main controller.
Wires tray, floating widget, main window, and services together.
"""
import atexit
import logging
from logging.handlers import RotatingFileHandler
import sys
import os
import time
from pathlib import Path
import ctypes
from contextlib import contextmanager
import faulthandler

from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import Qt, QTimer, QAbstractNativeEventFilter

from .storage.db import init_db
from .storage import repositories as repo
from .services import session_service as session
from .services import hotkey_service as hotkeys
from .ui.tray import TrayController
from .ui.floating_widget import FloatingWidget
from .ui.main_window import MainWindow
from .ui.icons import get_app_icon
from .ui.dialogs.batch_wizard import BatchWizard, AddCasesDialog
from .ui.dialogs.step_title_dialog import StepTitleDialog
from .ui.dialogs.next_block_dialog import NextBlockDialog
from .ui.dialogs.export_center import ExportCenterDialog
from .ui.dialogs.settings_dialog import SettingsDialog
from .ui.dialogs.welcome_tour_dialog import WelcomeTourDialog
from .ui.dialogs.capture_routing_dialog import CaptureRoutingDialog
from .ui.dialogs.single_case_dialog import SingleCaseDialog
from .ui.dialogs.crop_selector_dialog import CropSelectorDialog
from .ui.dialogs.annotation_dialog import AnnotationDialog
from .ui.dialogs.screenshot_viewer import ScreenshotViewerDialog
from .ui.dialogs.run_library_dialog import RunLibraryDialog

log = logging.getLogger(__name__)
_FAULT_LOG_HANDLE = None

# Ensure single instance
_LOCK_PATH = Path(os.environ.get("TEMP", "/tmp")) / "snapitty.lock"
_LOCK_HANDLE = None


def _acquire_single_instance_lock() -> bool:
    global _LOCK_HANDLE
    _LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    handle = _LOCK_PATH.open("a+")
    try:
        if handle.tell() == 0 and handle.seek(0, os.SEEK_END) == 0:
            handle.write("0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return False

    handle.seek(0)
    handle.truncate()
    handle.write(str(os.getpid()))
    handle.flush()
    _LOCK_HANDLE = handle
    return True


def _release_single_instance_lock() -> None:
    global _LOCK_HANDLE
    if not _LOCK_HANDLE:
        return
    try:
        _LOCK_HANDLE.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(_LOCK_HANDLE.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(_LOCK_HANDLE, fcntl.LOCK_UN)
    except OSError:
        pass
    finally:
        _LOCK_HANDLE.close()
        _LOCK_HANDLE = None


def _setup_logging() -> None:
    global _FAULT_LOG_HANDLE
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Snapitty"
    else:
        base = Path.home() / ".local" / "share" / "Snapitty"
    log_dir = base / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s"
    )
    file_handler = RotatingFileHandler(
        log_dir / "snapitty.log",
        maxBytes=1_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    _FAULT_LOG_HANDLE = (log_dir / "snapitty_crash.log").open("a", encoding="utf-8")
    faulthandler.enable(file=_FAULT_LOG_HANDLE)

    def _log_unhandled(exc_type, exc, tb):
        logging.getLogger(__name__).critical(
            "Unhandled exception",
            exc_info=(exc_type, exc, tb),
        )
        # Flush immediately so the log is on disk before any further crash
        for h in logging.getLogger().handlers:
            try:
                h.flush()
            except Exception:
                pass
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _log_unhandled

    # Ensure log buffers are flushed on clean exit too
    atexit.register(logging.shutdown)

    logging.getLogger(__name__).info("Logging initialized at %s", log_dir)


def _safe_int(value: str, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _setting_id_set(key: str) -> set[str]:
    raw = repo.get_setting(key, "")
    return {part.strip() for part in raw.split(",") if part.strip()}


def _store_setting_id_set(key: str, values: set[str]) -> None:
    repo.set_setting(key, ",".join(sorted(values)))


def _apply_retention_policy() -> None:
    setting = repo.get_setting("purge_enabled", "true")
    if setting in {"false", "never"}:
        log.info("Capture data auto purge is disabled")
        return
    days = _safe_int(repo.get_setting("purge_days", "60"), 60)
    try:
        purged = session.purge_old_completed_runs(days)
        if purged:
            log.info("Retention policy removed %d old run(s)", purged)
    except Exception as exc:
        log.warning("Retention policy failed: %s", exc, exc_info=True)


def _apply_theme(app: QApplication) -> None:
    theme_name = "theme_system.qss" if repo.get_setting("theme", "snapitty_dark") == "system" else "theme.qss"
    theme = Path(__file__).parent / "ui" / theme_name
    if theme.exists():
        app.setStyleSheet(theme.read_text(encoding="utf-8"))


class _HotkeyNativeEventFilter(QAbstractNativeEventFilter):
    WM_HOTKEY = 0x0312

    class MSG(ctypes.Structure):
        _fields_ = [
            ("hwnd", ctypes.c_void_p),
            ("message", ctypes.c_uint),
            ("wParam", ctypes.c_size_t),
            ("lParam", ctypes.c_ssize_t),
            ("time", ctypes.c_uint),
            ("pt_x", ctypes.c_long),
            ("pt_y", ctypes.c_long),
        ]

    def nativeEventFilter(self, event_type, message):
        if event_type != b"windows_generic_MSG":
            return False, 0
        try:
            msg = self.MSG.from_address(int(message))
        except Exception:
            return False, 0
        if msg.message == self.WM_HOTKEY:
            hotkeys.dispatch(int(msg.wParam))
            return True, 0
        return False, 0


class SnapittyApp:
    def __init__(self, qt_app: QApplication):
        self._qt = qt_app
        self._hotkey_filter = None
        self._active_run = None
        self._active_case = None
        self._title_mode = "after"       # before | after | none
        self._auto_next = False
        self._window_was_visible_for_capture = False
        self._window_was_minimized_for_capture = False
        self._float_modal_hide_depth = 0
        self._float_was_visible_for_modal = False
        # Tab state: tracks active case per open tab and cached jira_id per run_id
        self._open_run_cases: dict[str, "BatchCase | None"] = {}
        self._open_run_jira_ids: dict[str, str] = {}

        self._tray = TrayController()
        self._float = FloatingWidget()
        self._window = MainWindow()

        self._wire_signals()
        self._restore_state()
        self._setup_hotkeys()

    # ------------------------------------------------------------------
    # Signal wiring
    # ------------------------------------------------------------------

    def _wire_signals(self) -> None:
        t = self._tray
        t.sig_new_batch.connect(self._on_new_batch)
        t.sig_resume.connect(self._on_resume)
        t.sig_open_workspace.connect(self._window.show)
        t.sig_settings.connect(self._on_settings)
        t.sig_open_output.connect(self._open_output_folder)
        t.sig_quit.connect(self._on_quit)

        self._float.sig_capture.connect(self._on_capture)
        self._float.sig_capture_crop.connect(self._on_capture_crop)
        self._float.sig_capture_more.connect(self._on_capture_more)
        self._float.sig_capture_more_crop.connect(self._on_capture_more_crop)
        self._float.sig_new_batch.connect(self._on_new_batch)
        self._float.sig_open_workspace.connect(self._window.show)
        self._float.sig_open_output.connect(self._open_output_folder)
        self._float.sig_settings.connect(self._on_settings)
        self._float.sig_stop_case.connect(self._on_stop_case)
        self._float.sig_pause_batch.connect(self._on_pause_batch)
        self._float.sig_resume_batch.connect(self._on_resume_from_float)
        self._float.sig_finish_case.connect(self._on_finish_case)
        self._float.sig_finish_batch.connect(self._on_finish_batch)
        self._float.sig_switch_batch.connect(self._on_run_library)
        self._float.sig_switch_to_run.connect(self._on_switch_to_run)
        self._float.sig_quit.connect(self._on_quit)

        w = self._window
        w.sig_new_batch.connect(self._on_new_batch)
        w.sig_add_cases.connect(self._on_add_cases)
        w.sig_capture_requested.connect(self._on_capture)
        w.sig_capture_crop_requested.connect(self._on_capture_crop)
        w.sig_paste_screenshot.connect(self._on_paste_screenshot)
        w.sig_add_note.connect(self._on_add_note)
        w.sig_finish_case.connect(self._on_finish_case)
        w.sig_next_block.connect(self._on_next_block)
        w.sig_edit_title.connect(self._on_edit_title)
        w.sig_view_step.connect(self._on_view_step)
        w.sig_export.connect(self._on_export)
        w.sig_open_output.connect(self._open_output_folder)
        w.sig_run_library.connect(self._on_run_library)
        w.sig_case_selected.connect(self._on_case_selected)
        w.sig_run_field_edited.connect(self._on_run_field_edited)
        w.sig_tab_changed.connect(self._on_tab_changed)
        w.sig_tab_closed.connect(self._on_tab_closed)
        w.sig_start_case.connect(self._on_start_case_direct)
        w.sig_reorder_steps.connect(self._on_reorder_steps)
        w.sig_retake_step.connect(self._on_retake_step)
        w.sig_retake_shot.connect(self._on_retake_shot)
        w.sig_delete_step.connect(self._on_delete_step)
        w.sig_delete_shot.connect(self._on_delete_shot)
        w.sig_delete_case.connect(self._on_delete_case)

    # ------------------------------------------------------------------
    # State restore on startup
    # ------------------------------------------------------------------

    def _restore_state(self) -> None:
        self._title_mode = repo.get_setting("title_mode", "After capture").lower().split()[0]
        if repo.get_setting("restore_last", "true") != "true":
            return
        closed_run_ids = _setting_id_set("closed_run_ids")
        incomplete = session.find_incomplete_runs()
        for run in incomplete:
            if run.id in closed_run_ids:
                continue
            self._open_run_cases[run.id] = None
            self._open_run_jira_ids[run.id] = run.jira_id
        if incomplete:
            self._active_run = incomplete[0]
            self._tray.set_resume_available(True)
            count = len(incomplete)
            msg = (
                f"{count} unfinished batches found. Click Resume to continue."
                if count > 1 else
                "An unfinished batch was found. Click Resume to continue."
            )
            self._tray.notify("Snapitty", msg)
            log.info("Restored %d unfinished run(s)", count)

    def _setup_hotkeys(self) -> None:
        if os.name != "nt":
            return
        self._hotkey_filter = _HotkeyNativeEventFilter()
        self._qt.installNativeEventFilter(self._hotkey_filter)
        override_prtsc = repo.get_setting("override_prtsc", "true") == "true"
        results = hotkeys.register_defaults(
            on_capture=self._on_capture,
            on_capture_more=self._on_capture_more,
            on_next_block=self._on_next_block,
            on_edit_title=self._on_edit_current_step_title,
            on_pause=self._on_pause_batch,
            override_print_screen=override_prtsc,
        )
        log.info("Hotkey registration: %s", results)

    # ------------------------------------------------------------------
    # Slot handlers
    # ------------------------------------------------------------------

    def _on_new_batch(self) -> None:
        with self._floating_suppressed():
            wizard = BatchWizard(self._window)
            if wizard.exec() != BatchWizard.Accepted:
                return
        meta = wizard.get_metadata()
        cases_data = wizard.get_cases()
        if not meta.get("jira_id"):
            return

        # Save current tab state before switching
        if self._active_run:
            self._open_run_cases[self._active_run.id] = self._active_case

        run = session.start_batch_run(**meta)
        closed = _setting_id_set("closed_run_ids")
        closed.discard(run.id)
        _store_setting_id_set("closed_run_ids", closed)
        if cases_data:
            session.add_test_cases(run.id, cases_data)

        self._active_run = run
        self._active_case = None
        self._open_run_cases[run.id] = None
        self._open_run_jira_ids[run.id] = run.jira_id

        self._window.add_run_tab(run.id, run.jira_id, run.status)
        self._window.focus_run_tab(run.id)
        self._refresh_window()
        self._tray.set_status(f"Active: {run.jira_id}")
        self._tray.set_resume_available(True)
        self._float.set_status("active", run.jira_id)
        self._update_float_open_runs()
        self._window.show()

    def _on_add_cases(self) -> None:
        if not self._active_run:
            return
        current_cases = repo.list_cases_for_run(self._active_run.id)
        with self._floating_suppressed():
            dlg = AddCasesDialog(current_case_count=len(current_cases), parent=self._window)
            accepted = dlg.exec() == AddCasesDialog.Accepted
        if not accepted:
            return
        new_cases = dlg.get_cases()
        session.add_test_cases(self._active_run.id, new_cases)
        self._refresh_window()
        self._window.set_status(f"Added {len(new_cases)} test case(s)")
        log.info("Added %d case(s) to run %s", len(new_cases), self._active_run.id)

    def _on_tab_changed(self, run_id: str) -> None:
        if not run_id or (self._active_run and run_id == self._active_run.id):
            return
        # Save outgoing tab's active case
        if self._active_run:
            self._open_run_cases[self._active_run.id] = self._active_case
        # Load incoming tab
        run = repo.get_batch_run(run_id)
        if not run:
            return
        self._active_run = run
        self._active_case = self._open_run_cases.get(run_id)
        self._refresh_window()
        log.info("Switched to tab: %s", run.jira_id)

    def _on_tab_closed(self, run_id: str) -> None:
        closed = _setting_id_set("closed_run_ids")
        closed.add(run_id)
        _store_setting_id_set("closed_run_ids", closed)
        run = repo.get_batch_run(run_id)
        if run and run.status == "active":
            session.pause_run(run_id)
            log.info("Paused run %s on tab close", run_id)
        self._open_run_cases.pop(run_id, None)
        self._open_run_jira_ids.pop(run_id, None)
        self._window.remove_run_tab(run_id)
        # If the closed tab was the active run, switch to next open tab or go idle
        if self._active_run and self._active_run.id == run_id:
            remaining = list(self._open_run_cases.keys())
            if remaining:
                next_run = repo.get_batch_run(remaining[0])
                if next_run:
                    self._active_run = next_run
                    self._active_case = self._open_run_cases.get(next_run.id)
                    self._window.focus_run_tab(next_run.id)
                    self._refresh_window()
                    self._update_float_open_runs()
                    return
            self._active_run = None
            self._active_case = None
            self._tray.set_status("Idle")
            self._tray.set_resume_available(False)
            self._float.set_status("idle")
            self._window.clear_run()
            self._window.clear_case()
            self._window.load_cases([])
            self._window.load_evidence([])
        self._update_float_open_runs()

    def _on_start_case_direct(self, case_id: str) -> None:
        if not self._active_run:
            return
        case = repo.get_batch_case(case_id)
        if not case or case.batch_run_id != self._active_run.id:
            return
        # Stop any currently in-progress case first
        if self._active_case and self._active_case.id != case_id:
            current = repo.get_batch_case(self._active_case.id)
            if current and current.status == "in_progress":
                session.stop_case(current.id)
        self._start_case(case)

    def _on_reorder_steps(self, ordered_ids: list) -> None:
        if not self._active_case:
            return
        repo.reorder_evidence(self._active_case.id, ordered_ids)
        self._refresh_evidence()

    def _on_retake_step(self, item_id: str) -> None:
        if not self._active_run or not self._active_case:
            return
        item = repo.get_evidence_item(item_id)
        if not item or item.batch_case_id != self._active_case.id:
            return
        crop = self._choose_recapture_crop()
        if crop is None:
            return
        pending = self._capture_pending()
        if not pending:
            return
        try:
            if crop:
                pending = self._maybe_crop_pending_capture(pending)
                if not pending:
                    return
            pending = self._maybe_annotate_pending(pending)
            if not pending:
                return
            session.retake_step_image(self._active_run, item, pending)
        except Exception as exc:
            log.error("Retake failed: %s", exc, exc_info=True)
            self._window.set_status("Retake failed")
            return
        self._refresh_evidence()
        self._window.set_status(f"Step {item.step_number} snap replaced")

    def _on_retake_shot(self, item_id: str, shot_index: int) -> None:
        if not self._active_run or not self._active_case:
            return
        item = repo.get_evidence_item(item_id)
        if not item or item.batch_case_id != self._active_case.id:
            return
        if shot_index <= 0:
            self._on_retake_step(item_id)
            return
        attachments = item.attachments or []
        if shot_index >= len(attachments):
            return
        crop = self._choose_recapture_crop()
        if crop is None:
            return
        pending = self._capture_pending()
        if not pending:
            return
        try:
            if crop:
                pending = self._maybe_crop_pending_capture(pending)
                if not pending:
                    return
            pending = self._maybe_annotate_pending(pending)
            if not pending:
                return
            session.retake_step_attachment(
                self._active_run,
                item,
                attachments[shot_index],
                pending,
            )
        except Exception as exc:
            log.error("Snap retake failed: %s", exc, exc_info=True)
            self._window.set_status("Snap retake failed")
            return
        self._refresh_evidence()
        self._window.set_status(f"Snap {shot_index + 1} replaced")

    def _on_delete_step(self, item_id: str) -> None:
        if not self._active_run or not self._active_case:
            return
        item = repo.get_evidence_item(item_id)
        if not item or item.batch_case_id != self._active_case.id:
            return
        try:
            session.delete_evidence_step(self._active_run, item)
        except Exception as exc:
            log.error("Delete step failed: %s", exc, exc_info=True)
            self._window.set_status("Delete step failed")
            return
        self._refresh_evidence()
        self._window.set_status("Step deleted")

    def _on_delete_shot(self, item_id: str, shot_index: int) -> None:
        if not self._active_run or not self._active_case:
            return
        item = repo.get_evidence_item(item_id)
        if not item or item.batch_case_id != self._active_case.id:
            return
        attachments = item.attachments or []
        if shot_index < 0 or shot_index >= len(attachments):
            return
        try:
            session.delete_step_attachment(self._active_run, item, attachments[shot_index])
        except Exception as exc:
            log.error("Delete snap failed: %s", exc, exc_info=True)
            self._window.set_status("Delete snap failed")
            return
        self._refresh_evidence()
        self._window.set_status("Snap deleted")

    def _on_delete_case(self, case_id: str) -> None:
        if not self._active_run:
            return
        case = repo.get_batch_case(case_id)
        if not case or case.batch_run_id != self._active_run.id:
            return
        try:
            session.delete_case(self._active_run, case)
        except Exception as exc:
            log.error("Delete case failed: %s", exc, exc_info=True)
            self._window.set_status("Delete case failed")
            return
        if self._active_case and self._active_case.id == case_id:
            self._active_case = None
            self._open_run_cases[self._active_run.id] = None
        self._refresh_window()
        self._window.set_status("Test case deleted")

    def _choose_recapture_crop(self) -> bool | None:
        box = QMessageBox(self._window)
        box.setWindowTitle("Retake Snap")
        box.setText("Replace this step with a full snap or a cropped snap?")
        full_btn = box.addButton("Full Snap", QMessageBox.AcceptRole)
        crop_btn = box.addButton("Cropped Snap", QMessageBox.AcceptRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(full_btn)
        box.exec()
        clicked = box.clickedButton()
        if clicked == full_btn:
            return False
        if clicked == crop_btn:
            return True
        return None

    def _on_switch_to_run(self, run_id: str) -> None:
        if run_id in self._open_run_cases:
            self._window.focus_run_tab(run_id)
            self._on_tab_changed(run_id)
            self._window.show()
            self._window.raise_()
            self._window.activateWindow()

    def _on_resume(self) -> None:
        if self._active_run:
            self._refresh_window()
            self._window.show()
        else:
            self._window.show()

    def _on_add_note(self) -> None:
        if not self._active_case:
            self._window.set_status("Select a test case before adding a note step")
            return
        step_no = repo.next_step_number(self._active_case.id)
        with self._floating_suppressed():
            dlg = StepTitleDialog(step_number=step_no, parent=self._window)
            accepted = dlg.exec() == StepTitleDialog.Accepted
        if not accepted:
            return
        title = dlg.get_title()
        note = dlg.get_note()
        if not title and not note:
            self._window.set_status("Note step not added — no content entered")
            return
        session.create_note_step(self._active_case, title, note)
        self._refresh_evidence()
        self._window.set_status(f"Note step {step_no} added")

    def _on_paste_screenshot(self) -> None:
        if not self._active_case:
            self._window.set_status("Select a test case before pasting a snap")
            return
        try:
            pending = session.clipboard_to_inbox()
        except ValueError:
            self._window.set_status("No image found on clipboard - copy a snap first")
            return
        except Exception as exc:
            log.error("Clipboard paste failed: %s", exc, exc_info=True)
            self._window.set_status("Clipboard paste failed")
            return
        try:
            pending = self._maybe_annotate_pending(pending)
            if not pending:
                return
            title, note = self._get_step_title_input(repo.next_step_number(self._active_case.id))
            item = session.attach_pending_capture(
                pending, self._active_run, self._active_case, title, note
            )
        except Exception as exc:
            log.error("Clipboard attach failed: %s", exc, exc_info=True)
            self._window.set_status("Clipboard paste failed")
            return
        self._apply_after_capture_title(item)
        self._maybe_regenerate_thumbnail(item)
        self._refresh_evidence()
        self._window.set_status(f"Pasted clipboard image as step {item.step_number}")

    def _on_capture(self) -> None:
        with self._floating_suppressed():
            self._capture_new_step(crop=False)

    def _on_capture_crop(self) -> None:
        with self._floating_suppressed():
            self._capture_new_step(crop=True)

    def _capture_mode(self) -> str:
        return repo.get_setting("capture_mode", "full_screen")

    def _capture_new_step(self, crop: bool) -> None:
        if not self._active_case:
            self._capture_and_route(crop=crop)
            return

        pending = self._capture_pending()
        if not pending:
            return

        try:
            if crop:
                pending = self._maybe_crop_pending_capture(pending)
                if not pending:
                    return
            # Optional annotation step
            pending = self._maybe_annotate_pending(pending)
            if not pending:
                return
            title, note = self._get_step_title_input(repo.next_step_number(self._active_case.id))
            item = session.attach_pending_capture(
                pending, self._active_run, self._active_case, title, note
            )
        except Exception as exc:
            log.error("Capture post-processing failed: %s", exc, exc_info=True)
            self._window.set_status("Capture failed")
            return

        self._apply_after_capture_title(item)

        # Regenerate thumbnail after potential annotation
        self._maybe_regenerate_thumbnail(item)
        self._refresh_evidence()
        self._window.set_status(f"Captured step {item.step_number}")

    def _on_finish_case(self, outcome: str) -> None:
        if not self._active_case:
            return
        session.finish_case(self._active_case.id, outcome)
        self._active_case = repo.get_batch_case(self._active_case.id) or self._active_case
        cases = repo.list_cases_for_run(self._active_run.id)
        next_case = next(
            (c for c in cases if c.status == "pending"), None
        )
        if self._auto_next and next_case:
            self._start_case(next_case)
            return
        with self._floating_suppressed():
            dlg = NextBlockDialog(self._active_case, next_case, parent=self._window)
            accepted = dlg.exec() == NextBlockDialog.Accepted
        if accepted:
            self._auto_next = dlg.should_auto_start()
            choice = dlg.get_choice()
            if choice == "next" and next_case:
                self._start_case(next_case)
            elif choice == "finish":
                completed_run = self._complete_active_run()
                self._offer_export_for_completed_run(completed_run)
            elif choice == "pause":
                session.pause_run(self._active_run.id)
                self._active_run.status = "paused"
                self._active_case = None
                self._tray.set_status("Paused")
                self._float.set_status("paused", self._active_run.jira_id)
        self._refresh_window()

    def _on_capture_more(self) -> None:
        with self._floating_suppressed():
            self._capture_more_for_step(crop=False)

    def _on_capture_more_crop(self) -> None:
        with self._floating_suppressed():
            self._capture_more_for_step(crop=True)

    def _capture_more_for_step(self, crop: bool) -> None:
        if not self._active_run or not self._active_case:
            self._tray.notify("Snapitty", "Select a test case before adding another snap.")
            return
        items = repo.list_evidence_for_case(self._active_case.id)
        if not items:
            self._tray.notify("Snapitty", "No current step found. Use normal Capture to create the step first.")
            return
        current_step = items[-1]
        pending = self._capture_pending()
        if not pending:
            return
        try:
            if crop:
                pending = self._maybe_crop_pending_capture(pending)
                if not pending:
                    return
            pending = self._maybe_annotate_pending(pending)
            if not pending:
                return
            attachment = session.attach_additional_capture_to_step(
                pending, self._active_run, current_step
            )
        except Exception as exc:
            log.error("Additional capture failed: %s", exc, exc_info=True)
            self._window.set_status("Capture failed")
            self._tray.notify("Snapitty", "Could not add another snap to the current step.")
            return
        self._refresh_evidence()
        self._window.set_status(
            f"Added snap {attachment.display_order} to step {current_step.step_number}"
        )

    def _on_next_block(self) -> None:
        if not self._active_run:
            return
        current_case_id = self._active_case.id if self._active_case else ""
        if self._active_case:
            current = repo.get_batch_case(self._active_case.id)
            if current and current.status == "in_progress":
                session.stop_case(current.id)
        cases = repo.list_cases_for_run(self._active_run.id)
        next_case = next(
            (c for c in cases if c.status == "pending" and c.id != current_case_id),
            None,
        )
        if next_case:
            self._start_case(next_case)

    def _on_edit_title(self, item_id: str) -> None:
        from .models import EvidenceItem
        # Find the item
        if not self._active_case:
            return
        items = repo.list_evidence_for_case(self._active_case.id)
        target = next((i for i in items if i.id == item_id), None)
        if not target:
            return
        with self._floating_suppressed():
            dlg = StepTitleDialog(
                step_number=target.step_number,
                title=target.title,
                note=target.note,
                parent=self._window,
            )
            accepted = dlg.exec() == StepTitleDialog.Accepted
        if accepted:
            repo.update_evidence_title(item_id, dlg.get_title(), dlg.get_note())
            self._refresh_evidence()

    def _on_edit_current_step_title(self) -> None:
        if not self._active_case:
            return
        items = repo.list_evidence_for_case(self._active_case.id)
        if items:
            self._on_edit_title(items[-1].id)

    def _on_view_step(self, item_id: str, shot_index: int = 0) -> None:
        if not self._active_run or not self._active_case:
            return
        item = repo.get_evidence_item(item_id)
        if not item or item.batch_case_id != self._active_case.id:
            return
        items = repo.list_evidence_for_case(self._active_case.id)
        step_index = next((index + 1 for index, candidate in enumerate(items) if candidate.id == item.id), item.step_number)
        with self._floating_suppressed():
            dlg = ScreenshotViewerDialog(
                run_root=Path(self._active_run.output_root),
                item=item,
                step_index=step_index,
                step_total=len(items),
                initial_shot_index=shot_index,
                parent=self._window,
            )
            dlg.sig_saved.connect(self._refresh_evidence)
            dlg.exec()
        self._refresh_evidence()
        self._window.show()
        self._window.raise_()
        self._window.activateWindow()

    def _on_export(self) -> None:
        if not self._active_run:
            return
        with self._floating_suppressed():
            dlg = ExportCenterDialog(self._active_run, parent=self._window)
            dlg.exec()
        self._refresh_window()

    def _on_run_library(self) -> None:
        with self._floating_suppressed():
            dlg = RunLibraryDialog(self._run_summaries(), parent=self._window)
            dlg.sig_open_current.connect(self._open_run_in_current_workspace)
            dlg.sig_export.connect(self._export_run_from_library)
            dlg.sig_open_folder.connect(self._open_run_folder)
            dlg.exec()

    def _open_run_in_current_workspace(self, run_id: str) -> None:
        run = repo.get_batch_run(run_id)
        if not run:
            self._window.set_status("Batch not found")
            return
        # If already open in a tab, just focus it
        if run_id in self._open_run_cases:
            self._window.focus_run_tab(run_id)
            self._on_tab_changed(run_id)
            self._window.show()
            self._window.set_status(f"Switched to {run.jira_id}")
            return
        # Save current tab state before adding new tab
        if self._active_run:
            self._open_run_cases[self._active_run.id] = self._active_case
        closed = _setting_id_set("closed_run_ids")
        closed.discard(run_id)
        _store_setting_id_set("closed_run_ids", closed)
        self._open_run_cases[run_id] = None
        self._open_run_jira_ids[run_id] = run.jira_id
        self._active_run = run
        self._active_case = None
        self._tray.set_resume_available(run.status in {"active", "paused"})
        self._tray.set_status(f"Open: {run.jira_id}")
        self._window.add_run_tab(run_id, run.jira_id, run.status)
        self._window.focus_run_tab(run_id)
        self._refresh_window()
        self._update_float_open_runs()
        self._window.show()
        self._window.set_status(f"Opened {run.jira_id}")

    def _export_run_from_library(self, run_id: str) -> None:
        run = repo.get_batch_run(run_id)
        if not run:
            self._window.set_status("Batch not found")
            return
        with self._floating_suppressed():
            dlg = ExportCenterDialog(run, parent=self._window)
            dlg.exec()
        if self._active_run and self._active_run.id == run_id:
            self._refresh_window()

    def _open_run_folder(self, run_id: str) -> None:
        import subprocess
        run = repo.get_batch_run(run_id)
        if not run or not run.output_root:
            self._window.set_status("Batch folder not found")
            return
        folder = Path(run.output_root)
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", str(folder)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(folder)])
        else:
            subprocess.Popen(["xdg-open", str(folder)])

    def _on_case_selected(self, case_id: str) -> None:
        if not self._active_run:
            return
        case = repo.get_batch_case(case_id)
        if not case or case.batch_run_id != self._active_run.id:
            return
        self._active_case = case
        self._window.load_case(case, self._active_run)
        self._refresh_evidence()

    def _on_run_field_edited(self, field: str, value: str) -> None:
        if not self._active_run:
            return
        repo.update_batch_run_field(self._active_run.id, field, value)
        setattr(self._active_run, field, value)
        self._window.load_run(self._active_run)
        if self._active_case:
            self._window.load_case(self._active_case, self._active_run)
        field_label = {
            "jira_name": "Jira title",
            "build_number": "Build",
            "environment": "Environment",
        }.get(field, field)
        self._window.set_status(f"{field_label} updated")

    def _on_settings(self) -> None:
        with self._floating_suppressed():
            dlg = SettingsDialog(self._window)
            accepted = dlg.exec() == SettingsDialog.Accepted
        if accepted:
            self._title_mode = repo.get_setting("title_mode", "After capture").lower().split()[0]
            _apply_theme(self._qt)
            self._window.refresh_icons()
            self._float.refresh_icons()
            self._refresh_window()

    def _on_stop_case(self) -> None:
        if not self._active_case:
            self._tray.notify("Snapitty", "No active test case to stop.")
            return
        session.stop_case(self._active_case.id)
        self._active_case = None
        self._refresh_window()
        self._window.set_status("Current test case stopped")
        self._tray.notify("Snapitty", "Current test case stopped.")

    def _on_pause_batch(self) -> None:
        if not self._active_run:
            self._tray.notify("Snapitty", "No active batch to pause.")
            return
        session.pause_run(self._active_run.id)
        self._active_run.status = "paused"
        self._active_case = None
        self._tray.set_status("Paused")
        self._float.set_status("paused", self._active_run.jira_id)
        self._window.update_run_tab(self._active_run.id, self._active_run.jira_id, "paused")
        self._window.set_status("Batch paused")
        self._tray.notify("Snapitty", "Batch paused.")

    def _on_resume_from_float(self) -> None:
        if not self._active_run:
            return
        session.resume_run(self._active_run.id)
        self._active_run.status = "active"
        self._tray.set_status(f"Active: {self._active_run.jira_id}")
        self._float.set_status("active", self._active_run.jira_id)
        self._window.set_status("Batch resumed")
        self._refresh_window()

    def _on_finish_batch(self) -> None:
        if not self._active_run:
            self._tray.notify("Snapitty", "No active batch to finish.")
            return
        completed_run = self._complete_active_run()
        self._window.set_status("Batch finished")
        self._tray.notify("Snapitty", "Batch finished. Choose an export option to generate the evidence file.")
        self._offer_export_for_completed_run(completed_run)

    def _on_quit(self) -> None:
        hotkeys.unregister_all()
        _release_single_instance_lock()
        self._qt.quit()

    def _open_output_folder(self) -> None:
        import subprocess
        from .utils.paths import default_captures_root
        output_root = repo.get_setting("output_root", "").strip()
        if self._active_run and self._active_run.output_root:
            folder = Path(self._active_run.output_root)
        elif output_root:
            folder = Path(output_root)
        else:
            folder = default_captures_root()
        folder.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", str(folder)])
        else:
            subprocess.Popen(["xdg-open", str(folder)])

    @contextmanager
    def _floating_suppressed(self):
        """Hide the always-on-top capture widget while modal workflow UI is active."""
        first_hide = self._float_modal_hide_depth == 0
        if first_hide:
            self._float_was_visible_for_modal = self._float.isVisible()
            if self._float_was_visible_for_modal:
                self._float.hide()
        self._float_modal_hide_depth += 1
        try:
            yield
        finally:
            self._float_modal_hide_depth = max(0, self._float_modal_hide_depth - 1)
            if self._float_modal_hide_depth == 0:
                if self._float_was_visible_for_modal:
                    self._float.show()
                    self._float.raise_()
                self._float_was_visible_for_modal = False

    # ------------------------------------------------------------------
    # Auto-minimize helpers
    # ------------------------------------------------------------------

    def _hide_for_capture(self) -> None:
        self._window_was_visible_for_capture = False
        self._window_was_minimized_for_capture = False
        if repo.get_setting("hide_on_capture", "true") != "true":
            return
        if self._window.isVisible():
            self._window_was_visible_for_capture = True
            self._window_was_minimized_for_capture = self._window.isMinimized()
            self._window.hide()
            delay_ms = _safe_int(repo.get_setting("hide_delay_ms", "300"), 300)
            if delay_ms > 0:
                time.sleep(delay_ms / 1000.0)

    def _restore_after_capture(self) -> None:
        if self._window_was_visible_for_capture:
            if self._window_was_minimized_for_capture:
                self._window.showMinimized()
            else:
                self._window.showNormal()
        self._window_was_visible_for_capture = False
        self._window_was_minimized_for_capture = False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _start_case(self, case) -> None:
        self._active_case = case
        session.start_case(case.id)
        self._refresh_window()

    def _complete_active_run(self):
        if not self._active_run:
            return None
        completed_run = self._active_run
        session.complete_run(completed_run.id)
        completed_run.status = "completed"
        # Keep the tab open so the user can export; just clear the active case
        self._active_case = None
        self._open_run_cases[completed_run.id] = None
        self._tray.set_status("Idle")
        self._tray.set_resume_available(False)
        self._float.set_status("idle")
        # Refresh so the tab colour turns green and the window shows "completed" strip
        self._refresh_window()
        return completed_run

    def _offer_export_for_completed_run(self, completed_run) -> None:
        if not completed_run:
            return
        from .utils.paths import default_exports_root
        export_folder = Path(repo.get_setting("export_root", "").strip() or default_exports_root())
        self._window.show()
        self._window.raise_()
        self._window.activateWindow()
        self._window.set_status(f"Batch finished. Exports save to: {export_folder}")
        with self._floating_suppressed():
            dlg = ExportCenterDialog(completed_run, parent=self._window)
            dlg.exec()
        if self._active_run and self._active_run.id == completed_run.id:
            self._refresh_window()

    def _refresh_window(self) -> None:
        if not self._active_run:
            return
        self._window.load_run(self._active_run)
        cases = repo.list_cases_for_run(self._active_run.id)
        self._window.load_cases(cases)
        done = sum(1 for c in cases if c.status == "done")
        self._window.set_progress(done, len(cases))
        self._window.set_export_done(repo.has_successful_export(self._active_run.id))
        self._window.update_run_tab(
            self._active_run.id, self._active_run.jira_id, self._active_run.status
        )
        if self._active_case:
            latest_case = next((c for c in cases if c.id == self._active_case.id), None)
            if latest_case:
                self._active_case = latest_case
                self._window.select_case(latest_case.id)
                self._window.load_case(self._active_case, self._active_run)
                self._refresh_evidence()
            else:
                self._active_case = None
                self._window.clear_case()
                self._window.load_evidence([])
        else:
            self._window.clear_case()
            self._window.load_evidence([])
        case_label = self._active_case.display_id if self._active_case else ""
        total = len(cases)
        run_state = "paused" if self._active_run.status == "paused" else "active"
        if self._active_run.status not in {"active", "paused"}:
            run_state = "idle"
        self._float.set_status(
            run_state, self._active_run.jira_id, f"{done}/{total}", case_label
        )

    def _run_summaries(self) -> list[dict]:
        recent = repo.list_recent_batch_runs(10)
        run_ids = [r.id for r in recent]
        # Fetch all stats and export statuses in two queries instead of N*(M+1)
        stats_map = repo.get_run_stats(run_ids)
        exported_set = repo.get_successful_export_run_ids(run_ids)

        ordered = sorted(
            recent,
            key=lambda run: 0 if run.status in {"active", "paused"} else
            1 if run.status == "completed" and run.id not in exported_set else
            2,
        )

        summaries = []
        seen: set[str] = set()
        for run in ordered:
            if run.id in seen:
                continue
            seen.add(run.id)
            s = stats_map.get(run.id, {"case_count": 0, "done_count": 0, "shot_count": 0})
            exported = run.id in exported_set
            if run.status in {"active", "paused"}:
                label = "Resume" if run.status == "active" else "Paused"
            elif run.status == "completed" and not exported:
                label = "Needs Export"
            elif run.status == "completed":
                label = "Exported"
            else:
                label = run.status.replace("_", " ").title()
            summaries.append({
                "id": run.id,
                "jira_id": run.jira_id,
                "jira_name": run.jira_name,
                "status": run.status,
                "label": label,
                "can_export": s["case_count"] > 0,
                "output_root": run.output_root,
                "meta": f"{s['done_count']}/{s['case_count']} cases | {s['shot_count']} snaps",
            })
        return summaries

    def _refresh_evidence(self) -> None:
        if self._active_case:
            items = repo.list_evidence_for_case(self._active_case.id)
            self._window.load_evidence(items)

    # ------------------------------------------------------------------
    # Start
    # ------------------------------------------------------------------

    def _update_float_open_runs(self) -> None:
        """Sync the floating widget's open-runs list for the Switch Tab submenu."""
        runs = [
            (rid, jira_id)
            for rid, jira_id in self._open_run_jira_ids.items()
            if rid in self._open_run_cases
        ]
        self._float.set_open_runs(runs)

    def run(self) -> int:
        self._tray.show()
        start_minimized = repo.get_setting("start_minimized", "true") == "true"
        if not start_minimized:
            self._window.show()
        self._float.show()
        # Create tabs for any runs restored from the previous session
        for run_id in list(self._open_run_cases.keys()):
            run = repo.get_batch_run(run_id)
            if run:
                self._window.add_run_tab(run_id, run.jira_id, run.status)
        if self._active_run:
            self._window.focus_run_tab(self._active_run.id)
            self._refresh_window()
        self._update_float_open_runs()
        QTimer.singleShot(0, self._maybe_show_welcome_tour)
        return self._qt.exec()

    def _maybe_show_welcome_tour(self) -> None:
        if self._active_run:
            return
        if repo.get_setting("show_welcome_tour", "true") != "true":
            return
        with self._floating_suppressed():
            dlg = WelcomeTourDialog(self._window)
            accepted = dlg.exec() == WelcomeTourDialog.Accepted
        if accepted:
            repo.set_setting(
                "show_welcome_tour",
                "true" if dlg.show_on_startup() else "false",
            )

    def _capture_and_route(self, crop: bool = False) -> None:
        pending = self._capture_pending()
        if not pending:
            return
        if crop:
            pending = self._maybe_crop_pending_capture(pending)
            if not pending:
                return
        pending = self._maybe_annotate_pending(pending)
        if not pending:
            return

        with self._floating_suppressed():
            routing = CaptureRoutingDialog(self._window)
            routing.exec()
            choice = routing.get_choice()

        if choice == "single":
            self._route_to_single_case(pending)
        elif choice == "batch":
            self._route_to_batch_run(pending)
        else:
            self._window.set_status("Snap saved for later")
            self._tray.notify("Snapitty", "Snap saved. You can organize it later.")

    def _route_to_single_case(self, pending: session.PendingCapture) -> None:
        with self._floating_suppressed():
            dlg = SingleCaseDialog(self._window)
            accepted = dlg.exec() == SingleCaseDialog.Accepted
        if not accepted:
            self._window.set_status("Snap saved for later")
            return

        values = dlg.get_values()
        if not values["test_case_name"]:
            self._window.set_status("Snap saved for later")
            return

        run = session.start_batch_run(
            jira_id=values["jira_id"],
            jira_name=values["jira_name"],
            export_mode="split",
        )
        closed = _setting_id_set("closed_run_ids")
        closed.discard(run.id)
        _store_setting_id_set("closed_run_ids", closed)
        case = session.add_test_cases(run.id, [{
            "execution_order": 1,
            "test_case_id": "TC-001",
            "test_case_name": values["test_case_name"],
        }])[0]
        session.start_case(case.id)

        if self._active_run:
            self._open_run_cases[self._active_run.id] = self._active_case
        self._active_run = run
        self._active_case = case
        self._open_run_cases[run.id] = case
        self._open_run_jira_ids[run.id] = run.jira_id
        item = session.attach_pending_capture(pending, run, case)
        self._apply_after_capture_title(item)
        self._window.add_run_tab(run.id, run.jira_id, run.status)
        self._window.focus_run_tab(run.id)
        self._refresh_window()
        self._tray.set_status(f"Active: {run.jira_id}")
        self._tray.set_resume_available(True)
        self._update_float_open_runs()
        self._window.show()
        self._window.set_status("Snap added to a single test case")

    def _route_to_batch_run(self, pending: session.PendingCapture) -> None:
        with self._floating_suppressed():
            wizard = BatchWizard(self._window)
            accepted = wizard.exec() == BatchWizard.Accepted
        if not accepted:
            self._window.set_status("Snap saved for later")
            return
        meta = wizard.get_metadata()
        cases_data = wizard.get_cases()
        if not meta.get("jira_id"):
            self._window.set_status("Snap saved for later")
            return

        run = session.start_batch_run(**meta)
        closed = _setting_id_set("closed_run_ids")
        closed.discard(run.id)
        _store_setting_id_set("closed_run_ids", closed)
        if cases_data:
            cases = session.add_test_cases(run.id, cases_data)
        else:
            cases = session.add_test_cases(run.id, [{
                "execution_order": 1,
                "test_case_id": "TC-001",
                "test_case_name": "Initial Capture",
            }])

        case = cases[0]
        session.start_case(case.id)
        if self._active_run:
            self._open_run_cases[self._active_run.id] = self._active_case
        self._active_run = run
        self._active_case = case
        self._open_run_cases[run.id] = case
        self._open_run_jira_ids[run.id] = run.jira_id
        item = session.attach_pending_capture(pending, run, case)
        self._apply_after_capture_title(item)
        self._window.add_run_tab(run.id, run.jira_id, run.status)
        self._window.focus_run_tab(run.id)
        self._refresh_window()
        self._tray.set_status(f"Active: {run.jira_id}")
        self._tray.set_resume_available(True)
        self._update_float_open_runs()
        self._window.show()
        self._window.set_status("Snap added to the Jira run")

    def _get_step_title_input(self, step_number: int) -> tuple[str, str]:
        title, note = "", ""
        if self._title_mode == "before":
            with self._floating_suppressed():
                dlg = StepTitleDialog(step_number=step_number, parent=self._window)
                accepted = dlg.exec() == StepTitleDialog.Accepted
            if accepted:
                title, note = dlg.get_title(), dlg.get_note()
                if dlg.skip_future_prompts():
                    self._title_mode = "none"
        return title, note

    def _apply_after_capture_title(self, item) -> None:
        if self._title_mode != "after":
            return
        dlg = StepTitleDialog(
            step_number=item.step_number,
            title=item.title,
            note=item.note,
            parent=self._window,
        )
        with self._floating_suppressed():
            accepted = dlg.exec() == StepTitleDialog.Accepted
        if accepted:
            repo.update_evidence_title(item.id, dlg.get_title(), dlg.get_note())
            if dlg.skip_future_prompts():
                self._title_mode = "none"

    def _maybe_annotate_pending(self, pending: session.PendingCapture):
        """Show annotation dialog if enabled in settings. Returns pending (possibly modified)."""
        if repo.get_setting("annotate_on_capture", "false") != "true":
            return pending
        with self._floating_suppressed():
            dlg = AnnotationDialog(pending.image_path, self._window)
            dlg.exec()   # accept = annotations applied to file; reject = file unchanged; both continue
        return pending   # image_path now points to the (possibly annotated) file

    def _maybe_regenerate_thumbnail(self, item) -> None:
        """After annotation, refresh thumbnail so the step list reflects the edited image."""
        try:
            from pathlib import Path
            from .services.capture_service import generate_thumbnail
            if not self._active_run or not item.image_path:
                return
            run_dir = Path(self._active_run.output_root)
            img_path   = run_dir / item.image_path
            thumb_path = run_dir / item.thumbnail_path
            if img_path.exists():
                generate_thumbnail(img_path, thumb_path)
        except Exception as exc:
            log.debug("Thumbnail refresh skipped: %s", exc)

    def _maybe_crop_pending_capture(self, pending: session.PendingCapture):
        with self._floating_suppressed():
            dlg = CropSelectorDialog(pending.image_path, self._window)
            crop_rect = dlg.get_crop_rect()
        if not crop_rect:
            session.discard_pending_capture(pending)
            self._window.set_status("Capture cancelled")
            return None
        return session.apply_crop_to_pending_capture(pending, crop_rect)

    def _capture_pending(self):
        delay = _safe_int(repo.get_setting("capture_delay", "0"), 0)
        self._hide_for_capture()
        if delay:
            time.sleep(delay)
        try:
            return session.capture_to_inbox(capture_mode=self._capture_mode())
        except Exception as exc:
            log.error("Inbox capture failed: %s", exc, exc_info=True)
            self._window.set_status("Capture failed")
            self._tray.notify(
                "Snapitty",
                "Screen capture failed. On Ubuntu/Wayland this can happen; Windows is the primary target.",
            )
            return None
        finally:
            self._restore_after_capture()


def main() -> None:
    _setup_logging()
    if not _acquire_single_instance_lock():
        log.warning("Snapitty is already running.")
        print("Snapitty is already running.")
        return

    exit_code = 1
    try:
        init_db()
        _apply_retention_policy()

        app = QApplication(sys.argv)
        app.setApplicationName("Snapitty")
        app.setOrganizationName("Snapitty")
        app.setQuitOnLastWindowClosed(False)   # keep alive when window closes
        app.setWindowIcon(get_app_icon())

        # Flush logs when Qt's event loop exits cleanly (e.g. user quits from tray)
        app.aboutToQuit.connect(logging.shutdown)

        _apply_theme(app)

        controller = SnapittyApp(app)
        exit_code = controller.run()
    except Exception:
        log.critical("Fatal error — application is exiting", exc_info=True)
    finally:
        _release_single_instance_lock()
        # Final flush in case aboutToQuit was never fired (crash path)
        try:
            logging.shutdown()
        except Exception:
            pass
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
