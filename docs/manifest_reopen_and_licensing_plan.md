# Run Manifest, Reopen, And Licensing Plan

## Purpose

Snapitty should let users trust that captured QA evidence can be reopened,
recompiled, exported again, and moved between machines. The right foundation is
a per-run manifest file stored beside the screenshots. The paid feature should
be the polished reopen/rebuild/history workflow, not access to the user's raw
images.

This document covers:

- Run folder manifest design.
- Friendly evidence file naming.
- Reopen/rebuild workflow.
- Free vs paid feature boundary.
- Licensing position for free company use with app manipulation restrictions.

This is product and engineering guidance, not legal advice. Before publishing a
license or paid feature terms, have counsel review the final wording.

## Current State

Snapitty already stores old work in two places:

- SQLite database: run metadata, cases, evidence rows, attachment rows, settings,
  export jobs.
- Run output folder: screenshots, thumbnails, exports.

The current limitation is workflow, not storage: completed runs are not yet easy
to browse, reopen, rebuild, or re-export from a standalone folder.

## Recommended Model

Use three layers:

1. SQLite database for active app performance.
2. `snapitty_run.json` sidecar manifest inside every run folder.
3. Paid reopen/rebuild/history UI that reads manifests and restores workspaces.

The manifest should be written for every run, including free users. This avoids
user lock-in and makes Snapitty feel trustworthy in QA/compliance settings. The
paid value is the convenience and audit workflow: open old run, validate files,
rebuild workspace, re-export packs, and advanced history search.

## Why Not Only Filename-Based Rebuild?

Friendly filenames help humans, but filenames are not enough because:

- Step titles can change.
- Different steps can have the same title.
- Jira IDs and test case IDs can contain unsafe filename characters.
- Users may rename files manually.
- A step can contain multiple captures.
- Evidence order must be exact for audit/export.

The JSON manifest must be the source of truth. Filenames should be readable
helpers.

## Proposed Run Folder Layout

```text
JIRA-123_Login_Regression/
  snapitty_run.json
  snapitty_run.sha256
  images/
    TC-001/
      JIRA-123_TC-001_001_login-page_01.png
      JIRA-123_TC-001_002-error-message_01.png
      JIRA-123_TC-001_002-error-message_02.png
  thumbs/
    TC-001/
      JIRA-123_TC-001_001_login-page_01_thumb.jpg
  exports/
    JIRA-123_Login_Regression.docx
```

## Friendly Filename Template

Use:

```text
{jira_id}_{test_case_id}_{step_number}_{step_slug}_{capture_no}.{ext}
```

Example:

```text
JIRA-123_TC-004_001_login-page-loaded_01.png
JIRA-123_TC-004_001_login-page-loaded_02.png
JIRA-123_TC-004_002-invalid-password-error_01.png
```

Rules:

- Sanitize all filename parts.
- Keep a length limit per segment.
- Preserve a unique suffix if collisions occur.
- Store the real path in JSON.
- Do not depend on filename parsing unless JSON is missing.

## Manifest Schema

Initial file: `snapitty_run.json`

```json
{
  "schema_version": 1,
  "app": {
    "name": "Snapitty",
    "version": "0.2.0"
  },
  "run": {
    "id": "uuid",
    "jira_id": "JIRA-123",
    "jira_name": "Login Regression",
    "status": "completed",
    "export_mode": "split",
    "created_at": "2026-04-23T10:15:00",
    "updated_at": "2026-04-23T10:45:00"
  },
  "cases": [
    {
      "id": "uuid",
      "test_case_id": "TC-004",
      "test_case_name": "Valid login",
      "execution_order": 1,
      "status": "done",
      "outcome": "pass",
      "steps": [
        {
          "id": "uuid",
          "step_number": 1,
          "title": "Login page loaded",
          "note": "",
          "captured_at": "2026-04-23T10:20:00",
          "captures": [
            {
              "id": "uuid",
              "display_order": 1,
              "image_path": "images/TC-004/JIRA-123_TC-004_001_login-page-loaded_01.png",
              "thumbnail_path": "thumbs/TC-004/JIRA-123_TC-004_001_login-page-loaded_01_thumb.jpg",
              "width": 1920,
              "height": 1080,
              "sha256": "image-file-hash",
              "captured_at": "2026-04-23T10:20:00"
            }
          ]
        }
      ]
    }
  ]
}
```

