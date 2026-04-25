# UI Visibility And Timestamp Plan

Approved scope:

- Keep Snapitty Dark as the default theme.
- Make the app readable in both Snapitty Dark and System theme.
- Avoid transparent or borderless controls where users need to see actions quickly.
- Make tab close controls visible and predictable.
- Fix evidence capture rows so thumbnails, labels, metadata, and action buttons do not overlap.
- Add separate timestamp display settings for the application and exported documents.

## Changes

1. Visibility and contrast
   - Strengthen borders on normal, ghost, row icon, and destructive buttons.
   - Use stable foreground/background colors for selected items in both dark and light modes.
   - Make tab close buttons use explicit button widgets with icons instead of relying on hard-to-see native tab close controls.

2. Evidence row layout
   - Use the custom evidence row widget as the only visual row surface.
   - Remove duplicate list-item thumbnail icons when a row widget is present.
   - Split row content into fixed thumbnail, flexible text, metadata, and action areas.
   - Keep row heights stable for step and shot rows.

3. Timestamp settings
   - Add `show_capture_times_app`, default `false`.
   - Add `show_capture_times_export`, default `false`.
   - App setting controls whether step and shot rows show captured times.
   - Export setting controls whether DOCX evidence blocks include the `Captured:` timestamp.

4. Verification
   - Run Python compile check.
   - Run the test suite.
   - Review the relevant UI code paths for dark/system theme behavior.
