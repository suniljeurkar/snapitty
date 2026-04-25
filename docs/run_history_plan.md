# Run History And Open Old Runs Plan

## Current State

Snapitty already stores old runs:

- Run metadata, test cases, evidence rows, settings, and export jobs are stored
  in the SQLite database at the app data location.
- Screenshot files and exports are stored under each run's `output_root`.
- On startup, the app only restores active/paused incomplete runs. Completed
  runs remain in storage but there is no UI to browse or reopen them.

## Goal

Add a history/workspace flow so users can open any previous run, inspect cases
and screenshots, continue active or paused runs, export completed runs, and open
the run output folder.

## Proposed UX

1. Add a "History" or "Open Run" action in the tray, floating widget menu, and
   workspace left panel.
2. Show a Run History dialog with:
   - Search by Jira ID/title/tester/environment.
   - Status filters: Active, Paused, Completed, Abandoned, All.
   - Sort by updated date, created date, Jira ID.
   - Run summary: Jira ID, title, status, case progress, evidence count,
     output folder.
3. Actions per run:
   - Open Workspace.
   - Resume if active/paused.
   - Export.
   - Open Output Folder.
   - Mark Completed/Reopen.
4. When a run is opened:
   - Load the run into the workspace.
   - Load all cases.
   - Select the last in-progress case, otherwise the first case with evidence,
     otherwise the first case.
   - Keep completed runs read-friendly, but allow export and screenshot viewing.

## Data/Code Changes

- Add repository helpers:
  - `list_runs_for_history(search='', status='all')`
  - `count_evidence_for_run(run_id)`
  - `case_progress_for_run(run_id)`
- Add `RunHistoryDialog`.
- Add controller method `_on_open_history`.
- Allow `SnapittyApp` to set `_active_run` from a selected historical run.
- Add reopen/resume behavior for completed runs if needed.

## Verification

- Unit tests for history repository helpers.
- Smoke test opening active, paused, and completed runs.
- Manual QA:
  - Create a run, capture evidence, finish run.
  - Restart app.
  - Open History, find the run, view screenshots, export again.
