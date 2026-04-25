# Snapitty — Product Roadmap

## Principle

Snapitty is a **test capture tool**, not a test management tool.

It does not replace TestRail, Zephyr, or Jira. It fills the gap those tools
ignore: the tester is sitting at their desk, executing a case, and needs to
capture what they see — quickly, without admin overhead — and export it as a
signed-off evidence pack.

The test management system tells the tester *what* to test.  
Snapitty records *that it was tested* and *what was found*.

This distinction must be preserved in every feature decision. If a feature
belongs in a test management tool, it does not belong here.

---

## What a Real Testing Session Looks Like

A tester's session has four phases. Every gap below maps to one of these.

```
1. SETUP      Verify environment, confirm build, check test data is ready
2. EXECUTE    Run each case step by step, capture at each step
3. DEFECT     Something fails — document what went wrong, in detail
4. HANDOFF    Package and submit evidence to PM, client, or audit
```

Current Snapitty covers Phase 2 (Execute) well. It has significant gaps in
Setup, Defect, and Handoff.

---

## Free Tier Roadmap

Ordered by impact on the tester's daily workflow.

---

### P1 — Breaks the workflow without these

#### 1.1 Retake / Replace a Step Screenshot

**Problem today:** If a screenshot is bad — page still loading, wrong window
in focus, tooltip already dismissed — the tester must delete the entire step
and re-capture. All the title and note text is lost.

**Solution:** Right-click any step in the evidence list → "Retake Screenshot".
Captures a new screenshot, replaces the image in-place, preserves title/note.
Also expose as a button in the step viewer.

**Data model:** No schema change. Replace `image_path` and `thumbnail_path` in
`evidence_item` and `evidence_attachment` via the existing
`update_evidence_image_fields` repo function.

---

#### 1.2 Paste from Clipboard

**Problem today:** Testers frequently already have a screenshot on the clipboard
from a previous action. There is no way to import it. Snapitty forces a
full-screen recapture even when the image already exists.

**Solution:** A "Paste Screenshot" button (and Ctrl+V shortcut) that reads the
current clipboard image, saves it to the inbox, and enters the normal
attach-and-title flow.

**Data model:** No schema change. `capture_to_inbox` gets a
`capture_from_clipboard()` code path in `capture_service.py`.

---

#### 1.3 Note-Only Step (No Screenshot)

