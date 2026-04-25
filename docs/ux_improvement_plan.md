# UX Improvement Plan

Covers all improvements identified from interface review. Phases 1–2 are
complete. Phase 3 (tabs) is the primary in-progress work.

---

## Phase 1 — Quick Wins (complete)

### 1.1 Rename "Next Block" → "Next Case"
"Next Block" is internal jargon. Renamed to "Next Case" everywhere:
- `main_window.py` button label and tooltip
- `next_block_dialog.py` button label
- `floating_widget.py` Ctrl+Alt+N tooltip

### 1.2 Batch progress label in main window
Added a `X of Y cases done` progress line below the Jira ID in the left panel.
Updated by `set_progress(done, total)` called from the controller whenever cases
change.

### 1.3 Export button state feedback
Export button text changes to `✓  Exported` when the active run has at least one
successful export. Resets to `↗  Export…` for un-exported or new runs.
New method: `set_export_done(exported: bool)` on `MainWindow`.

### 1.4 Disable outcome buttons when no evidence
Pass / Fail / Skip buttons are disabled whenever the evidence list is empty. They
re-enable as soon as the first step is captured. Prevents accidental outcome
marking before any screenshots exist.

---

## Phase 2 — Navigation Clarity (complete)

### 2.1 Active-run context strip
A thin coloured strip above the workspace panel shows:
- `● CAPTURING  JIRA-184` (blue) when a run is active
- `⏸ PAUSED  JIRA-184` (amber) when paused
- `◉ VIEWING  JIRA-099 (completed)` (grey) when viewing a completed run
- hidden when no run is loaded

This makes the implicit "active run" concept explicit at all times.

### 2.2 "Start This Case" direct-activation button
Clicking a pending case in the list previously only selected it for viewing — it
did not start it. A `▶  Start This Case` button now appears in the workspace
header whenever the selected case is in pending/paused state and is not already
the in-progress case. Clicking it starts the case directly without requiring the
"Next Case" sequential flow.

### 2.3 "Switch Batch" in floating widget menu
The floating `•••` context menu now has a **Switch Batch…** item that opens the
Run Library directly, allowing the user to switch context without opening the
full workspace window first.

---

## Phase 3 — Tabbed Workspaces (complete)

### Design

A `QTabBar` sits above the splitter in `MainWindow`. Each open batch run becomes
a tab. The left panel and evidence panel are shared and update when tabs switch.

Tab title format: `JIRA-ID` with text colour indicating run status:
- Blue (`#4C8DFF`) = active
- Amber (`#F2B23C`) = paused
- Green (`#3DD17F`) = completed
- Grey (`#6E7B93`) = abandoned / other

The close button (×) on each tab pauses the run and removes it from the open
set (does not delete it — still accessible from Run Library).

The floating widget `•••` menu gets a **Switch Tab →** submenu listing all open
tabs when more than one is open.

### State model

```
SnapittyApp
  _active_run: BatchRun | None          # run for the focused tab
  _active_case: BatchCase | None        # active case for the focused tab
  _open_run_cases: dict[str, BatchCase | None]   # run_id → active case
```

Switching tabs saves `_active_case` into `_open_run_cases[old_run_id]`, then
restores `_active_run` and `_active_case` from the new tab's entry.

### Tab lifecycle

| Event | Action |
|-------|--------|
| New Batch Run | Create run → add tab → focus tab |
| Open from Run Library | If already open: focus tab. If not: add tab → focus. |
| Restore on startup | One tab per incomplete run found; first tab focused. |
| Tab closed (×) | Pause run (if active) → remove from `_open_run_cases` → remove tab |
| All tabs closed | Idle state; no active run |

### Floating widget tab switcher

When `len(_open_run_cases) > 1`, the `•••` menu shows a **Switch Tab →**
submenu listing `JIRA-ID` for each open run. Clicking one focuses that tab in
the main window.

---

## Deferred Backlog

| ID | Item | Notes |
|----|------|-------|
| D1 | Edit affordance on inline chips | Add ✎ pencil icon on hover |
| D2 | Keyboard shortcut overlay | F1 popup listing all hotkeys |
| D3 | Quick search in case list | Filter by typing |
| D4 | Drag-to-reorder evidence steps | QListWidget InternalMove |
| D5 | Auto-export on batch complete | Setting to skip Export Center |
