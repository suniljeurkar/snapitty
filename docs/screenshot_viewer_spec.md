# Screenshot Viewer & Annotator — Feature Spec
**Status**: Approved for implementation  
**Target files**: `screenshot_viewer.py` (new), `step_title_dialog.py`, `main_window.py`, `app.py`

---

## 1. Entry Points

| Trigger | Source | Action |
|---|---|---|
| Double-click a step row | Evidence list in MainWindow | Open viewer for that step |
| Future: right-click → "View / Annotate" | Evidence list context menu | Same |

---

## 2. Bug Fix Bundled In

**Step title & note lost on review**  
`StepTitleDialog` does not pre-fill existing `title`/`note` when opened for an already-saved step.  
Fix: add `title: str = ""` and `note: str = ""` constructor params; pre-populate fields on open.

---

## 3. Dialog Layout

```
┌──────────────────────────────────────────────────────────────────┐
│  Step 003 of 8 — [Title field ________________]   [💾 Save]     │
├──────────────────────────────────────────────────────────────────┤
│  [← Prev Shot]  Shot 1 of 2  [Next Shot →]    [+ Recapture]     │
├──────────────────────────────────────────────────────────────────┤
│  Tool bar:                                                       │
│  [↖ Select] [▐▌ Highlight] [□ Rectangle] [○ Ellipse]            │
│  [↗ Arrow]  [T Text]       [✂ Crop]      [↺ Reset]              │
│  ── Color: ● ● ● ● ●   ── Stroke: thin · med · thick           │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│         [ Screenshot canvas — QScrollArea, zoomable ]           │
│                                                                  │
├──────────────────────────────────────────────────────────────────┤
│  Note: [___________________________________________________]     │
│                                          [Close (no save)]      │
└──────────────────────────────────────────────────────────────────┘
```

**Dimensions**: resizable; minimum 800 × 600. Canvas fills available space.

---

## 4. Multi-Shot Navigation

- A "step" can have multiple evidence items (same `step_number`, different `id`).
- On open, all shots for that step are loaded in `step_number` + `created_at` order.
- "Prev Shot / Next Shot" arrows navigate between them.
- Shot counter shows "Shot 1 of N".
- Each shot is independently annotatable and saveable.
- If only 1 shot, the navigation row is hidden.

---

## 5. Annotation Tools

All annotations are drawn on a transparent `QPixmap` overlay stacked above the base image.  
On **Save**, the overlay is composited onto the base image and written to disk.

| Tool | Interaction | Visual |
|---|---|---|
| **Select** | Click an existing annotation to select/move/delete (Del key) | Selection handles shown |
| **Highlight** | Click-drag rectangle | Semi-transparent yellow fill, no border |
| **Rectangle** | Click-drag rectangle | Colored border, no fill |
| **Ellipse** | Click-drag bounding box | Colored border, no fill |
| **Arrow** | Click (tail) → drag → release (head) | Solid line with arrowhead |
| **Text** | Click to place → type inline | Colored text, bg shadow for readability |
| **Crop** | Click-drag → confirm dialog | Replaces base image with cropped region |
| **Reset** | Button click → confirm dialog | Reverts to original captured file |

### Preset Colors
Red `#F2556A` · Orange `#F2B23C` · Green `#3DD17F` · Blue `#4C8DFF` · White `#FFFFFF`  
Default: **Red**

### Stroke Widths
Thin = 2px · Medium = 4px · Thick = 7px  
Default: **Medium**

---

## 6. Undo / Redo

- **Ctrl+Z**: undo last annotation action (remove from annotation list, repaint overlay)
- **Ctrl+Y / Ctrl+Shift+Z**: redo
- Undo stack cleared on Save or Reset
- Crop and Reset are single undo steps
- Max undo depth: 50 steps

---

## 7. Save Behaviour