**Problem today:** Testers frequently need to record an observation that has
no visual — a timing measurement ("Response time: 8.3 s"), a console warning
("Deprecated API warning in browser console"), or a negative result ("No
error appeared as expected"). Currently every step requires a screenshot.

**Solution:** "Add Note" button alongside Capture. Creates an `EvidenceItem`
with no `image_path`. In the export, renders as a text-only row with the note
content and a distinct visual style (e.g. light grey background, memo icon).

**Data model:** `evidence_item` already allows empty `image_path`. The exporter
and the step list widget need to handle the empty-image case gracefully.

---

#### 1.4 Defect Reference on Failed Cases

**Problem today:** When a case is marked FAIL, the tester immediately raises a
bug in Jira. There is nowhere in Snapitty to record the defect ID. The
evidence export has no defect linkage, so reviewers cannot cross-reference.

**Solution:** When marking a case FAIL or BLOCKED, show a small dialog:
"Defect ID (optional)" and "Defect summary (optional)". Store in two new
columns on `batch_case`: `defect_id TEXT` and `defect_summary TEXT`. Export
shows these in a highlighted "Defect" row at the top of the failed case's
section.

**Data model:** Schema migration — add `defect_id` and `defect_summary` to
`batch_case`. Migration runs in `init_db()` via `ALTER TABLE IF NOT EXISTS
ALTER COLUMN` pattern (safe for existing databases).

---

#### 1.5 Run-Level Cover Page in Export

**Problem today:** The exported Word document begins immediately with evidence.
Every formal QA evidence pack in practice begins with a cover page: project
name, Jira ticket, tester, date, build, environment, overall result summary,
and a sign-off line. Testers currently build this manually before attaching
the exported document.

**Solution:** Generate a cover page as the first section of every combined and
hybrid export, and as the first page of every split export. Content:

```
Project / Jira ID    JIRA-184
Title                User Login Regression
Tester               Jane Smith
Date                 2026-04-23
Build                v2.4.1-rc3
Environment          UAT
Results              15 PASS  /  3 FAIL  /  2 BLOCKED  /  20 total
```

Followed by a "Tester sign-off" line with a blank underline.

**Data model:** No change. All fields already exist on `batch_run` and
`batch_case`.

---

### P2 — Significant quality-of-life gaps

#### 2.1 Preconditions Visible in the Workspace

**Problem today:** `preconditions` exists on `BatchCase` in the data model and
can be imported via CSV, but is never shown in the workspace UI. A tester
cannot see "Preconditions: User must exist with ADMIN role" before starting
a case without opening the CSV import or the database directly.

**Solution:** Show the preconditions text in the workspace panel below the case
header and meta line, in a distinct style. Make it expandable if long (single
line collapsed, full text on click). Read-only during capture; editable via a
small "Edit" icon.

**Data model:** No change.

---

#### 2.2 Actual vs Expected on Each Step

**Problem today:** A failing step shows a screenshot. The reviewer must infer
what went wrong from the screenshot and any note the tester wrote. For formal
evidence, every failing step should explicitly state "Expected: X | Actual: Y".

**Solution:** Add optional `expected_result` and `actual_result` fields to
`EvidenceItem`. In the step title dialog (shown after capture), add a
collapsible "Document outcome" section with two text areas. Hidden by default
for passing steps, shown by default when the case outcome is FAIL. In the
export, renders as a two-column table row beneath the screenshot.

**Data model:** Add `expected_result TEXT` and `actual_result TEXT` to
`evidence_item`. Both default to empty string. Export renders them only when
non-empty.

---

#### 2.3 Execution Time on the Export

**Problem today:** `started_at` and `finished_at` are stored on every
`BatchCase` but never appear in the export. QA teams use this data for
capacity planning and SLA tracking. The evidence pack is the only artifact
that survives the sprint, so it should contain timing.

**Solution:** Show `started_at → finished_at` and elapsed time in the case
header of every export section. Format: `Executed 10:30 – 10:47  (17 min)`.
Also show total run elapsed time on the cover page.

**Data model:** No change.

---

#### 2.4 Blocked Reason Documentation

**Problem today:** Marking a case BLOCKED records the outcome but captures
nothing about what is blocking it. A blocked case in an evidence pack with no
explanation is useless for post-sprint review.

**Solution:** When the tester selects "BLOCKED" as an outcome, show a required
text field "What is blocking this?" before closing the case. Store in the
`defect_id` / `defect_summary` fields (same as 1.4, shared storage). In the
export, render as a "Blocked by" note box in the case header.

**Data model:** Covered by 1.4 schema change.

---

#### 2.5 Environment Setup Section on the Run

**Problem today:** There is no structured place to document test environment
state before testing begins — browser version, build number visible in the UI,
seed data, test account credentials. Testers either skip this entirely or dump
setup screenshots as evidence steps on the first test case (polluting it).

**Solution:** A dedicated "Environment Setup" section that appears at the top
of every run, before the test case list. It behaves exactly like a test case
internally (stores `EvidenceItem` rows), but is rendered as a separate section
in the export with the heading "Test Environment" and no pass/fail outcome.

**Data model:** Add a boolean flag `is_setup_case BOOLEAN DEFAULT 0` to
`batch_case`. Alternatively, reserve `execution_order = 0` for the setup case
(simpler). The setup case is auto-created when a run starts if the setting
`create_setup_section` is enabled.

---

#### 2.6 Run-Level Notes Field

**Problem today:** There is no free-text notes field on a run. Testers have no
place to record "Environment was unstable — results may not reflect production
behaviour" or "Tests paused for 2 hours due to deployment; resumed at 14:00".
These notes are essential for run-level context.

**Solution:** An editable multi-line text area in the run header (main window),
collapsed by default (shows first line if set). Stored in a new `notes TEXT`
column on `batch_run`. Rendered on the cover page of the export below the
summary table.

**Data model:** Add `notes TEXT DEFAULT ''` to `batch_run`.

---

#### 2.7 Countdown Capture

**Problem today:** The global capture delay setting applies to every capture.
There is no way to trigger a delayed capture for a single step — for example,
to capture a tooltip that disappears on mouse click, a loading state, or a
hover effect.

**Solution:** Long-press or right-click on the Capture button → "Capture in
3 s / 5 s / 10 s". A visible on-screen countdown timer appears (the floating
widget shows a ticking number). After the countdown, the normal capture flow
runs.

**Data model:** No change. Runtime only.

---

#### 2.8 Quick-Switch Monitor per Capture

