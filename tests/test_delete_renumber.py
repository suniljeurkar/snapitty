from pathlib import Path

from src.models import EvidenceAttachment, EvidenceItem
from src.services import session_service as session
from src.storage import repositories as repo
from src.storage.db import init_db, set_db_path


def _init_temp_app(tmp_path: Path) -> None:
    set_db_path(tmp_path / "data" / "snapitty.db")
    init_db()
    repo.set_setting("output_root", str(tmp_path / "runs"))


def test_deleting_middle_step_renumbers_remaining_steps(tmp_path):
    _init_temp_app(tmp_path)
    run = session.start_batch_run(jira_id="QA-123", jira_name="Delete Smoke")
    case = session.add_test_cases(
        run.id,
        [{"execution_order": 1, "test_case_id": "TC-001", "test_case_name": "Case"}],
    )[0]
    for step_number in range(1, 4):
        repo.create_evidence_item(
            EvidenceItem(
                id="",
                batch_case_id=case.id,
                step_number=step_number,
                title=f"Step {step_number}",
            )
        )

    middle = repo.list_evidence_for_case(case.id)[1]
    session.delete_evidence_step(run, middle)

    remaining = repo.list_evidence_for_case(case.id)
    assert [item.title for item in remaining] == ["Step 1", "Step 3"]
    assert [item.step_number for item in remaining] == [1, 2]


def test_deleting_case_renumbers_remaining_cases(tmp_path):
    _init_temp_app(tmp_path)
    run = session.start_batch_run(jira_id="QA-123", jira_name="Delete Case Smoke")
    cases = session.add_test_cases(
        run.id,
        [
            {"execution_order": 1, "test_case_id": "TC-001", "test_case_name": "One"},
            {"execution_order": 2, "test_case_id": "TC-002", "test_case_name": "Two"},
            {"execution_order": 3, "test_case_id": "TC-003", "test_case_name": "Three"},
        ],
    )

    session.delete_case(run, cases[1])

    remaining = repo.list_cases_for_run(run.id)
    assert [case.test_case_id for case in remaining] == ["TC-001", "TC-003"]
    assert [case.execution_order for case in remaining] == [1, 2]


def test_deleting_first_shot_promotes_next_attachment(tmp_path):
    _init_temp_app(tmp_path)
    run = session.start_batch_run(jira_id="QA-123", jira_name="Delete Shot Smoke")
    case = session.add_test_cases(
        run.id,
        [{"execution_order": 1, "test_case_id": "TC-001", "test_case_name": "Case"}],
    )[0]
    item = repo.create_evidence_item(
        EvidenceItem(
            id="",
            batch_case_id=case.id,
            step_number=1,
            title="Step",
            image_path="case/a.png",
            thumbnail_path="case/a_thumb.jpg",
        )
    )
    first = repo.create_evidence_attachment(
        EvidenceAttachment(
            id="",
            evidence_item_id=item.id,
            image_path="case/a.png",
            thumbnail_path="case/a_thumb.jpg",
            display_order=1,
            screen_width=100,
            screen_height=80,
            captured_at="2026-04-25T10:00:00",
        )
    )
    repo.create_evidence_attachment(
        EvidenceAttachment(
            id="",
            evidence_item_id=item.id,
            image_path="case/b.png",
            thumbnail_path="case/b_thumb.jpg",
            display_order=2,
            screen_width=200,
            screen_height=160,
            captured_at="2026-04-25T10:01:00",
        )
    )

    updated = session.delete_step_attachment(run, repo.get_evidence_item(item.id), first)

    assert updated is not None
    assert updated.image_path == "case/b.png"
    assert updated.thumbnail_path == "case/b_thumb.jpg"
    assert [(a.image_path, a.display_order) for a in updated.attachments] == [("case/b.png", 1)]
