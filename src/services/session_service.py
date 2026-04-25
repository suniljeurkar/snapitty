"""
High-level session orchestration — coordinates storage, capture, and file layout.
This is the main service the UI talks to; it never touches sqlite directly.
"""
import logging
import os
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from ..models import BatchRun, BatchCase, EvidenceItem, EvidenceAttachment
from ..storage import repositories as repo
from ..storage.db import get_db_path
from ..services.capture_service import (
    capture_full_screen, capture_active_window,
    generate_thumbnail, capture_timestamp, crop_image, preferred_image_suffix,
    capture_from_clipboard,
)
from ..utils.platform_compat import get_active_window_title
from ..utils.file_naming import run_folder_name, image_name, thumbnail_name
from ..utils.paths import default_captures_root

log = logging.getLogger(__name__)


@dataclass
class PendingCapture:
    image_path: str
    thumbnail_path: str
    screen_width: int
    screen_height: int
    captured_at: str


def _runs_root() -> Path:
    root = default_captures_root()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _default_run_folder(jira_id: str, jira_name: str, base_root: str = "") -> Path:
    root = Path(base_root) if base_root else _runs_root()
    return root / run_folder_name(jira_id, jira_name)


def _unique_folder(folder: Path) -> Path:
    if not folder.exists():
        return folder
    for index in range(2, 1000):
        candidate = folder.with_name(f"{folder.name}_{index:02d}")
        if not candidate.exists():
            return candidate
    return folder.with_name(f"{folder.name}_{uuid.uuid4().hex[:8]}")


def _run_folder(run: BatchRun) -> Path:
    folder = run.output_root or str(_default_run_folder(run.jira_id, run.jira_name))
    p = Path(folder)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _inbox_root() -> Path:
    p = get_db_path().parent.parent / "inbox"
    p.mkdir(parents=True, exist_ok=True)
    return p


def _monitor_index() -> int:
    try:
        return max(1, int(repo.get_setting("monitor_index", "1")))
    except ValueError:
        return 1


def _case_media_dirs(run_dir: Path, case_id: str) -> tuple[Path, Path]:
    case_folder = f"case_{case_id[:8] or 'unknown'}"
    return run_dir / "images" / case_folder, run_dir / "thumbs" / case_folder


def _unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    for index in range(2, 1000):
        candidate = path.with_name(f"{path.stem}_{index:02d}{path.suffix}")
        if not candidate.exists():
            return candidate
    return path.with_name(f"{path.stem}_{uuid.uuid4().hex[:8]}{path.suffix}")


# ---------------------------------------------------------------------------
# Batch run lifecycle
# ---------------------------------------------------------------------------

def start_batch_run(
    jira_id: str,
    jira_name: str = "",
    build_number: str = "",
    environment: str = "",
    facility: str = "",
    tester_name: str = "",
    app_module: str = "",
    release_sprint: str = "",
    export_mode: str = "split",
) -> BatchRun:
    output_root_setting = repo.get_setting("output_root", "").strip()
    output_root = _unique_folder(
        _default_run_folder(jira_id, jira_name, output_root_setting)
    )
    run = BatchRun(
        id=str(uuid.uuid4()),
        jira_id=jira_id,
        jira_name=jira_name,
        build_number=build_number,
        environment=environment,
        facility=facility,
        tester_name=tester_name,
        app_module=app_module,
        release_sprint=release_sprint,
        export_mode=export_mode,
        output_root=str(output_root),
    )
    run = repo.create_batch_run(run)
    Path(run.output_root).mkdir(parents=True, exist_ok=True)
    # persist autocomplete lookups
    for cat, val in [
        ("jira_id", jira_id), ("environment", environment),
        ("facility", facility), ("tester", tester_name), ("module", app_module),
    ]:
        if val:
            repo.upsert_lookup(cat, val)
    log.info("Batch run started: %s (%s)", run.id, run.jira_id)
    return run


def add_test_cases(run_id: str, cases_data: list[dict]) -> list[BatchCase]:
    created = []
    for idx, data in enumerate(cases_data, start=1):
        case = BatchCase(
            id=str(uuid.uuid4()),
            batch_run_id=run_id,
            execution_order=data.get("execution_order", idx),
            test_case_id=data.get("test_case_id", ""),
            test_case_name=data.get("test_case_name", ""),
            case_group=data.get("case_group", ""),
            priority=data.get("priority", ""),
            preconditions=data.get("preconditions", ""),
            expected_result=data.get("expected_result", ""),
            tags=data.get("tags", ""),
            assignee=data.get("assignee", ""),
            export_mode_override=data.get("export_mode_override", ""),
        )
        repo.create_batch_case(case)
        created.append(case)
    return created


def start_case(case_id: str) -> None:
    repo.update_case_status(case_id, "in_progress")