**Problem today:** The monitor setting is global. QA testers testing a web app
on a second monitor while Snapitty is on the first must go to Settings to
change it. In practice they just leave it wrong and recrop.

**Solution:** Add a small monitor picker to the floating widget action row (a
small "M1 / M2" toggle button, visible only if more than one monitor is
detected). Persists as the active monitor setting.

**Data model:** No change.

---

### P3 — Quality and polish

#### 3.1 Redact / Blur in Annotation

**Problem today:** Test data regularly contains passwords, PII, real email
addresses, and account numbers. Currently there is no way to mask these before
exporting. Teams that work with regulated data (healthcare, finance) cannot
use Snapitty without a blur tool.

**Solution:** Add a Blur/Redact tool to the annotation toolbar — a draggable
rectangle that applies a pixelation or solid-colour fill over a selected region.
This is the single most requested annotation feature in comparable tools.

**Scope:** Annotation dialog only. No backend change.

---

#### 3.2 Export Preview

**Problem today:** The tester cannot see what the export will look like until
after it has been generated and they open the file. If the template or content
is wrong (empty titles, missing images), they only discover this after the
fact.

**Solution:** A read-only preview panel in the Export Center dialog showing
a simplified HTML rendering of the evidence pack (cover page + case summaries
with thumbnail thumbnails). Not a perfect Word replica — just enough to catch
obvious issues (missing titles, no steps captured, wrong environment).

**Scope:** Export Center dialog only. No backend change.

---

#### 3.3 Bulk Step Retitle

**Problem today:** If the tester used the "no prompts" title mode, all steps
end up titled "Step 001", "Step 002", etc. There is no way to bulk-edit titles
after the fact without clicking into each step individually.

**Solution:** A "Review Titles" mode in the evidence step list: click a title
cell inline to edit it, Tab to move to the next, Enter to confirm. Similar to
spreadsheet editing. No dialog involved — just inline editing in the list.

**Scope:** `main_window.py` only.

---

#### 3.4 Drag-to-Reorder Evidence Steps

**Problem today:** Steps are captured in order and cannot be rearranged. If the
tester captured a step out of sequence, they cannot fix the order without
deleting and recapturing.

**Solution:** Enable `QListWidget.setDragDropMode(InternalMove)` on the step
list. On drop, call `repo.reorder_evidence(case_id, ordered_ids)` which already
exists in `repositories.py`.

**Scope:** `main_window.py` — three lines of code plus a signal to the
controller.

---

## Paid Tier Roadmap

The free tier is complete and polished for solo QA testers. The paid tier
addresses team workflows, compliance requirements, and integrations.

---

### PT-1 — Video Recording (Tier 1 paid)

A "Record clip" button alongside the Capture button. Records a short screen
clip (configurable duration: 15 s / 30 s / 60 s / manual stop) and attaches it
as a video step in the evidence. On export, embeds a video thumbnail with a
"Click to play" note, or optionally exports the clip alongside the Word doc.

**Why paid:** Requires `ffmpeg` or similar dependency, significantly increases
export file sizes, and is a power feature not needed by every tester.

---

### PT-2 — Jira API Integration (Tier 1 paid)

Connect to a Jira workspace with an API token. In the batch wizard:
- Type a Jira issue key → auto-populates title, environment, sprint, assignee
- Import test cases linked to the issue (Jira Test Management add-on, or from
  a custom field structure defined in settings)

On batch complete:
- Optionally attach the evidence pack to the Jira issue as a file attachment
- Update the issue status (In Review, Done) via transition

**Why paid:** Requires Jira API credentials, per-workspace configuration, and
ongoing maintenance as Jira's API evolves.

---

### PT-3 — HTML Report Export (Tier 1 paid)

A self-contained `.html` file with embedded base64 images, pass/fail colour
coding, a table of contents, and a cover page. Viewable in any browser with no
software installed. Superior to Word for sharing with external stakeholders.

Renders from the same data used by the DOCX exporter. Uses a Jinja2 template.

**Why paid:** High shareability makes it a compelling upgrade reason. The
underlying data is free; the polished format is the differentiator.

---

### PT-4 — Team / Shared Batch (Tier 2 paid)

Two or more testers execute cases within the same batch run, each from their
own machine. Cases are assigned per tester. Evidence is merged into a single
export.

Requires a lightweight sync layer (SQLite file on a shared network path, or a
hosted relay). The data model supports this without schema changes — multiple
writers with their own `output_root` subdirectories and a merge step at export
time.

