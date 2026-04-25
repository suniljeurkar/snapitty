# Run Library And Workspace Direction

## Problem

The current workspace is doing two jobs:

- Capturing/editing the currently selected batch.
- Listing other active, paused, recent, and needs-export batches.

That makes the active workspace feel unstable. Opening a run from the embedded
dashboard replaces the current run, and the list disappears after selection.
Multiple pending/exportable batches need a more deliberate surface.

## Immediate Design

### Evidence List Hierarchy

- Single-shot steps remain one row with a thumbnail.
- Multi-shot steps become a parent/child hierarchy:
  - Parent row is a step header with no thumbnail.
  - Child rows are indented and contain shot thumbnails.
  - Double-clicking a child shot opens the editor directly on that shot.

### Run Library

Add a separate `Run Library` dialog opened from the workspace.

The dialog lists database-known runs:

- Active and paused runs.
- Completed runs that still need export.
- Exported recent runs.

Each selected run exposes explicit actions:

- `Open Current`: load the run into the current workspace.
- `Export`: open the export dialog for that run.
- `Folder`: open that run's capture folder.

This keeps capture/editing separate from run management.

## Current-Workspace Safety

For this implementation, `Open Current` is explicit. If another run is already
loaded, the user can clearly see they are switching context from the Run Library
instead of accidentally replacing the workspace by double-clicking a dashboard
row.

## Later Design: Tabs — IMPLEMENTED

Tabbed workspaces are implemented. See `docs/ux_improvement_plan.md` Phase 3
for full design details.

- `QTabBar` sits above the main splitter in `MainWindow`.
- One tab per open batch run; shared left panel + evidence panel updates on switch.
- Floating widget `•••` menu has a Switch Tab → submenu when multiple tabs open.
- Closing a tab pauses the run; run remains accessible from Run Library.

## Implementation Phases — Status

1. ✅ Fix the evidence list hierarchy for multi-shot steps.
2. ✅ Add a separate Run Library dialog.
3. ✅ Wire Run Library actions: Open Current, Export, Folder.
4. ✅ Remove the embedded dashboard as the primary run-management surface.
5. ✅ Add tabbed workspaces and a capture target indicator.
