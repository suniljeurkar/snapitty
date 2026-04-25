"""
Export orchestration — delegates to the DOCX exporter and packages hybrid output.
"""
import logging
import uuid
import zipfile
from pathlib import Path

from ..models import BatchRun, ExportJob
from ..storage import repositories as repo
from ..exporters.docx_exporter import DocxExporter
from ..utils.paths import default_exports_root
from ..utils.file_naming import (
    split_docx_name, combined_docx_name, hybrid_zip_name
)
from ..utils.sanitize import sanitize_filename

log = logging.getLogger(__name__)


def _exports_root(run: BatchRun, export_root: str = "") -> Path:
    if export_root:
        base = Path(export_root)
    elif repo.get_setting("export_root", "").strip():
        base = Path(repo.get_setting("export_root", "").strip())
    else:
        base = default_exports_root()
    p = base
    p.mkdir(parents=True, exist_ok=True)
    return p


def _unique_output_path(path: Path) -> Path:
    if not path.exists():
        return path
    for index in range(2, 1000):
        candidate = path.with_name(f"{path.stem}_{index:02d}{path.suffix}")
        if not candidate.exists():
            return candidate
    return path.with_name(f"{path.stem}_{uuid.uuid4().hex[:8]}{path.suffix}")


def _docx_name_from_template(template: str, context: dict[str, str], fallback: str) -> str:
    if not template:
        return fallback
    try:
        rendered = template.format(**context).strip()
    except (KeyError, IndexError, ValueError):
        return fallback
    if not rendered:
        return fallback
    if rendered.lower().endswith(".docx"):
        rendered = rendered[:-5]
    safe = sanitize_filename(rendered, max_len=150).strip("._")
    return f"{safe}.docx" if safe else fallback


def _split_output_name(run: BatchRun, case) -> str:
    fallback = split_docx_name(run.jira_id, case.display_id, case.test_case_name)
    context = {
        "jira_id": run.jira_id,
        "jira_name": run.jira_name,
        "jira_short_name": run.jira_name[:50],
        "case_id": case.display_id,
        "case_name": case.test_case_name,
        "short_title": case.test_case_name[:40],
        "priority": case.priority,
        "group": case.case_group,
    }
    return _docx_name_from_template(
        repo.get_setting("naming_split", "").strip(),
        context,
        fallback,
    )


def _combined_output_name(run: BatchRun) -> str:
    fallback = combined_docx_name(run.jira_id, run.jira_name)
    context = {
        "jira_id": run.jira_id,
        "jira_name": run.jira_name,
        "jira_short_name": run.jira_name[:50],
        "build_number": run.build_number,
        "environment": run.environment,
    }
    return _docx_name_from_template(
        repo.get_setting("naming_combined", "").strip(),
        context,
        fallback,
    )


def run_export(run: BatchRun, mode: str | None = None, export_root: str = "") -> ExportJob:
    mode = mode or run.export_mode
    job = ExportJob(
        id=str(uuid.uuid4()),
        batch_run_id=run.id,
        export_mode=mode,
    )
    repo.create_export_job(job)
    repo.update_export_job(job.id, "running")

    try:
        exporter = DocxExporter(run)
        output_path = _do_export(run, mode, exporter, export_root)
        repo.update_export_job(job.id, "done", output_path=str(output_path))
        job.status = "done"
        job.output_path = str(output_path)
        log.info("Export complete: %s -> %s", mode, output_path)
    except Exception as exc:
        log.error("Export failed: %s", exc)
        repo.update_export_job(job.id, "failed", error_msg=str(exc))
        job.status = "failed"
        job.error_msg = str(exc)

    return job


def _do_export(run: BatchRun, mode: str, exporter: DocxExporter, export_root: str = "") -> Path:
    exports_dir = _exports_root(run, export_root)
    cases = repo.list_cases_for_run(run.id)

    if mode == "split":
        out_dir = exports_dir / "split"
        out_dir.mkdir(exist_ok=True)
        for case in cases:
            items = repo.list_evidence_for_case(case.id)
            fname = _split_output_name(run, case)
            out_path = _unique_output_path(out_dir / fname)
            exporter.export_case(case, items, out_path)
        return out_dir

    elif mode == "combined":
        out_dir = exports_dir / "combined"
        out_dir.mkdir(exist_ok=True)
        fname = _combined_output_name(run)
        out_path = _unique_output_path(out_dir / fname)
        all_items = {
            case.id: repo.list_evidence_for_case(case.id) for case in cases
        }
        exporter.export_combined(cases, all_items, out_path)
        return out_path

    elif mode == "hybrid":
        # Both split + combined, packaged as zip
        split_dir = exports_dir / "hybrid_split"
        split_dir.mkdir(exist_ok=True)
        for case in cases:
            items = repo.list_evidence_for_case(case.id)
            fname = _split_output_name(run, case)
            exporter.export_case(case, items, _unique_output_path(split_dir / fname))

        combined_fname = _combined_output_name(run)
        combined_path = _unique_output_path(exports_dir / combined_fname)
        all_items = {
            case.id: repo.list_evidence_for_case(case.id) for case in cases
        }
        exporter.export_combined(cases, all_items, combined_path)

        zip_name = hybrid_zip_name(run.jira_id)
        zip_path = _unique_output_path(exports_dir / zip_name)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(combined_path, f"docs/{combined_path.name}")
            for f in split_dir.iterdir():
                zf.write(f, f"docs/split/{f.name}")
        return zip_path

    else:
        raise ValueError(f"Unknown export mode: {mode}")