**Why paid:** Requires infrastructure (relay server or shared path config) and
a more complex export merge pipeline.

---

### PT-5 — PDF Export (Tier 2 paid)

Convert the generated DOCX to PDF via `docx2pdf` (Windows COM) or LibreOffice
headless. Produces a version-locked, print-ready evidence pack suitable for
compliance audits.

**Why paid:** Windows COM dependency adds complexity; LibreOffice path is
fragile. Worth the effort for compliance customers who will pay for it.

---

### PT-6 — Screenshot Baseline Comparison (Tier 2 paid)

Compare this run's screenshots against a previous run's for the same test case.
Highlights pixel-level differences in red. Useful for regression detection when
the tester knows what the screen *should* look like.

Uses `Pillow.ImageChops.difference`. Match previous run by `test_case_id` and
`step_number`.

**Why paid:** Computationally heavier, appeals to regression-testing teams
with stable UIs. High perceived value justifies tier placement.

---

### PT-7 — Custom Export Templates (Tier 2 paid)

User-supplied DOCX template (`.dotx` file) with the company letterhead,
logo, and custom heading styles. Snapitty populates the template using
`python-docx` content controls.

**Why paid:** Enterprise differentiator. Each enterprise customer will want
their own branding.

---

## What We Will Not Build

These features belong in test management tools, not in Snapitty:

| Feature | Why not here |
|---------|-------------|
| Test case authoring / editing | That is the test management tool's job |
| Defect tracking / bug workflow | That is Jira / Linear's job |
| Test plan scheduling | That is TestRail / Zephyr's job |
| Requirement traceability matrix | That is compliance tool's job |
| CI/CD test result ingestion | That is Allure / ReportPortal's job |
| User management / permissions | Unnecessary for a capture tool |
| Mobile app capture | Different product; different architecture |
| Browser extension | Different product; scope creep |

---

## Data Model Changes Required (Free Tier)

| Migration | Table | Change |
|-----------|-------|--------|
| 1.4 / 2.4 | `batch_case` | Add `defect_id TEXT DEFAULT ''` |
| 1.4 / 2.4 | `batch_case` | Add `defect_summary TEXT DEFAULT ''` |
| 2.2 | `evidence_item` | Add `expected_result TEXT DEFAULT ''` |
| 2.2 | `evidence_item` | Add `actual_result TEXT DEFAULT ''` |
| 2.5 | `batch_case` | Add `is_setup_case INTEGER DEFAULT 0` |
| 2.6 | `batch_run` | Add `notes TEXT DEFAULT ''` |

All migrations are additive (`ALTER TABLE … ADD COLUMN`) and are safe on
existing databases. Snapitty's `init_db()` will apply them at startup using
`CREATE TABLE IF NOT EXISTS` patterns already in use.

---

## Implementation Order (Suggested)

| # | Feature | Effort | Impact |
|---|---------|--------|--------|
| 1 | Drag-to-reorder steps (3.4) | XS | Medium — already has backend | ✓ Done |
| 2 | Retake / replace step (1.1) | S | High — workflow blocker | ✓ Done |
| 3 | Paste from clipboard (1.2) | S | High — saves time every session | ✓ Done |
| 3a | Note-only step (1.3) | S | High — fills a real gap | ✓ Done |
| 4 | Run-level cover page (1.5) | M | High — makes export professional |
| 5 | Note-only step (1.3) | S | High — fills a real gap |
| 6 | Defect reference on fail (1.4) | S | High — evidence completeness |
| 7 | Preconditions visible (2.1) | XS | Medium — data is already there |
| 8 | Execution time on export (2.3) | XS | Medium — data is already there |
| 9 | Run-level notes (2.6) | S | Medium |
| 10 | Blocked reason (2.4) | XS | Medium — shares 1.4 schema |
| 11 | Bulk step retitle (3.3) | S | Medium |
| 12 | Actual vs expected (2.2) | M | High for defect documentation |
| 13 | Redact / blur annotation (3.1) | M | Critical for regulated industries |
| 14 | Countdown capture (2.7) | S | Medium |
| 15 | Environment setup section (2.5) | M | High for formal QA |
| 16 | Export preview (3.2) | M | Medium |
| 17 | Monitor quick-switch (2.8) | S | Low — niche but polished |

Effort scale: XS = <1 hr, S = 1–3 hr, M = half day, L = full day+
