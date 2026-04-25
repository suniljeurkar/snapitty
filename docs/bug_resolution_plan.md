# Snapitty Bug Resolution Plan

This plan tracks the bugs found in the repository review and the concrete fixes
needed to close them. The work is grouped by risk so the evidence data-loss
paths are fixed first.

## Implementation Status

Implemented in this pass:

- Evidence and output path collision fixes.
- Completed/paused run lifecycle fixes.
- Restore-last, startup-on-login, hotkey, naming-template, and remember-default
  settings fixes.
- Manual order parsing, output-folder, combined-export, crop-boundary, and
  numeric-setting hardening.

Verification completed:

- `python -m compileall src tests`
- Lightweight helper checks for unique run folders, per-case media folders, and
  unique file paths.
- `.venv\Scripts\python.exe -m pytest -q tests --basetemp .pytest_run_001 -p no:cacheprovider`
  passed with 4 tests.
- PyInstaller one-folder build completed successfully.
- Packaged executable launch smoke test passed.
- Inno Setup installer compile completed successfully.
- Silent installer smoke test passed.
- Installed executable launch smoke test passed.
- Silent uninstaller smoke test passed.

Verification still blocked:

- Full manual capture QA still needs to be run on a real desktop session:
  full-screen capture, crop capture, active-window capture, multi-monitor
  capture, pause/resume, finish, and export from the UI.

## 1. Evidence File Safety

### Problems

- Captures for different cases in the same run can overwrite each other because
  image and thumbnail names only include the step number and title.
- Additional screenshots can overwrite screenshots from other cases/steps for
  the same reason.
- Runs created in the same minute with the same Jira/title can reuse the same
  output folder.
- Multiple app instances can write to the same database and output tree.

### Fix

- Add a unique run-folder helper that appends a numeric suffix when the default
  folder already exists.
- Save screenshots into per-case media folders under `images/<case>` and
  `thumbs/<case>`.
- Add unique-path handling before moving or writing captures.
- Add an application lock that is actually acquired during startup and released
  on exit.

### Verification

- Compile the code.
- Exercise path helper behavior with a small local script where possible.
- Confirm new relative image paths still resolve through exporter/viewer code.

## 2. Run Lifecycle Correctness

### Problems

- Completing a batch does not clear the active run or disable resume.
- Completing from the Next Case dialog leaves the completed run active.
- Starting the next block can leave multiple cases marked `in_progress`.
- The Next Case dialog can show stale outcome/status information after finish.

### Fix

- Centralize transition to idle after batch completion.
- Refresh the finished case from storage before showing Next Case.
- Make Next Case finish or pause the current in-progress case before starting
  another pending case.
- Ensure tray/floating/window state reflects completed or paused runs.

### Verification

- Compile the code.
- Review controller paths for consistent `_active_run` and `_active_case`
  handling.

## 3. Settings And Hotkeys

### Problems

- `Ctrl+Alt+T` is registered but does nothing.
- `restore_last` is saved but ignored.
- `launch_on_login` is saved but never applied.
- Custom naming settings are saved but ignored during export.
- "Remember these values as defaults" is displayed but unused.
- Numeric settings can crash the Settings dialog if corrupted.

### Fix

- Route edit-title hotkey to the current/last evidence step.
- Respect `restore_last` during startup.
- Apply startup registration when saving settings.
- Use custom naming templates for split and combined exports.
- Persist remembered batch metadata defaults.
- Load numeric settings with safe parsing and sane defaults.

### Verification

- Compile the code.
- Manually inspect the setting keys from load through save and use.

## 4. Dialog And Export Polish

### Problems

- Manual batch rows crash when order is non-numeric.
- "Open Output Folder" ignores the active run/custom root.
- Combined DOCX export always adds a trailing blank page.
- Crop coordinates likely miss the selected bottom/right edge.

### Fix

- Parse manual order values defensively.
- Open the active run folder when available; otherwise open the configured or
  default runs root.
- Add page breaks only between cases.
- Convert Qt inclusive crop coordinates to Pillow exclusive bounds.

### Verification

- Compile the code.
- Add/adjust focused tests if a lightweight test setup is practical in the
  current environment.