## Manifest Write Process

Write/update the manifest after every state change that affects evidence:

1. Start run.
2. Add/import cases.
3. Start/stop/finish case.
4. Capture step.
5. Add additional capture to step.
6. Edit title/note.
7. Save edited screenshot.
8. Export evidence.
9. Complete/pause/reopen run.

Implementation details:

- Build manifest from SQLite rows, not from in-memory assumptions.
- Use relative paths from the run folder.
- Compute SHA-256 for each image after it is saved.
- Write atomically: write `snapitty_run.json.tmp`, then replace
  `snapitty_run.json`.
- Keep `schema_version` so we can migrate old manifests.
- Log but do not block capture if manifest write fails. Show a visible warning
  only when export/rebuild needs the manifest.

## Reopen/Rebuild Workflow

Paid feature name suggestion: **Run Archive Reopen** or **Workspace Rebuild**.

User flow:

1. User clicks `Open Previous Run` or `Rebuild From Folder`.
2. User selects a run folder or `snapitty_run.json`.
3. Snapitty validates:
   - Manifest schema version.
   - Required files exist.
   - SHA-256 hashes match, if available.
   - Thumbnails exist or can be regenerated.
4. Snapitty imports or links the run:
   - If run ID exists in SQLite, open existing run.
   - If missing, recreate run/case/evidence rows from JSON.
   - If IDs collide, create a cloned imported run ID and preserve original IDs
     in `source_ids`.
5. Workspace opens in read-friendly mode for completed runs.
6. User can re-export, inspect screenshots, or reopen the run if allowed.

## Free vs Paid Boundary

Recommended split:

### Free For Everyone, Including Companies

- Create batch runs.
- Capture screenshots.
- Annotate/edit screenshots.
- Save evidence.
- Export current run.
- Store screenshots in normal folders.
- Write `snapitty_run.json` beside every run.
- Basic open current/incomplete run.

### Paid

- Open/rebuild completed historical workspaces from `snapitty_run.json`.
- Advanced Run History UI.
- Cross-run search.
- Verify manifest hashes / audit integrity report.
- Re-export old completed runs from archive folders.
- Bulk rebuild/import multiple archived runs.
- Signed archive bundles, if added later.
- Team/company license management, if added later.

The free tier should not hide the user's evidence files or JSON. The paid tier
should save time, reduce compliance risk, and provide enterprise-grade history.

## Licensing Strategy

The desired license position is:

- Free to use, including inside companies.
- Free features remain free.
- Users may not modify, rebrand, resell, bypass licensing, or redistribute
  altered binaries as Snapitty.
- Paid features require a valid license.

This is **not open source** in the OSI sense if modification is forbidden. Call
it:

- Freeware with commercial use allowed.

Paid plans can add convenience, compliance, team, archive, and support benefits
on top of the free core product.

Avoid calling it "open source" unless an OSI-compliant license is used.

## Industry Examples

### Notepad++

Notepad++ is a good example of "free for everyone", including company use, but
it is governed by the GNU GPL. That means it is true free/open-source software,
and modification/redistribution rights are part of the model. It does not match
Snapitty's desired "no app manipulation" restriction.

Use Notepad++ as inspiration for:

- Clear free availability.
- Trust via signed installers and public license.
- Low friction adoption in companies.

Do not copy its GPL model if Snapitty needs paid feature gates or no-modification
restrictions.

### GitLab