1. User clicks **Save**.
2. If any annotations exist (overlay is non-empty), show confirmation:  
   > "This will permanently overwrite the captured screenshot with your annotations. The original cannot be recovered. Continue?"  
   - **Overwrite** → composite overlay onto base, save to same file path (JPEG or PNG matching original format), regenerate thumbnail, refresh evidence list.  
   - **Cancel** → return to viewer, nothing saved.
3. If only title/note changed (no annotations), save without confirmation — no image write needed.
4. Title and note are always saved to DB on **Save**, regardless of image changes.

---

## 8. Recapture

1. User clicks **+ Recapture**.
2. Dialog minimises (or hides) with a short delay (same as main capture flow).
3. A new screenshot is taken for the **same evidence item id** — it replaces the existing `image_path` on disk and in DB.
4. Thumbnail is regenerated.
5. Dialog restores showing the new screenshot, annotations cleared.

---

## 9. Zoom

- Scroll wheel: zoom in/out (10% steps, range 25%–400%).
- Zoom level shown as "100%" label in toolbar.
- Fit-to-window button resets to fit.
- Annotations scale correctly with zoom (drawn in image-space, not screen-space).

---

## 10. Keyboard Shortcuts (inside dialog)

| Key | Action |
|---|---|
| Ctrl+S | Save |
| Ctrl+Z | Undo |
| Ctrl+Y / Ctrl+Shift+Z | Redo |
| Del / Backspace | Delete selected annotation |
| Esc | Deselect / cancel current draw |
| ← / → arrow keys | Prev / Next shot |
| H | Switch to Highlight tool |
| R | Switch to Rectangle tool |
| E | Switch to Ellipse tool |
| A | Switch to Arrow tool |
| T | Switch to Text tool |
| C | Switch to Crop tool |
| S | Switch to Select tool |

---

## 11. Data Model

### Annotation object (in-memory only until Save)
```python
@dataclass
class Annotation:
    kind: str          # "highlight" | "rect" | "ellipse" | "arrow" | "text"
    x1: float          # image-space coordinates (0.0–1.0 relative OR absolute px)
    y1: float
    x2: float
    y2: float
    color: str         # hex string
    stroke: int        # px
    text: str = ""     # for kind=="text"
```

Stored as a list `_annotations: list[Annotation]` on the canvas widget.  
Undo stack mirrors this list.

---

## 12. Files Changed

| File | Change |
|---|---|
| `src/ui/dialogs/screenshot_viewer.py` | **New** — full viewer + annotator dialog |
| `src/ui/dialogs/step_title_dialog.py` | Add `title`/`note` pre-fill params |
| `src/ui/main_window.py` | `itemDoubleClicked` → emit `sig_view_step(evidence_id)` |
| `src/app.py` | Connect `sig_view_step` → open `ScreenshotViewerDialog` |
| `src/storage/repositories.py` | `get_evidence_item(id)`, `update_evidence_image_path(id, path)` (if not already present) |
| `src/services/capture_service.py` | `recapture_step(evidence_id)` helper (capture + replace file + regenerate thumb) |

---

## 13. Out of Scope (deferred)

- Non-destructive annotation layer saved separately as metadata
- PDF export of annotated screenshots
- Annotation templates / saved presets
- Video / GIF recording annotation
- Blur / redact tool (for hiding sensitive data)

---

## 14. Implementation Order

1. **Bug fix** — `StepTitleDialog` pre-fill (10 min, standalone, no risk)
2. **Signal + entry point** — `sig_view_step` in main_window + app.py wiring (15 min)
3. **Viewer shell** — dialog with scroll canvas, shot navigation, title/note save (1–2 h)
4. **Annotation engine** — overlay pixmap, draw tools, undo stack (2–3 h)
5. **Save + overwrite flow** — composite + file write + thumb regenerate (30 min)
6. **Recapture** — reuse existing capture flow, replace evidence item (30 min)
7. **Zoom** — scale canvas, coordinate mapping (30 min)
8. **Keyboard shortcuts + polish** (30 min)
