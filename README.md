# Snapitty

Snapitty is a Windows desktop application for QA evidence capture.

It is built for testers who need to:

- capture full-screen or cropped snaps quickly
- organise evidence by batch run and test case
- add notes while executing
- review and retake snaps without rebuilding a case
- export the result as Word evidence packs

Snapitty is intentionally focused. It is not a full test management product. It works alongside Jira, TestRail, Zephyr, spreadsheets, or any existing QA workflow.

## Current Release

- App version: `0.2.0`
- Installer script version source: [installer/Snapitty.iss](installer/Snapitty.iss)
- Packaged installer output pattern: `Snapitty-Setup-0.2.0.exe`

Release history is tracked in [CHANGELOG.md](CHANGELOG.md).

## Repository Structure

```text
snapitty/
|- src/
|  |- app.py
|  |- models/
|  |- services/
|  |- storage/
|  |- exporters/
|  |- ui/
|- tests/
|- templates/
|- installer/
|- docs/
|- Snapitty.spec
|- requirements.txt
|- requirements-windows.txt
|- requirements-dev.txt
```

## Tech Stack

- Python 3.14
- PySide6 for the desktop UI
- SQLite for local storage
- Pillow and MSS for capture and image handling
- python-docx for export generation
- PyInstaller for packaging
- Inno Setup for the Windows installer

## Main Capabilities

- Batch run workspace with multiple tabs
- Floating capture window
- Full snap and cropped snap capture modes
- Clipboard image paste into evidence
- Note-only steps
- Step retake, edit, reorder, and delete
- Multi-snap support under one step
- Run Library and archived workspace access
- DOCX export in split, combined, and hybrid modes
- Dark theme plus system/light theme support

## Requirements

Development and packaging are currently aimed at Windows.

Recommended environment:

- Windows 11
- Python 3.14
- PowerShell
- Inno Setup 6 for installer generation

## Local Setup

Create and activate the virtual environment if needed, then install dependencies:

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
.\\.venv\\Scripts\\python.exe -m pip install -r requirements-windows.txt -r requirements-dev.txt
```

## Run the App in Development

```powershell
.\\.venv\\Scripts\\python.exe snapitty.py
```

## Run Tests

```powershell
.\\.venv\\Scripts\\python.exe -m pytest -q tests --basetemp .pytest_run_local -p no:cacheprovider
```

If pytest leaves a locked temp folder on Windows, rerun with a new `--basetemp` folder name.

## Build the Desktop App

```powershell
.\\.venv\\Scripts\\python.exe -m PyInstaller Snapitty.spec
```

Build output is created in:

- `dist\\Snapitty\\`

## Build the Installer

Install Inno Setup 6, then run:

```powershell
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer\Snapitty.iss
```

Installer output is created in:

- `installer\\output\\`

## Versioning

The installer version is currently defined in [installer/Snapitty.iss](installer/Snapitty.iss):

```iss
#define MyAppVersion "0.2.0"
```

When preparing a release:

1. Update `MyAppVersion` in `installer\Snapitty.iss`
2. Update the top entry in [CHANGELOG.md](CHANGELOG.md)
3. Rebuild the app with PyInstaller
4. Rebuild the installer with Inno Setup
5. Tag the release in Git

## Git Setup for a Private GitHub Repository

This repository is suitable for private GitHub publishing.

### 1. Initialize Git

From the repo root:

```powershell
git init
git branch -M main
```

### 2. Review the Ignore Rules

A project `.gitignore` is included at [.gitignore](.gitignore). It excludes:

- virtual environments
- PyInstaller output
- pytest temp folders
- Python cache files
- local app data and smoke-test folders
- IDE noise

### 3. First Commit

```powershell
git add .
git commit -m "Initial private Snapitty repository"
```

### 4. Create a Private GitHub Repository

Create a new private repository on GitHub, then connect it:

```powershell
git remote add origin https://github.com/<your-account>/<your-private-repo>.git
git push -u origin main
```

If you use GitHub CLI:

```powershell
gh repo create <repo-name> --private --source . --remote origin --push
```

## Recommended Private Repo Hygiene

Before pushing, review these areas carefully:

- `installer/output/` and `dist/` should not be committed
- local test folders such as `.pytest_run_*` should not be committed
- any customer screenshots, exports, or smoke-test data should stay out of Git
- `LICENSE.txt` should be reviewed one more time if the app will be distributed outside your own team

## App Documentation

User-facing documentation lives here:

- [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
- [docs/FUTURE_RELEASES.md](docs/FUTURE_RELEASES.md)

## License

Snapitty is not open source.

It is currently positioned as a privately distributed freeware/commercial-use application with protected branding, packaging, and redistribution boundaries.

See [LICENSE.txt](LICENSE.txt) for the full license.

Short version:

- users may use the official app for QA work
- user-created screenshots and exports belong to the user or organisation
- source modification, rebranding, altered redistribution, and resale are not permitted without written permission

## Notes for Maintainers

- App icon for packaged builds: `build_assets\\snapitty_icon.ico`
- Window and tray icon assets: `src\\ui\\assets\\snapitty_icon.png` and `src\\ui\\assets\\snapitty_icon.svg`
- PyInstaller spec: [Snapitty.spec](Snapitty.spec)
- Installer script: [installer/Snapitty.iss](installer/Snapitty.iss)

## Planned Direction

The higher-level product direction is documented in [docs/FUTURE_RELEASES.md](docs/FUTURE_RELEASES.md) and [docs/product_roadmap.md](docs/product_roadmap.md).