def finish_case(case_id: str, outcome: str) -> None:
    repo.update_case_status(case_id, "done", outcome)


def stop_case(case_id: str) -> None:
    repo.update_case_status(case_id, "pending")


def pause_run(run_id: str) -> None:
    repo.update_batch_run_status(run_id, "paused")


def resume_run(run_id: str) -> None:
    repo.update_batch_run_status(run_id, "active")


def complete_run(run_id: str) -> None:
    repo.update_batch_run_status(run_id, "completed")


def get_active_run() -> BatchRun | None:
    runs = repo.list_batch_runs(status="active")
    return runs[0] if runs else None


def get_paused_run() -> BatchRun | None:
    runs = repo.list_batch_runs(status="paused")
    return runs[0] if runs else None


# ---------------------------------------------------------------------------
# Capture
# ---------------------------------------------------------------------------

def capture_step(run: BatchRun, case: BatchCase,
                 title: str = "", note: str = "",
                 capture_mode: str = "full_screen") -> EvidenceItem:
    """
    capture_mode: "full_screen" | "active_window"
    """
    step_no = repo.next_step_number(case.id)
    run_dir = _run_folder(run)
    images_dir, thumbs_dir = _case_media_dirs(run_dir, case.id)

    img_filename = image_name(step_no, title, preferred_image_suffix())
    thumb_filename = thumbnail_name(step_no)
    img_path = _unique_path(images_dir / img_filename)
    thumb_path = _unique_path(thumbs_dir / thumb_filename)

    window_title = ""
    monitor_index = _monitor_index()
    if capture_mode == "active_window":
        window_title = get_active_window_title()
        width, height = capture_active_window(img_path, fallback_monitor=monitor_index)
    else:
        width, height = capture_full_screen(img_path, monitor_index=monitor_index)
    generate_thumbnail(img_path, thumb_path)

    item = EvidenceItem(
        id=str(uuid.uuid4()),
        batch_case_id=case.id,
        step_number=step_no,
        title=title,
        note=note,
        image_path=str(img_path.relative_to(run_dir)),
        thumbnail_path=str(thumb_path.relative_to(run_dir)),
        active_window_title=window_title,
        screen_width=width,
        screen_height=height,
        captured_at=capture_timestamp(),
    )
    repo.create_evidence_item(item)
    repo.create_evidence_attachment(EvidenceAttachment(
        id=str(uuid.uuid4()),
        evidence_item_id=item.id,
        image_path=item.image_path,
        thumbnail_path=item.thumbnail_path,
        display_order=1,
        screen_width=width,
        screen_height=height,
        captured_at=item.captured_at,
    ))
    log.info("Step %d captured for case %s", step_no, case.id)
    return item


def capture_to_inbox(capture_mode: str = "full_screen") -> PendingCapture:
    inbox_dir = _inbox_root()
    stamp = capture_timestamp().replace(":", "").replace("-", "")
    images_dir = inbox_dir / "images"
    thumbs_dir = inbox_dir / "thumbs"
    img_path = images_dir / f"{stamp}{preferred_image_suffix()}"
    thumb_path = thumbs_dir / f"{stamp}_thumb.jpg"

    monitor_index = _monitor_index()
    if capture_mode == "active_window":
        width, height = capture_active_window(img_path, fallback_monitor=monitor_index)
    else:
        width, height = capture_full_screen(img_path, monitor_index=monitor_index)
    generate_thumbnail(img_path, thumb_path)

    return PendingCapture(
        image_path=str(img_path),
        thumbnail_path=str(thumb_path),
        screen_width=width,
        screen_height=height,
        captured_at=capture_timestamp(),
    )


def attach_pending_capture(
    pending: PendingCapture,
    run: BatchRun,
    case: BatchCase,
    title: str = "",
    note: str = "",
) -> EvidenceItem:
    step_no = repo.next_step_number(case.id)
    run_dir = _run_folder(run)
    images_dir, thumbs_dir = _case_media_dirs(run_dir, case.id)

    image_suffix = Path(pending.image_path).suffix or preferred_image_suffix()
    img_filename = image_name(step_no, title, image_suffix)
    thumb_filename = thumbnail_name(step_no)
    img_path = _unique_path(images_dir / img_filename)
    thumb_path = _unique_path(thumbs_dir / thumb_filename)

    images_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)
    shutil.move(pending.image_path, img_path)
    if Path(pending.thumbnail_path).exists():
        shutil.move(pending.thumbnail_path, thumb_path)

    item = EvidenceItem(
        id=str(uuid.uuid4()),
        batch_case_id=case.id,
        step_number=step_no,
        title=title,
        note=note,
        image_path=str(img_path.relative_to(run_dir)),
        thumbnail_path=str(thumb_path.relative_to(run_dir)),
        screen_width=pending.screen_width,
        screen_height=pending.screen_height,
        captured_at=pending.captured_at,
    )
    repo.create_evidence_item(item)
    repo.create_evidence_attachment(EvidenceAttachment(
        id=str(uuid.uuid4()),
        evidence_item_id=item.id,
        image_path=item.image_path,
        thumbnail_path=item.thumbnail_path,
        display_order=1,
        screen_width=pending.screen_width,
        screen_height=pending.screen_height,
        captured_at=pending.captured_at,
    ))
    log.info("Inbox capture attached as step %d for case %s", step_no, case.id)
    return item


