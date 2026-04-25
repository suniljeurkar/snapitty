"""
CRUD operations for all domain entities.
Each function accepts or returns plain dataclass instances.
"""
import sqlite3
import uuid
from datetime import UTC, datetime
from typing import Optional

from .db import get_connection
from ..models import BatchRun, BatchCase, EvidenceItem, EvidenceAttachment, ExportJob


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _uuid() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# BatchRun
# ---------------------------------------------------------------------------

def create_batch_run(run: BatchRun) -> BatchRun:
    if not run.id:
        run.id = _uuid()
    run.created_at = run.updated_at = _now()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO batch_run
               (id, jira_id, jira_name, release_sprint, build_number, app_module,
                environment, facility, tester_name, export_mode, naming_format,
                output_root, status, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (run.id, run.jira_id, run.jira_name, run.release_sprint, run.build_number,
             run.app_module, run.environment, run.facility, run.tester_name,
             run.export_mode, run.naming_format, run.output_root, run.status,
             run.created_at, run.updated_at),
        )
    return run


def get_batch_run(run_id: str) -> Optional[BatchRun]:
    conn = get_connection()
    row = conn.execute("SELECT * FROM batch_run WHERE id=?", (run_id,)).fetchone()
    conn.close()
    return _row_to_run(row) if row else None


