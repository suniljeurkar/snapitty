# Workspace Run Library Implementation Plan

## Goal

Make previous and unfinished capture work visible from the main workspace, not
only from the tray. Users should be able to resume active/paused batches, find
completed runs that still need export, open prior database-known runs, edit
their screenshots, and export again after edits.

## Scope For This Implementation

- Compact the left-side batch metadata area so it consumes less space.
- Add a workspace dashboard state when no test case is selected.
- Surface active, paused, and completed-not-exported runs.
- Allow opening a database-known run from the workspace.
- Allow editing previous captures through the existing shot editor.
- Allow export from the selected previous/completed run.

## Out Of Scope For This Pass

- Reconstructing arbitrary folders that are no longer in the local database.
- Paid manifest-based reopen from external/archive folders.
- Cloud sync, licensing enforcement, or team sharing.

## User Flow

1. User opens Snapitty workspace.
2. If no test case is selected, the workspace shows a dashboard:
   - Current active/paused run.
   - Runs that are completed but not exported.
   - Recent runs.
3. User clicks `Resume` or `Open`.
4. Snapitty loads that run into the normal workspace.
5. User selects a test case, sees all steps/shots, and double-clicks any shot to
   edit it.
6. User exports or re-exports from the same workspace.

## Data Rules

- Runs with status `active` or `paused` are resumable.
- Completed runs with no successful export job are marked `Needs Export`.
- Completed runs with at least one successful export job are marked `Exported`.
- Opening a completed run is read/write for now so users can polish captures and
  re-export. Later we can add an "editing exported run" warning.

## Implementation Steps

1. Add repository helpers:
   - List recent runs.
   - Detect whether a run has a successful export.
2. Update `MainWindow`:
   - Add compact metadata styling.
   - Add dashboard widgets for resumable, needs-export, and recent runs.
   - Add signals for opening/resuming/exporting selected runs.
3. Update `SnapittyApp`:
   - Load arbitrary database-known runs into the workspace.
   - Handle dashboard export actions.
   - Refresh dashboard after export or run completion.
4. Verify:
   - Existing pytest suite.
   - Offscreen UI smoke for dashboard rendering.
   - Package smoke if the code path is clean.

## Later Paid Feature

The manifest-based reopen feature should write a JSON manifest beside each run.
That will allow Snapitty to rebuild a workspace from a folder even after the
local database is gone or the run is moved to another machine.