GitLab is closer to the suggested product structure: a free/community layer plus
paid enterprise functionality. Their documentation separates Community Edition
and Enterprise Edition licensing and also documents how paid EE features are
implemented and tested separately.

Use this as inspiration for:

- Clear free vs paid matrix.
- Feature gates.
- Tests for paid features.
- Documentation that states which edition a feature applies to.

### SQLite

SQLite is an extreme trust/adoption model: core code is public domain. The
commercial model is around services and special licensing/support needs, not
locking normal data. This supports the principle that users should always own
their data and files.

Use this as inspiration for:

- Data portability.
- Long-term reliability.
- Trust in critical workflows.

## "Manipulation Not Allowed" Definition

Use precise language. The restriction should apply to the app and paid-feature
controls, not to the user's QA evidence.

Disallowed:

- Modifying Snapitty binaries or installer.
- Removing Snapitty branding or license notices.
- Repackaging Snapitty under another name.
- Reselling Snapitty without permission.
- Bypassing license checks or paid feature gates.
- Distributing patched versions as Snapitty.
- Reverse engineering solely to bypass paid features.

Allowed:

- Using Snapitty in a company.
- Sharing generated evidence documents internally.
- Editing/annotating the user's screenshots.
- Moving/exporting run folders.
- Backing up `snapitty_run.json` and images.

## Implementation Plan

### Phase 1 - Manifest Writer

- Add `src/services/manifest_service.py`.
- Add manifest dataclasses or structured dict builder.
- Add `build_run_manifest(run_id)`.
- Add `write_run_manifest(run_id)`.
- Add `validate_run_manifest(path)`.
- Call manifest writer after capture, edit, export, and status changes.
- Add tests for manifest shape and relative file paths.

### Phase 2 - Friendly Naming

- Update image naming to include Jira ID, test case ID, step number, title slug,
  and capture number.
- Preserve collision-safe suffix behavior.
- Keep old relative paths valid for existing runs.
- Do not rename old images automatically unless the user explicitly chooses
  "Normalize Archive Filenames".

### Phase 3 - Rebuild From Manifest

- Add repository import helpers.
- Add `rebuild_run_from_manifest(manifest_path)`.
- Regenerate thumbnails if missing.
- Detect duplicate run IDs.
- Add tests for importing a run into an empty database.

### Phase 4 - Paid Feature Gate

- Add feature constants:
  - `manifest_rebuild`
  - `run_history_advanced`
  - `audit_hash_report`
- Add a small `license_service.py`.
- Make free mode write manifests but block the advanced reopen/rebuild UI.
- Show a clean upgrade prompt, not an error.

### Phase 5 - History UI

- Build `RunHistoryDialog`.
- Add search, filters, sort, and action buttons.
- Add "Open Workspace" for DB-backed runs.
- Add "Rebuild From Folder" for manifest-backed archive runs.

## Verification Plan

- Unit tests:
  - Manifest generated from a run with multiple cases.
  - Multiple captures under one step.
  - Edited title/note appears in manifest.
  - Missing thumbnail can be regenerated.
  - Hash mismatch is detected.
  - Manifest import rebuilds DB rows.

- Smoke tests:
  - Create run, capture, complete.
  - Close app.
  - Delete or isolate DB copy.
  - Rebuild from run folder.
  - Re-export DOCX.

- Manual QA:
  - Rename a run folder.
  - Move it to another path.
  - Open from manifest.
  - Confirm images, cases, steps, notes, and exports are intact.

## References

- Notepad++ official site: https://notepad-plus-plus.org/
- Notepad++ official repository: https://github.com/notepad-plus-plus/notepad-plus-plus
- Open Source Definition, Open Source Initiative: https://opensource.org/?p=317
- GitLab licensing documentation: https://docs.gitlab.com/development/licensing/
- GitLab Enterprise Edition feature guidance: https://docs.gitlab.com/development/ee_features/
- SQLite license information: https://www.sqlite.org/src/doc/tip/LICENSE.md
