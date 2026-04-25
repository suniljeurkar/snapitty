# Performance And Stability Review

## Current Risk Areas

1. Capture runs on the UI thread.
   - Full-screen capture, active-window capture, thumbnail generation, and crop
     processing can briefly freeze the interface.
   - The configured hide delay also uses a blocking sleep.

2. Large screenshots are edited in memory.
   - The screenshot editor uses full-resolution pixmaps and working copies.
   - Very large or multi-monitor captures can feel heavy during zoom, redraw,
     crop, recapture, or save.

3. Export can be expensive.
   - DOCX generation already runs in a worker thread, which is good.
   - Large evidence packs can still take time and should keep clear progress
     messaging.

4. Logs were not persistent enough for packaged-app diagnosis.
   - Console logs are not useful in a windowed installer build.
   - This has been improved with app-data log files.

## Changes Made

- Added rotating file logging:
  - `snapitty.log`
  - `snapitty.log.1` through `.5`
- Added crash traceback logging:
  - `snapitty_crash.log`
- Logs are stored under the user app-data Snapitty logs folder.
- Finish Batch now opens the export flow, so users do not wonder where the file
  was generated.
- Export dialog now shows the default export destination.

## Recommended Next Improvements

1. Move capture and thumbnail generation to a worker thread.
2. Replace blocking hide-delay sleep with `QTimer`.
3. Add a small busy overlay/status while capture is in progress.
4. Add image-size guardrails for very large captures.
5. Add "Open Logs" action in Settings or tray.
6. Add telemetry-free diagnostics bundle export:
   - app log
   - crash log
   - app version
   - Python/PySide version
   - Windows version
   - active settings, excluding private paths if requested

## User-Facing Logging Location

On Windows:

```text
%LOCALAPPDATA%\Snapitty\logs
```

Files:

```text
snapitty.log
snapitty_crash.log
```
