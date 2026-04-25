from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class EvidenceAttachment:
    id: str
    evidence_item_id: str
    image_path: str = ""
    thumbnail_path: str = ""
    display_order: int = 1
    screen_width: int = 0
    screen_height: int = 0
    captured_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