def list_batch_runs(status: str | None = None) -> list[BatchRun]:
    conn = get_connection()
    if status:
        rows = conn.execute(
            "SELECT * FROM batch_run WHERE status=? ORDER BY created_at DESC", (status,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM batch_run ORDER BY created_at DESC"
        ).fetchall()
    conn.close()
    return [_row_to_run(r) for r in rows]


def list_recent_batch_runs(limit: int = 8) -> list[BatchRun]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM batch_run ORDER BY updated_at DESC, created_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [_row_to_run(r) for r in rows]


def has_successful_export(run_id: str) -> bool:
    conn = get_connection()
    row = conn.execute(
        "SELECT 1 FROM export_job WHERE batch_run_id=? AND status='done' LIMIT 1",
        (run_id,),
    ).fetchone()
    conn.close()
    return bool(row)


def get_successful_export_run_ids(run_ids: list[str]) -> set[str]:
    """Return the subset of run_ids that have at least one successful export."""
    if not run_ids:
        return set()
    placeholders = ",".join("?" for _ in run_ids)
    conn = get_connection()
    rows = conn.execute(
        f"SELECT DISTINCT batch_run_id FROM export_job WHERE batch_run_id IN ({placeholders}) AND status='done'",
        run_ids,
    ).fetchall()
    conn.close()
    return {row["batch_run_id"] for row in rows}


def get_run_stats(run_ids: list[str]) -> dict[str, dict]:
    """Return case/done/shot counts for each run in one query."""
    if not run_ids:
        return {}
    placeholders = ",".join("?" for _ in run_ids)
    conn = get_connection()
    rows = conn.execute(
        f"""SELECT bc.batch_run_id,
               COUNT(DISTINCT bc.id)                                       AS case_count,
               SUM(CASE WHEN bc.status='done' THEN 1 ELSE 0 END)          AS done_count,
               COUNT(DISTINCT ea.id)                                       AS shot_count
            FROM batch_case bc
            LEFT JOIN evidence_item ei ON ei.batch_case_id = bc.id
            LEFT JOIN evidence_attachment ea ON ea.evidence_item_id = ei.id
            WHERE bc.batch_run_id IN ({placeholders})
            GROUP BY bc.batch_run_id""",
        run_ids,
    ).fetchall()
    conn.close()
    result: dict[str, dict] = {
        rid: {"case_count": 0, "done_count": 0, "shot_count": 0} for rid in run_ids
    }
    for row in rows:
        result[row["batch_run_id"]] = {
            "case_count": row["case_count"],
            "done_count": row["done_count"],
            "shot_count": row["shot_count"],
        }
    return result


def update_batch_run_status(run_id: str, status: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE batch_run SET status=?, updated_at=? WHERE id=?",
            (status, _now(), run_id),
        )


def update_batch_run_field(run_id: str, field: str, value: str) -> None:
    allowed_fields = {"jira_name", "build_number", "environment"}
    if field not in allowed_fields:
        raise ValueError(f"Unsupported batch run field: {field}")
    with get_connection() as conn:
        conn.execute(
            f"UPDATE batch_run SET {field}=?, updated_at=? WHERE id=?",
            (value, _now(), run_id),
        )


def delete_batch_run(run_id: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM batch_run WHERE id=?", (run_id,))


def delete_batch_case(case_id: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM batch_case WHERE id=?", (case_id,))


def renumber_cases(run_id: str) -> None:
    cases = list_cases_for_run(run_id)
    with get_connection() as conn:
        for index, case in enumerate(cases, start=1):
            conn.execute(
                "UPDATE batch_case SET execution_order=?, updated_at=? WHERE id=?",
                (index, _now(), case.id),
            )


def _row_to_run(row: sqlite3.Row) -> BatchRun:
    return BatchRun(**dict(row))


# ---------------------------------------------------------------------------
# BatchCase
# ---------------------------------------------------------------------------

def create_batch_case(case: BatchCase) -> BatchCase:
    if not case.id:
        case.id = _uuid()
    case.created_at = case.updated_at = _now()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO batch_case
               (id, batch_run_id, execution_order, test_case_id, test_case_name,
                case_group, priority, preconditions, expected_result, tags, assignee,
                export_mode_override, status, outcome, notes, started_at, finished_at,
                created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (case.id, case.batch_run_id, case.execution_order, case.test_case_id,
             case.test_case_name, case.case_group, case.priority, case.preconditions,
             case.expected_result, case.tags, case.assignee, case.export_mode_override,
             case.status, case.outcome, case.notes, case.started_at, case.finished_at,
             case.created_at, case.updated_at),
        )
    return case


def get_batch_case(case_id: str) -> Optional[BatchCase]:
    conn = get_connection()
    row = conn.execute("SELECT * FROM batch_case WHERE id=?", (case_id,)).fetchone()
    conn.close()
    return _row_to_case(row) if row else None


def list_cases_for_run(run_id: str) -> list[BatchCase]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM batch_case WHERE batch_run_id=? ORDER BY execution_order",
        (run_id,),
    ).fetchall()
    conn.close()
    return [_row_to_case(r) for r in rows]


def update_case_status(case_id: str, status: str, outcome: str = "") -> None:
    now = _now()
    with get_connection() as conn:
        if status == "in_progress":
            conn.execute(
                "UPDATE batch_case SET status=?, started_at=?, updated_at=? WHERE id=?",
                (status, now, now, case_id),
            )
        elif status in ("done", "skipped", "blocked"):
            conn.execute(
                "UPDATE batch_case SET status=?, outcome=?, finished_at=?, updated_at=? WHERE id=?",
                (status, outcome, now, now, case_id),
            )
        else:
            conn.execute(
                "UPDATE batch_case SET status=?, updated_at=? WHERE id=?",
                (status, now, case_id),
            )


def reorder_cases(run_id: str, ordered_ids: list[str]) -> None:
    with get_connection() as conn:
        for idx, case_id in enumerate(ordered_ids, start=1):
            conn.execute(
                "UPDATE batch_case SET execution_order=?, updated_at=? WHERE id=? AND batch_run_id=?",
                (idx, _now(), case_id, run_id),
            )


def _row_to_case(row: sqlite3.Row) -> BatchCase:
    return BatchCase(**dict(row))


# ---------------------------------------------------------------------------
# EvidenceItem
# ---------------------------------------------------------------------------

def create_evidence_item(item: EvidenceItem) -> EvidenceItem:
    if not item.id:
        item.id = _uuid()
    item.created_at = item.updated_at = _now()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO evidence_item
               (id, batch_case_id, step_number, title, note, image_path, thumbnail_path,
                active_window_title, screen_width, screen_height, captured_at,
                created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (item.id, item.batch_case_id, item.step_number, item.title, item.note,
             item.image_path, item.thumbnail_path, item.active_window_title,
             item.screen_width, item.screen_height, item.captured_at,
             item.created_at, item.updated_at),
        )
    return item


def list_evidence_for_case(case_id: str) -> list[EvidenceItem]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM evidence_item WHERE batch_case_id=? ORDER BY step_number",
        (case_id,),
    ).fetchall()
    conn.close()
    items = [_row_to_evidence(r) for r in rows]
    attachments_by_item = list_attachments_for_evidence_items([item.id for item in items])
    for item in items:
        item.attachments = attachments_by_item.get(item.id, [])
        if not item.attachments and item.image_path:
            item.attachments = [
                EvidenceAttachment(
                    id=f"legacy-{item.id}",
                    evidence_item_id=item.id,
                    image_path=item.image_path,
                    thumbnail_path=item.thumbnail_path,
                    display_order=1,
                    screen_width=item.screen_width,
                    screen_height=item.screen_height,
                    captured_at=item.captured_at,
                    created_at=item.created_at,
                )
            ]
    return items


def get_evidence_item(item_id: str) -> Optional[EvidenceItem]:
    conn = get_connection()
    row = conn.execute("SELECT * FROM evidence_item WHERE id=?", (item_id,)).fetchone()
    conn.close()
    if not row:
        return None
    item = _row_to_evidence(row)
    item.attachments = list_attachments_for_evidence_item(item.id)
    if not item.attachments and item.image_path:
        item.attachments = [
            EvidenceAttachment(
                id=f"legacy-{item.id}",
                evidence_item_id=item.id,
                image_path=item.image_path,
                thumbnail_path=item.thumbnail_path,
                display_order=1,
                screen_width=item.screen_width,
                screen_height=item.screen_height,
                captured_at=item.captured_at,
                created_at=item.created_at,
            )
        ]
    return item


def update_evidence_title(item_id: str, title: str, note: str = "") -> None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE evidence_item SET title=?, note=?, updated_at=? WHERE id=?",
            (title, note, _now(), item_id),
        )


