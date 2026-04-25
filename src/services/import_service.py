"""
CSV import for test case queues.
Supports the snapitty_import_template.csv column layout and common
tab-separated / comma-separated spreadsheet exports.

Column mapping (header-driven, case-insensitive):
  execution_order, test_case_id, test_case_name, case_group,
  priority, preconditions, expected_result, tags, assignee,
  export_mode_override, enabled
"""
import csv
import io
import logging
from pathlib import Path

log = logging.getLogger(__name__)

# Accepted aliases for each internal field
_ALIASES: dict[str, list[str]] = {
    "execution_order":     ["execution_order", "order", "#"],
    "test_case_id":        ["test_case_id", "case_id", "tc_id", "id"],
    "test_case_name":      ["test_case_name", "case_name", "name", "title", "test case name"],
    "case_group":          ["case_group", "group", "suite"],
    "priority":            ["priority", "prio"],
    "preconditions":       ["preconditions", "precondition", "pre"],
    "expected_result":     ["expected_result", "expected", "expected result"],
    "tags":                ["tags", "tag", "labels"],
    "assignee":            ["assignee", "tester", "assigned to"],
    "export_mode_override":["export_mode_override", "export_mode", "mode"],
    "enabled":             ["enabled", "active", "include"],
}


def _make_alias_map(headers: list[str]) -> dict[str, str]:
    """Map each CSV header → internal field name."""
    alias_to_field: dict[str, str] = {}
    for field, aliases in _ALIASES.items():
        for a in aliases:
            alias_to_field[a.lower().strip()] = field

    result: dict[str, str] = {}
    for h in headers:
        key = h.lower().strip()
        if key in alias_to_field:
            result[h] = alias_to_field[key]
    return result


def parse_csv_file(file_path: str, include_disabled: bool = False) -> list[dict]:
    """
    Parse a CSV file and return a list of case dicts ready for
    session_service.add_test_cases().

    Rows with enabled='N' (or '0' / 'false') are skipped unless
    include_disabled=True.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {file_path}")

    text = path.read_text(encoding="utf-8-sig")   # strip BOM if present
    return _parse_csv_text(text, include_disabled)


def parse_csv_text(text: str, include_disabled: bool = False) -> list[dict]:
    """Parse raw CSV/TSV text (e.g. pasted from clipboard or Excel)."""
    return _parse_csv_text(text, include_disabled)


def _parse_csv_text(text: str, include_disabled: bool) -> list[dict]:
    # Auto-detect delimiter
    delimiter = "\t" if text.count("\t") > text.count(",") else ","

    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        return []

    alias_map = _make_alias_map(list(reader.fieldnames))
    cases: list[dict] = []
    auto_order = 1

    for row in reader:
        mapped: dict[str, str] = {}
        for csv_col, field in alias_map.items():
            mapped[field] = (row.get(csv_col) or "").strip()

        # Skip disabled rows
        enabled_val = mapped.get("enabled", "Y").upper()
        if not include_disabled and enabled_val in ("N", "0", "FALSE", "NO"):
            continue

        # Auto-generate order if missing
        try:
            order = int(mapped.get("execution_order") or auto_order)
        except ValueError:
            order = auto_order
        auto_order = order + 1

        # Require at least a name or id
        name = mapped.get("test_case_name", "").strip()
        tc_id = mapped.get("test_case_id", "").strip()
        if not name and not tc_id:
            continue

        cases.append({
            "execution_order":      order,
            "test_case_id":         tc_id or f"CASE-{order:03d}",
            "test_case_name":       name,
            "case_group":           mapped.get("case_group", ""),
            "priority":             mapped.get("priority", ""),
            "preconditions":        mapped.get("preconditions", ""),
            "expected_result":      mapped.get("expected_result", ""),
            "tags":                 mapped.get("tags", ""),
            "assignee":             mapped.get("assignee", ""),
            "export_mode_override": mapped.get("export_mode_override", ""),
        })

    log.info("CSV import: %d cases parsed from %d header fields",
             len(cases), len(alias_map))
    return cases
