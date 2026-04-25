// Snapitty floating-widget icon set.
//
// Goals:
// - Drawn as crisp 20-px strokes on a 24×24 grid, so they read at small sizes.
// - Single-color (currentColor) so each icon inherits the state color from its
//   button (amber / red / green).
// - Match the visual DNA of the Snapitty teal capture mark: slightly rounded
//   terminals, geometric, no filigree.

const IconBase = ({ size = 18, children, stroke = 2, fill = 'none' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24"
       fill={fill} stroke="currentColor" strokeWidth={stroke}
       strokeLinecap="round" strokeLinejoin="round"
       style={{ display: 'block' }}>
    {children}
  </svg>
);

// The teal "snap dot" — kept as our brand anchor on Capture.
const CaptureDot = ({ size = 14 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" style={{ display: 'block' }}>
    <defs>
      <radialGradient id="cap-dot-g" cx="0.35" cy="0.3" r="0.9">
        <stop offset="0%"  stopColor="#6EE7DE" />
        <stop offset="55%" stopColor="#21C7B8" />
        <stop offset="100%" stopColor="#0F8F86" />
      </radialGradient>
    </defs>
    <circle cx="12" cy="12" r="10" fill="url(#cap-dot-g)" />
    <circle cx="9" cy="9" r="2.6" fill="white" opacity="0.55" />
  </svg>
);

// Focus-brackets "capture region" glyph — reads as: snap a frame.
const IconCaptureFrame = ({ size = 18 }) => (
  <IconBase size={size} stroke={2.2}>
    <path d="M4 8.5 V6 A2 2 0 0 1 6 4 H8.5" />
    <path d="M15.5 4 H18 A2 2 0 0 1 20 6 V8.5" />
    <path d="M20 15.5 V18 A2 2 0 0 1 18 20 H15.5" />
    <path d="M8.5 20 H6 A2 2 0 0 1 4 18 V15.5" />
    <circle cx="12" cy="12" r="2.5" fill="currentColor" stroke="none" />
  </IconBase>
);

// Marquee / crop — dashed selection with a drag corner.
const IconCrop = ({ size = 18 }) => (
  <IconBase size={size} stroke={2}>
    <path d="M6 3 V17 A1 1 0 0 0 7 18 H21" />
    <path d="M3 7 H17 A1 1 0 0 1 18 8 V22" />
    <path d="M18 18 L18 21 M18 18 L21 18" strokeWidth="2.4" />
  </IconBase>
);

// Overflow · three dots arranged vertically (was a slashy "><" before, which
// felt like a close button). Dots read as "menu" universally.
const IconMore = ({ size = 18 }) => (
  <IconBase size={size} stroke={0} fill="currentColor">
    <circle cx="12" cy="5"  r="1.7" />
    <circle cx="12" cy="12" r="1.7" />
    <circle cx="12" cy="19" r="1.7" />
  </IconBase>
);

// ─────────────────────────────────────────────────────────────
// Pause / Stop / Done — the three that needed rework.
// Each uses a 2-px rounded stroke and sits inside a 24-px box so the
// optical weight matches when they're in a row.
// ─────────────────────────────────────────────────────────────

// Pause — soft rounded rects (not sharp bars). Reads friendlier than the
// industrial "||" you usually see in media players.
const IconPause = ({ size = 16 }) => (
  <IconBase size={size} stroke={0} fill="currentColor">
    <rect x="7"  y="5" width="3.2" height="14" rx="1.3" />
    <rect x="13.8" y="5" width="3.2" height="14" rx="1.3" />
  </IconBase>
);

// Stop — rounded square (not a sharp █). Feels deliberate, not destructive.
const IconStop = ({ size = 16 }) => (
  <IconBase size={size} stroke={0} fill="currentColor">
    <rect x="5.5" y="5.5" width="13" height="13" rx="2.4" />
  </IconBase>
);

// Done / Finish — a circled check. Check alone is fine, but a ring around it
// separates it from the "Pass" verdict used elsewhere in the main window.
// This is "finish the whole batch", not "this step passed".
const IconDone = ({ size = 16 }) => (
  <IconBase size={size} stroke={2.2}>
    <circle cx="12" cy="12" r="8.5" />
    <path d="M8.2 12.2 L11 15 L15.8 9.6" />
  </IconBase>
);

// Drag handle · vertical dots pair, used on the draggable chrome edge.
const IconGrip = ({ size = 14 }) => (
  <IconBase size={size} stroke={0} fill="currentColor">
    <circle cx="9"  cy="6"  r="1.2" />
    <circle cx="9"  cy="12" r="1.2" />
    <circle cx="9"  cy="18" r="1.2" />
    <circle cx="15" cy="6"  r="1.2" />
    <circle cx="15" cy="12" r="1.2" />
    <circle cx="15" cy="18" r="1.2" />
  </IconBase>
);

// Resume · play triangle for paused state.
const IconResume = ({ size = 16 }) => (
  <IconBase size={size} stroke={0} fill="currentColor">
    <path d="M7.5 5.5 L18 12 L7.5 18.5 Z" />
  </IconBase>
);

Object.assign(window, {
  CaptureDot, IconCaptureFrame, IconCrop, IconMore,
  IconPause, IconStop, IconDone, IconGrip, IconResume,
});