def update_evidence_image_fields(
    item_id: str,
    image_path: str,
    thumbnail_path: str,
    screen_width: int,
    screen_height: int,
    captured_at: str,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """UPDATE evidence_item
               SET image_path=?, thumbnail_path=?, screen_width=?, screen_height=?,
                   captured_at=?, updated_at=?
               WHERE id=?""",
            (
                image_path, thumbnail_path, screen_width, screen_height,
                captured_at, _now(), item_id,
            ),
        )


def delete_evidence_item(item_id: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM evidence_item WHERE id=?", (item_id,))


def renumber_evidence(case_id: str) -> None:
    items = list_evidence_for_case(case_id)
    with get_connection() as conn:
        for index, item in enumerate(items, start=1):
            conn.execute(
                "UPDATE evidence_item SET step_number=?, updated_at=? WHERE id=?",
                (index, _now(), item.id),
            )


def reorder_evidence(case_id: str, ordered_ids: list[str]) -> None:
    with get_connection() as conn:
        for idx, item_id in enumerate(ordered_ids, start=1):
            conn.execute(
                "UPDATE evidence_item SET step_number=?, updated_at=? WHERE id=? AND batch_case_id=?",
                (idx, _now(), item_id, case_id),
            )


def next_step_number(case_id: str) -> int:
    conn = get_connection()
    row = conn.execute(
        "SELECT COALESCE(MAX(step_number), 0) + 1 FROM evidence_item WHERE batch_case_id=?",
        (case_id,),
    ).fetchone()
    conn.close()
    return row[0] if row else 1


def _row_to_evidence(row: sqlite3.Row) -> EvidenceItem:
    return EvidenceItem(**dict(row))


# ---------------------------------------------------------------------------
# EvidenceAttachment
# ---------------------------------------------------------------------------

def create_evidence_attachment(attachment: EvidenceAttachment) -> EvidenceAttachment:
    if not attachment.id:
        attachment.id = _uuid()
    attachment.created_at = _now()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO evidence_attachment
               (id, evidence_item_id, image_path, thumbnail_path, display_order,
                screen_width, screen_height, captured_at, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                attachment.id, attachment.evidence_item_id, attachment.image_path,
                attachment.thumbnail_path, attachment.display_order,
                attachment.screen_width, attachment.screen_height,
                attachment.captured_at, attachment.created_at,
            ),
        )
    return attachment


