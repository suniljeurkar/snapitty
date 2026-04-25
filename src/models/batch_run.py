from dataclasses import dataclass, field
from datetime import UTC, datetime


@dataclass
class BatchRun:
    id: str
    jira_id: str
    jira_name: str = ""
    release_sprint: str = ""
    build_number: str = ""
    app_module: str = ""
    environment: str = ""
    facility: str = ""
    tester_name: str = ""
    export_mode: str = "split"          # split | combined | hybrid
    naming_format: str = "{jira_id}_{case_id}_{short_title}"
    output_root: str = ""
    status: str = "active"              # active | paused | completed | abandoned
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
