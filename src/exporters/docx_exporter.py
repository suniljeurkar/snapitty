"""
Word document export engine.
Generates split (per-case) and combined (all-cases) DOCX files from stored evidence.
"""
import logging
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from ..models import BatchRun, BatchCase, EvidenceItem
from ..storage import repositories as repo

log = logging.getLogger(__name__)

MAX_IMG_WIDTH = Inches(5.5)


class DocxExporter:
    def __init__(self, run: BatchRun):
        self.run = run
        self.show_times = repo.get_setting("show_capture_times_export", "false") == "true"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def export_case(self, case: BatchCase, items: list[EvidenceItem],
                    out_path: Path) -> None:
        doc = Document()
        self._apply_styles(doc)
        self._add_cover(doc)
        self._add_case_section(doc, case, items)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path))
        log.info("Split export saved: %s", out_path)

    def export_combined(self, cases: list[BatchCase],
                        items_by_case: dict[str, list[EvidenceItem]],
                        out_path: Path) -> None:
        doc = Document()
        self._apply_styles(doc)
        self._add_cover(doc)
        for index, case in enumerate(cases):
            self._add_case_section(doc, case, items_by_case.get(case.id, []))
            if index < len(cases) - 1:
                doc.add_page_break()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out_path))
        log.info("Combined export saved: %s", out_path)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _apply_styles(self, doc: Document) -> None:
        style = doc.styles["Normal"]
        font = style.font
        font.name = "Calibri"
        font.size = Pt(11)

    def _add_cover(self, doc: Document) -> None:
        run = self.run
        doc.add_heading("Test Evidence Report", level=0)

        table = doc.add_table(rows=0, cols=2)
        table.style = "Table Grid"

        def row(label: str, value: str) -> None:
            cells = table.add_row().cells
            cells[0].text = label
            cells[1].text = value or "—"

        row("Jira Ticket", f"{run.jira_id}  {run.jira_name}".strip())
        row("Build", run.build_number)
        row("Environment", run.environment)
        row("Facility / Store", run.facility)
        row("Module", run.app_module)
        row("Release / Sprint", run.release_sprint)
        row("Tester", run.tester_name)
        row("Export Mode", run.export_mode)
        generated_format = "%Y-%m-%d %H:%M" if self.show_times else "%Y-%m-%d"
        row("Generated", datetime.now().strftime(generated_format))

        doc.add_paragraph()

    def _add_case_section(self, doc: Document, case: BatchCase,
                          items: list[EvidenceItem]) -> None:
        doc.add_heading(
            f"{case.display_id} — {case.test_case_name}", level=1
        )

        # Case metadata table
        table = doc.add_table(rows=0, cols=2)
        table.style = "Table Grid"

        def meta(label: str, value: str) -> None:
            cells = table.add_row().cells
            cells[0].text = label
            cells[1].text = value or "—"

        meta("Status", case.status.title())
        meta("Outcome", case.outcome.title() if case.outcome else "—")
        meta("Priority", case.priority)
        meta("Group", case.case_group)
        meta("Expected Result", case.expected_result)
        if case.notes:
            meta("Notes", case.notes)

        doc.add_paragraph()

        if not items:
            doc.add_paragraph("No evidence captured for this case.")
            return

        doc.add_heading("Evidence Steps", level=2)

        for item in items:
            self._add_evidence_block(doc, item)

    def _add_evidence_block(self, doc: Document, item: EvidenceItem) -> None:
        # Step heading
        p = doc.add_paragraph()
        run = p.add_run(f"Step {item.step_number:03d}  —  {item.display_title}")
        run.bold = True

        # Timestamp + window info
        meta_parts = []
        if self.show_times:
            meta_parts.append(f"Captured: {item.captured_at[:19].replace('T', ' ')}")
        if item.active_window_title:
            meta_parts.append(f"Window: {item.active_window_title}")
        if meta_parts:
            doc.add_paragraph("  |  ".join(meta_parts)).style = "Caption"

        attachments = item.attachments or []
        if not attachments and item.image_path:
            attachments = [item]

        for idx, attachment in enumerate(attachments, start=1):
            rel_path = getattr(attachment, "image_path", "")
            if not rel_path:
                continue
            img_path = self._resolve_image(rel_path)
            if img_path and img_path.exists():
                try:
                    doc.add_picture(str(img_path), width=MAX_IMG_WIDTH)
                    last_para = doc.paragraphs[-1]
                    last_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    if len(attachments) > 1:
                        doc.add_paragraph(f"Snap {idx}").style = "Caption"
                except Exception as exc:
                    log.warning("Could not insert image %s: %s", img_path, exc)
                    doc.add_paragraph(f"[Image not available: {rel_path}]")
            else:
                doc.add_paragraph(f"[Image missing: {rel_path}]")

        # Optional note
        if item.note:
            doc.add_paragraph(f"Note: {item.note}").style = "Caption"

        doc.add_paragraph()

    def _resolve_image(self, rel_path: str) -> Path | None:
        if self.run.output_root:
            return Path(self.run.output_root) / rel_path
        return None
