from dataclasses import dataclass, field
from datetime import UTC, datetime

from .evidence_attachment import EvidenceAttachment


@dataclass
class EvidenceItem:
    id: str
    batch_case_id: str
    step_number: int = 1
    title: str = ""
    note: str = ""
    image_path: str = ""                # relative to run folder
    thumbnail_path: str = ""
    active_window_title: str = ""
    screen_width: int = 0
    screen_height: int = 0
    captured_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    attachments: list[EvidenceAttachment] = field(default_factory=list)

    @property
    def display_title(self) -> str:
        return self.title or f"Step {self.step_number:03d}"
