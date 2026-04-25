# Snapitty V2 Improvement Plan

Document covering 5 confirmed issues from screenshot review + additional ideas backlog.

---

## Issue 1 — Auto-Minimize During Capture (Priority: Critical)

**Problem:** The workspace (MainWindow) appears in screenshots because it doesn't hide before the capture happens.

**Implementation:**
- In `app.py`, before every capture call, call `self._window.hide()` (or `showMinimized()`)
- Wait a short configurable delay (default 300 ms) for the OS to repaint
- After capture + annotation + title dialog complete, call `self._window.show()` (or `showNormal()`)
- Add setting in Settings → Capture tab: "Hide workspace window during capture" (checkbox, default ON)
- Delay setting: "Capture delay (ms)" QSpinBox 0–1000, default 300

**Files touched:** `app.py`, `settings_dialog.py`, `repositories.py` (new setting keys)

---

## Issue 2 — Image Compression Settings (Priority: High)

**Problem:** Captured PNGs are too large; no user control over quality or resolution.

**Implementation:**
- Settings → Capture tab: new "Image Quality" section
  - Format: QComboBox — "PNG (lossless)" / "JPEG (smaller, lossy)"
  - Quality: QSlider 50–95, default 82 (shown as label "82%", only visible when JPEG selected)
  - Max Resolution: QComboBox — "Original" / "1920×1080" / "1600×900" / "1280×720"
- `capture_service.py` → `_save_compact_png()` renamed to `_save_image()`
  - Reads settings: `image_format`, `image_quality`, `image_max_resolution`
  - Downscales with `Image.thumbnail()` if original exceeds max
  - Saves as JPEG or PNG accordingly
- Thumbnails always saved as JPEG q75 regardless

**Files touched:** `capture_service.py`, `settings_dialog.py`

---

## Issue 3 — Right-Click Menu Contrast (Priority: High)

**Problem:** Context menu on floating widget has poor contrast — text invisible on some themes.

**Implementation:**
- In `floating_widget.py`, apply explicit stylesheet to the QMenu before `exec()`:
  ```python
  menu.setStyleSheet("""
      QMenu { background: #1e2533; color: #f0f0f0; border: 1px solid #3a4560; border-radius: 6px; padding: 4px; }
      QMenu::item { padding: 6px 20px 6px 12px; border-radius: 4px; }
      QMenu::item:selected { background: #3b5bdb; color: white; }
      QMenu::separator { height: 1px; background: #3a4560; margin: 4px 8px; }
  """)
  ```
- Apply same stylesheet to the finish submenu

**Files touched:** `floating_widget.py`

---

## Issue 4 — Visual Clarity (Priority: Medium)

**Problem:** No visual indication of which test case is active, step names are small, no thumbnails.

**Implementation:**

### 4a — Color-coded case list rows
- `main_window.py` → `_load_cases()`: after inserting each list item, set foreground/background role
  - pass → green (`#2e7d32` bg tint), fail → red (`#b71c1c` bg tint), in_progress → blue/bold, pending → default, skipped → grey italic
- Use `QListWidgetItem.setBackground()` / `setForeground()` / `setFont()`

### 4b — Active case header label
- Add a `QLabel` at top of evidence panel showing current case in large bold text
- Update on every case selection + on start
- Format: `"TC-001 — Login regression | IN PROGRESS"`

### 4c — Status chip badge in case list
- Append colored emoji or bracket tag: `"[PASS]"`, `"[FAIL]"`, `"[SKIP]"` to item text
- Or use a custom `QStyledItemDelegate` for icon column

### 4d — Step thumbnails in evidence list
- `main_window.py` → `load_evidence()`: set `QListWidgetItem` decoration icon from thumbnail
  - `QIcon(item.attachments[0].thumbnail_path)` if exists
  - Set icon size `self._evidence_list.setIconSize(QSize(48, 34))`

### 4e — Step count badge
- Already partially in place (`(N shots)` in step label). Make bolder/colored.

**Files touched:** `main_window.py`

---

## Issue 5 — Inline Edit Build / Env Fields (Priority: Medium)

**Problem:** Build number and environment fields are read-only labels in the run header; users can't easily correct typos mid-run.

**Implementation:**
- In `main_window.py` run header, replace static `QLabel` for Build and Env with a clickable `QLabel` (styled as a chip)
- On click, replace with `QLineEdit` pre-filled with current value
- On Enter / focus-out, save to DB via `repo.update_batch_run_field(run_id, field, value)` and revert to label
- Add `update_batch_run_field()` to `repositories.py`
- Also support editing `jira_name` (the run title) same way

**Files touched:** `main_window.py`, `repositories.py`

---

## Additional Ideas Backlog (Deferred)

| ID | Feature | Notes |
|----|---------|-------|
| A1 | F1 keyboard shortcut overlay | Popup showing all hotkeys |
| A2 | Quick search in case list | Filter by typing in a search bar above list |
| A3 | Drag-to-reorder evidence steps | `QListWidget.setDragDropMode(InternalMove)` |
| A4 | Recent batches panel | List last 10 runs in welcome/idle screen |
| A5 | Step count badge on tray icon | Windows: overlay number via `QSystemTrayIcon` |
| A6 | Color theme toggle | Light / Dark / System |
| A7 | Auto-export on batch complete | Option in Settings to trigger export without opening Export Center |
| A8 | Batch notes field | Free-text notes stored on `batch_run` |
| A9 | HTML report | Future release — lightweight browser-viewable alternative |
| A10 | Duplicate frame detection | Future — hash-compare consecutive screenshots |
| A11 | Elapsed case timer | QTimer on floating widget showing hh:mm per case |

---

## Implementation Order — Status

1. ✅ Issue 3 — Right-click menu contrast (applied in floating_widget.py)
2. ✅ Issue 1 — Auto-minimize (hide_for_capture / restore_after_capture wired)
3. ✅ Issue 2 — Image compression settings (PNG/JPEG, quality, and max resolution)
4. ✅ Issue 4 — Visual clarity (4a color-coded rows, 4b header label, 4c tags, 4d thumbnails done)
5. ✅ Issue 5 — Inline edit Build/Env (_InlineChipEditor widgets in main_window.py)

## Additional Completed Work

- Tabbed workspaces (Phase 3, see docs/ux_improvement_plan.md)
- "Next Block" renamed to "Next Case" throughout
- Active-run context strip added to workspace panel
- "Start This Case" direct-activation button
- "Switch Batch" shortcut in floating widget menu
- Batch progress label (X of Y cases) in left panel
- Export button state feedback (shows ✓ Exported when done)
- Pass/Fail/Skip disabled when no evidence exists