def list_attachments_for_evidence_item(evidence_item_id: str) -> list[EvidenceAttachment]:
    return list_attachments_for_evidence_items([evidence_item_id]).get(evidence_item_id, [])


def list_attachments_for_evidence_items(evidence_item_ids: list[str]) -> dict[str, list[EvidenceAttachment]]:
    if not evidence_item_ids:
        return {}
    placeholders = ",".join("?" for _ in evidence_item_ids)
    conn = get_connection()
    rows = conn.execute(
        f"""SELECT * FROM evidence_attachment
            WHERE evidence_item_id IN ({placeholders})
            ORDER BY evidence_item_id, display_order""",
        evidence_item_ids,
    ).fetchall()
    conn.close()
    grouped: dict[str, list[EvidenceAttachment]] = {item_id: [] for item_id in evidence_item_ids}
    for row in rows:
        attachment = _row_to_attachment(row)
        grouped.setdefault(attachment.evidence_item_id, []).append(attachment)
    return grouped


def next_attachment_order(evidence_item_id: str) -> int:
    conn = get_connection()
    row = conn.execute(
        "SELECT COALESCE(MAX(display_order), 0) + 1 FROM evidence_attachment WHERE evidence_item_id=?",
        (evidence_item_id,),
    ).fetchone()
    conn.close()
    return row[0] if row else 1


def update_evidence_attachment_fields(
    attachment_id: str,
    image_path: str,
    thumbnail_path: str,
    screen_width: int,
    screen_height: int,
    captured_at: str,
) -> None:
    with get_connection() as conn:
        conn.execute(
            """UPDATE evidence_attachment
               SET image_path=?, thumbnail_path=?, screen_width=?, screen_height=?, captured_at=?
               WHERE id=?""",
            (
                image_path, thumbnail_path, screen_width, screen_height,
                captured_at, attachment_id,
            ),
        )


def delete_evidence_attachment(attachment_id: str) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM evidence_attachment WHERE id=?", (attachment_id,))


def renumber_attachments(evidence_item_id: str) -> None:
    attachments = list_attachments_for_evidence_item(evidence_item_id)
    with get_connection() as conn:
        for index, attachment in enumerate(attachments, start=1):
            conn.execute(
                "UPDATE evidence_attachment SET display_order=? WHERE id=?",
                (index, attachment.id),
            )


def _row_to_attachment(row: sqlite3.Row) -> EvidenceAttachment:
    return EvidenceAttachment(**dict(row))


# ---------------------------------------------------------------------------
# ExportJob
# ---------------------------------------------------------------------------

def create_export_job(job: ExportJob) -> ExportJob:
    if not job.id:
        job.id = _uuid()
    job.created_at = _now()
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO export_job
               (id, batch_run_id, export_mode, output_path, status, error_msg,
                created_at, completed_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (job.id, job.batch_run_id, job.export_mode, job.output_path,
             job.status, job.error_msg, job.created_at, job.completed_at),
        )
    return job


def update_export_job(job_id: str, status: str, output_path: str = "",
                      error_msg: str = "") -> None:
    now = _now()
    completed_at = now if status in ("done", "failed") else None
    with get_connection() as conn:
        conn.execute(
            """UPDATE export_job SET status=?, output_path=?, error_msg=?,
               completed_at=? WHERE id=?""",
            (status, output_path, error_msg, completed_at, job_id),
        )


# ---------------------------------------------------------------------------
# App settings
# ---------------------------------------------------------------------------

def get_setting(key: str, default: str = "") -> str:
    conn = get_connection()
    row = conn.execute("SELECT value FROM app_setting WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO app_setting(key, value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )


# ---------------------------------------------------------------------------
# Lookup values (autocomplete)
# ---------------------------------------------------------------------------

def upsert_lookup(category: str, value: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO lookup_value(category, value, used_count) VALUES(?,?,1)
               ON CONFLICT(category, value) DO UPDATE SET used_count=used_count+1""",
            (category, value),
        )


def list_lookups(category: str) -> list[str]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT value FROM lookup_value WHERE category=? ORDER BY used_count DESC, value",
        (category,),
    ).fetchall()
    conn.close()
    return [r["value"] for r in rows]
