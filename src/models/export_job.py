from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class ExportJob:
    id: str
    batch_run_id: str
    export_mode: str                    # split | combined | hybrid
    output_path: str = ""
    status: str = "pending"             # pending | running | done | failed
    error_msg: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    completed_at: str | None = None