def attach_additional_capture_to_step(
    pending: PendingCapture,
    run: BatchRun,
    item: EvidenceItem,
) -> EvidenceAttachment:
    run_dir = _run_folder(run)
    images_dir, thumbs_dir = _case_media_dirs(run_dir, item.batch_case_id)
    images_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    order = repo.next_attachment_order(item.id)
    base_title = item.title or f"step_{item.step_number:03d}"
    image_suffix = Path(pending.image_path).suffix or preferred_image_suffix()
    img_filename = image_name(item.step_number, f"{base_title}_{order}", image_suffix)
    thumb_filename = f"{item.step_number:03d}_{order:02d}_thumb.jpg"
    img_path = _unique_path(images_dir / img_filename)
    thumb_path = _unique_path(thumbs_dir / thumb_filename)

    shutil.move(pending.image_path, img_path)
    if Path(pending.thumbnail_path).exists():
        shutil.move(pending.thumbnail_path, thumb_path)

    attachment = EvidenceAttachment(
        id=str(uuid.uuid4()),
        evidence_item_id=item.id,
        image_path=str(img_path.relative_to(run_dir)),
        thumbnail_path=str(thumb_path.relative_to(run_dir)),
        display_order=order,
        screen_width=pending.screen_width,
        screen_height=pending.screen_height,
        captured_at=pending.captured_at,
    )
    repo.create_evidence_attachment(attachment)
    log.info("Additional screenshot %d attached to step %d", order, item.step_number)
    return attachment


def create_note_step(
    case: BatchCase,
    title: str,
    note: str,
) -> EvidenceItem:
    """Create a text-only evidence step with no screenshot."""
    step_no = repo.next_step_number(case.id)
    item = EvidenceItem(
        id=str(uuid.uuid4()),
        batch_case_id=case.id,
        step_number=step_no,
        title=title,
        note=note,
        image_path="",
        thumbnail_path="",
        captured_at=capture_timestamp(),
    )
    repo.create_evidence_item(item)
    log.info("Note step %d created for case %s", step_no, case.id)
    return item


def clipboard_to_inbox() -> PendingCapture:
    """Read the current clipboard image and stage it as a pending capture."""
    inbox_dir = _inbox_root()
    stamp = capture_timestamp().replace(":", "").replace("-", "")
    images_dir = inbox_dir / "images"
    thumbs_dir = inbox_dir / "thumbs"
    img_path = images_dir / f"{stamp}{preferred_image_suffix()}"
    thumb_path = thumbs_dir / f"{stamp}_thumb.jpg"

    width, height = capture_from_clipboard(img_path)
    generate_thumbnail(img_path, thumb_path)
    return PendingCapture(
        image_path=str(img_path),
        thumbnail_path=str(thumb_path),
        screen_width=width,
        screen_height=height,
        captured_at=capture_timestamp(),
    )


def retake_step_image(
    run: BatchRun,
    item: EvidenceItem,
    pending: PendingCapture,
) -> EvidenceItem:
    """Replace the primary screenshot for an evidence step in-place, preserving title/note."""
    run_dir = _run_folder(run)
    img_path = run_dir / item.image_path
    thumb_path = run_dir / item.thumbnail_path

    img_path.parent.mkdir(parents=True, exist_ok=True)
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pending.image_path, img_path)
    shutil.copy2(pending.thumbnail_path, thumb_path)
    Path(pending.image_path).unlink(missing_ok=True)
    Path(pending.thumbnail_path).unlink(missing_ok=True)

    new_ts = pending.captured_at
    repo.update_evidence_image_fields(
        item.id,
        item.image_path,
        item.thumbnail_path,
        pending.screen_width,
        pending.screen_height,
        new_ts,
    )
    # Keep the first attachment in sync
    attachments = repo.list_attachments_for_evidence_item(item.id)
    first = next((a for a in attachments if a.display_order == 1), None)
    if first:
        repo.update_evidence_attachment_fields(
            first.id,
            item.image_path,
            item.thumbnail_path,
            pending.screen_width,
            pending.screen_height,
            new_ts,
        )
    log.info("Step %d image retaken for item %s", item.step_number, item.id)
    return repo.get_evidence_item(item.id) or item


