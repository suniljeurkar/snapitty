import zipfile
from pathlib import Path

from PIL import Image

from src.models import EvidenceAttachment, EvidenceItem
from src.services import session_service as session
from src.services.export_service import run_export
from src.storage import repositories as repo
from src.storage.db import init_db, set_db_path


def _init_temp_app(tmp_path: Path) -> None:
    set_db_path(tmp_path / "data" / "snapitty.db")
    init_db()
    repo.set_setting("output_root", str(tmp_path / "runs"))
    repo.set_setting("naming_split", "{jira_id}_{case_id}_{short_title}")
    repo.set_setting("naming_combined", "{jira_id}_{jira_short_name}")


def _add_smoke_evidence(run, case) -> None:
    run_dir = Path(run.output_root)
    image_path = run_dir / "images" / "case_smoke" / "001_smoke.png"
    thumb_path = run_dir / "thumbs" / "case_smoke" / "001_thumb.jpg"
    image_path.parent.mkdir(parents=True, exist_ok=True)
    thumb_path.parent.mkdir(parents=True, exist_ok=True)

    Image.new("RGB", (640, 360), (60, 120, 200)).save(image_path)
    Image.new("RGB", (320, 180), (60, 120, 200)).save(thumb_path)

    rel_image = str(image_path.relative_to(run_dir))
    rel_thumb = str(thumb_path.relative_to(run_dir))
    item = repo.create_evidence_item(
        EvidenceItem(
            id="",
            batch_case_id=case.id,
            step_number=1,
            title="Smoke screenshot",
            note="Generated smoke test image",
            image_path=rel_image,
            thumbnail_path=rel_thumb,
            screen_width=640,
            screen_height=360,
        )
    )
    repo.create_evidence_attachment(
        EvidenceAttachment(
            id="",
            evidence_item_id=item.id,
            image_path=rel_image,
            thumbnail_path=rel_thumb,
            display_order=1,
            screen_width=640,
            screen_height=360,
        )
    )
    image_path_2 = run_dir / "images" / "case_smoke" / "001_smoke_02.png"
    thumb_path_2 = run_dir / "thumbs" / "case_smoke" / "001_02_thumb.jpg"
    Image.new("RGB", (640, 360), (200, 120, 60)).save(image_path_2)
    Image.new("RGB", (320, 180), (200, 120, 60)).save(thumb_path_2)
    repo.create_evidence_attachment(
        EvidenceAttachment(
            id="",
            evidence_item_id=item.id,
            image_path=str(image_path_2.relative_to(run_dir)),
            thumbnail_path=str(thumb_path_2.relative_to(run_dir)),
            display_order=2,
            screen_width=640,
            screen_height=360,
        )
    )


def test_split_combined_and_hybrid_exports_create_outputs(tmp_path):
    _init_temp_app(tmp_path)
    run = session.start_batch_run(
        jira_id="QA-123",
        jira_name="Export Smoke",
        export_mode="hybrid",
    )
    case = session.add_test_cases(
        run.id,
        [
            {
                "execution_order": 1,
                "test_case_id": "TC-001",
                "test_case_name": "Login happy path",
            }
        ],
    )[0]
    _add_smoke_evidence(run, case)

    split = run_export(run, mode="split")
    assert split.status == "done"
    split_dir = Path(split.output_path)
    assert split_dir.is_dir()
    assert list(split_dir.glob("*.docx"))

    combined = run_export(run, mode="combined")
    assert combined.status == "done"
    combined_path = Path(combined.output_path)
    assert combined_path.is_file()
    with zipfile.ZipFile(combined_path) as archive:
        media = [name for name in archive.namelist() if name.startswith("word/media/")]
    assert len(media) >= 2

    hybrid = run_export(run, mode="hybrid")
    assert hybrid.status == "done"
    zip_path = Path(hybrid.output_path)
    assert zip_path.is_file()
    with zipfile.ZipFile(zip_path) as archive:
        names = archive.namelist()
    assert any(name.endswith(".docx") for name in names)
