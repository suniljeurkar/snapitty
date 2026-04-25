from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class BatchCase:
    id: str
    batch_run_id: str
    execution_order: int = 0
    test_case_id: str = ""
    test_case_name: str = ""
    case_group: str = ""
    priority: str = ""
    preconditions: str = ""
    expected_result: str = ""
    tags: str = ""                      # semicolon-separated
    assignee: str = ""
    export_mode_override: str = ""      # '' = use batch default
    status: str = "pending"             # pending | in_progress | done | skipped | blocked
    outcome: str = ""                   # pass | fail | blocked | skipped
    notes: str = ""
    started_at: str | None = None
    finished_at: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @property
    def display_id(self) -> str:
        return self.test_case_id or f"CASE-{self.execution_order:03d}"