def retake_step_attachment(
    run: BatchRun,
    item: EvidenceItem,
    attachment: EvidenceAttachment,
    pending: PendingCapture,
) -> EvidenceItem:
    """Replace one screenshot attachment in-place, preserving the step text."""
    run_dir = _run_folder(run)
    img_path = run_dir / attachment.image_path
    thumb_path = run_dir / attachment.thumbnail_path

    img_path.parent.mkdir(parents=True, exist_ok=True)
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pending.image_path, img_path)
    shutil.copy2(pending.thumbnail_path, thumb_path)
    Path(pending.image_path).unlink(missing_ok=True)
    Path(pending.thumbnail_path).unlink(missing_ok=True)

    new_ts = pending.captured_at
    repo.update_evidence_attachment_fields(
        attachment.id,
        attachment.image_path,
        attachment.thumbnail_path,
        pending.screen_width,
        pending.screen_height,
        new_ts,
    )
    if attachment.display_order == 1:
        repo.update_evidence_image_fields(
            item.id,
            attachment.image_path,
            attachment.thumbnail_path,
            pending.screen_width,
            pending.screen_height,
            new_ts,
        )
    log.info("Shot %d retaken for item %s", attachment.display_order, item.id)
    return repo.get_evidence_item(item.id) or item


def delete_evidence_step(run: BatchRun, item: EvidenceItem) -> None:
    """Delete a step and its media files, then compact step numbering."""
    run_dir = _run_folder(run)
    for attachment in item.attachments:
        for rel_path in (attachment.image_path, attachment.thumbnail_path):
            if rel_path:
                try:
                    (run_dir / rel_path).unlink(missing_ok=True)
                except Exception:
                    log.debug("Could not delete evidence media: %s", rel_path)
    repo.delete_evidence_item(item.id)
    repo.renumber_evidence(item.batch_case_id)


def delete_step_attachment(run: BatchRun, item: EvidenceItem, attachment: EvidenceAttachment) -> EvidenceItem | None:
    """Delete one screenshot from a step and keep the remaining attachment order compact."""
    run_dir = _run_folder(run)
    for rel_path in (attachment.image_path, attachment.thumbnail_path):
        if rel_path:
            try:
                (run_dir / rel_path).unlink(missing_ok=True)
            except Exception:
                log.debug("Could not delete attachment media: %s", rel_path)

    repo.delete_evidence_attachment(attachment.id)
    repo.renumber_attachments(item.id)
    remaining = repo.list_attachments_for_evidence_item(item.id)
    if not remaining:
        repo.delete_evidence_item(item.id)
        repo.renumber_evidence(item.batch_case_id)
        return None

    first = remaining[0]
    repo.update_evidence_image_fields(
        item.id,
        first.image_path,
        first.thumbnail_path,
        first.screen_width,
        first.screen_height,
        first.captured_at,
    )
    return repo.get_evidence_item(item.id)


def delete_case(run: BatchRun, case: BatchCase) -> None:
    """Delete a case, its evidence files, and compact case order."""
    for item in repo.list_evidence_for_case(case.id):
        delete_evidence_step(run, item)
    repo.delete_batch_case(case.id)
    repo.renumber_cases(run.id)


def apply_crop_to_pending_capture(
    pending: PendingCapture,
    crop_rect: tuple[int, int, int, int],
) -> PendingCapture:
    width, height = crop_image(Path(pending.image_path), Path(pending.thumbnail_path), crop_rect)
    pending.screen_width = width
    pending.screen_height = height
    return pending


def discard_pending_capture(pending: PendingCapture) -> None:
    for path in [pending.image_path, pending.thumbnail_path]:
        try:
            Path(path).unlink(missing_ok=True)
        except Exception:
            log.debug("Could not delete temporary capture: %s", path)


# ---------------------------------------------------------------------------
# Recovery
# ---------------------------------------------------------------------------

def find_incomplete_runs() -> list[BatchRun]:
    active = repo.list_batch_runs(status="active")
    paused = repo.list_batch_runs(status="paused")
    return active + paused


def purge_old_completed_runs(days: int = 60) -> int:
    cutoff = datetime.utcnow() - timedelta(days=max(1, days))
    purged = 0
    for run in repo.list_batch_runs():
        if run.status not in {"completed", "abandoned"}:
            continue
        try:
            timestamp = datetime.fromisoformat(run.updated_at or run.created_at)
        except ValueError:
            continue
        if timestamp > cutoff:
            continue
        if run.output_root:
            try:
                shutil.rmtree(run.output_root, ignore_errors=True)
            except Exception as exc:
                log.warning("Could not purge run folder %s: %s", run.output_root, exc)
        repo.delete_batch_run(run.id)
        purged += 1
    if purged:
        log.info("Purged %d completed run(s) older than %d days", purged, days)
    return purged
