# Workspace, Storage, And Retention Update

## What Changed

- Workspace evidence now expands multi-shot steps into individual shot rows.
- Double-clicking a shot row opens the editor directly on that screenshot.
- Default capture storage is `Documents/Snapitty/Captures`.
- Default export storage is `Documents/Snapitty/Exports`.
- The workspace has an `Open Captures` button for current and previous run folders.
- Settings now include storage paths and data retention.

## Retention Policy

- Default: automatically purge completed runs older than 60 days.
- User can change the number of days in Settings.
- User can select `Never purge capture data` to disable automatic cleanup.
- Active and paused runs are not purged.

## Reopen Direction

This gives users folder-level access to old captures now. The later paid workspace
reopen feature should add a manifest per run so Snapitty can rehydrate a previous
batch with cases, steps, attachments, notes, and export history.
