// Three floating-widget directions, each at the current ~168×112 footprint.
//
// Shared constraints from the user:
//   · giant Capture button (primary action, clear hit target)
//   · keep the other options accessible (crop + overflow/menu + pause/stop/done)
//   · clear outer glow to communicate state (idle / active / paused)
//   · no auto-shrink; OS hides it when focus leaves the app
//   · pause / stop / done icons redrawn (see fw-icons.jsx)
//
// All three share the same color system & are drawn with the same icon set so
// the differentiator is layout / emphasis, not style.

const {
  CaptureDot, IconCaptureFrame, IconCrop, IconMore,
  IconPause, IconStop, IconDone, IconGrip, IconResume,
} = window;

const FW = {
  // Palette
  shellIdle:   'rgba(14, 21, 32, 0.92)',
  shellBorder: 'rgba(255,255,255,0.09)',
  innerHi:     'rgba(255,255,255,0.06)',
  text:        '#E6ECF5',
  text2:       '#A7B3C7',
  muted:       '#6E7B93',
  accent:      '#4C8DFF',
  paused:      '#F2B23C',
  stop:        '#F2556A',
  done:        '#3DD17F',

  // Shadow recipes
  shadowIdle:   '0 18px 40px rgba(0,0,0,0.55), inset 0 1px 0 rgba(255,255,255,0.06)',
  shadowActive: '0 18px 40px rgba(0,0,0,0.55), 0 0 0 1px rgba(76,141,255,0.35), 0 0 28px rgba(76,141,255,0.22), inset 0 1px 0 rgba(255,255,255,0.06)',
  shadowPaused: '0 18px 40px rgba(0,0,0,0.55), 0 0 0 1px rgba(242,178,60,0.35), 0 0 22px rgba(242,178,60,0.18), inset 0 1px 0 rgba(255,255,255,0.06)',
};

function stateShadow(state) {
  if (state === 'active') return FW.shadowActive;
  if (state === 'paused') return FW.shadowPaused;
  return FW.shadowIdle;
}
function stateBorder(state) {
  if (state === 'active') return 'rgba(76,141,255,0.4)';
  if (state === 'paused') return 'rgba(242,178,60,0.4)';
  return FW.shellBorder;
}

// Shared capture button — "giant" primary. Used by all three variants.
function BigCapture({ label = 'Capture', height = 48, onlyIcon = false, shortcut }) {
  return (
    <button style={{
      height, flex: 1,
      display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10,
      background: 'linear-gradient(180deg, #324263 0%, #1D2941 100%)',
      color: FW.text, border: '1px solid rgba(255,255,255,0.08)',
      borderTop: '1px solid rgba(255,255,255,0.14)',
      borderRadius: 10, cursor: 'pointer', padding: '0 14px',
      fontFamily: 'inherit', fontSize: 13, fontWeight: 600,
      letterSpacing: '-0.005em',
      boxShadow: 'inset 0 -1px 0 rgba(0,0,0,0.25), 0 2px 0 rgba(0,0,0,0.18)',
    }}>
      <CaptureDot size={16} />
      {!onlyIcon && <span>{label}</span>}
      {shortcut && <span style={{
        fontFamily: 'ui-monospace, Consolas, monospace', fontSize: 10,
        color: 'rgba(230,236,245,0.55)',
        background: 'rgba(0,0,0,0.25)', padding: '1px 6px', borderRadius: 3,
        marginLeft: 'auto',
      }}>{shortcut}</span>}
    </button>
  );
}

// Square ghost button (crop, overflow).
function GhostSquare({ size = 48, color = FW.text2, children, onHoverColor }) {
  return (
    <button style={{
      width: size, height: size, flexShrink: 0,
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: 'rgba(255,255,255,0.04)', color,
      border: '1px solid rgba(255,255,255,0.06)',
      borderRadius: 10, cursor: 'pointer', padding: 0,
    }}>{children}</button>
  );
}

// Small tinted action button used for pause/stop/done in some variants.
function TintButton({ color, bg, border, children, width, label }) {
  return (
    <button style={{
      flex: width ? 'none' : 1, width,
      height: 28, display: 'flex', alignItems: 'center', justifyContent: 'center',
      gap: 6, background: bg, color, border: `1px solid ${border}`,
      borderRadius: 7, cursor: 'pointer', padding: '0 10px',
      fontFamily: 'inherit', fontSize: 11, fontWeight: 500,
    }}>
      {children}
      {label && <span>{label}</span>}
    </button>
  );
}

// Context strip — the thin bottom bar showing current case / step.
function ContextStrip({ state, caseId, step, elapsed }) {
  const accent = state === 'paused' ? FW.paused
              : state === 'active' ? FW.accent
              : FW.muted;
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 8,
      fontFamily: 'ui-monospace, Consolas, monospace',
      fontSize: 10, color: FW.muted, letterSpacing: '0.04em',
      padding: '0 2px',
    }}>
      <span style={{
        width: 6, height: 6, borderRadius: 50,
        background: accent,
        boxShadow: state === 'active' ? `0 0 8px ${accent}` : 'none',
      }} />
      <span style={{ color: FW.text2, fontWeight: 500 }}>{caseId}</span>
      <span style={{ opacity: 0.5 }}>·</span>
      <span>{step}</span>
      <span style={{ marginLeft: 'auto', color: accent }}>{elapsed}</span>
    </div>
  );
}

// ─── Variant A · "One hero button" ────────────────────────────────────
// The entire top row is a 48-px Capture button. Crop + overflow collapse
// into a single right-edge button (overflow menu contains crop, add-to-step,
// batch, settings, etc.). Pause / Stop / Done are a single 28-px tint row.
// Cleanest, most focused. Trade-off: crop is one extra click.
function VariantA({ state = 'active' }) {
  return (
    <div style={{
      width: 168, padding: 10,
      background: FW.shellIdle, backdropFilter: 'blur(18px)',
      border: `1px solid ${stateBorder(state)}`,
      borderRadius: 14, boxShadow: stateShadow(state),
      display: 'flex', flexDirection: 'column', gap: 8,
    }}>
      {/* Drag handle strip */}
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        height: 10, color: 'rgba(255,255,255,0.18)', cursor: 'grab', marginTop: -2,
      }}>
        <svg width="24" height="6" viewBox="0 0 24 6">
          <circle cx="4"  cy="3" r="1.2" fill="currentColor" />
          <circle cx="12" cy="3" r="1.2" fill="currentColor" />
          <circle cx="20" cy="3" r="1.2" fill="currentColor" />
        </svg>
      </div>

      <div style={{ display: 'flex', gap: 6 }}>
        <BigCapture height={48} shortcut="PrtSc" />
        <GhostSquare size={48} color={FW.text2}>
          <IconMore size={18} />
        </GhostSquare>
      </div>

      <div style={{ display: 'flex', gap: 6 }}>
        {state === 'paused' ? (
          <TintButton color={FW.paused} bg="rgba(242,178,60,0.18)" border="rgba(242,178,60,0.35)" label="Resume">
            <IconResume size={13} />
          </TintButton>
        ) : (
          <TintButton color={FW.paused} bg="rgba(242,178,60,0.14)" border="rgba(242,178,60,0.3)" label="Pause">
            <IconPause size={13} />
          </TintButton>
        )}
        <TintButton color={FW.stop} bg="rgba(242,85,106,0.14)" border="rgba(242,85,106,0.3)" width={36}>
          <IconStop size={13} />
        </TintButton>
        <TintButton color={FW.done} bg="rgba(61,209,127,0.14)" border="rgba(61,209,127,0.3)" width={36}>
          <IconDone size={14} />
        </TintButton>
      </div>

      <ContextStrip state={state}
        caseId="TC-04"
        step={state === 'idle' ? 'idle' : 'Step 007'}
        elapsed={state === 'paused' ? '—' : '02:14'} />
    </div>
  );
}

// ─── Variant B · "Capture · Crop twins, hover-reveal secondaries" ─────
// Top row is split 70/30: giant Capture + an equal-height Crop button (not a
// tiny square). Pause / Stop / Done are icon-only pills on a single row —
// tooltips on hover, labels appear on the context strip.
// Closest to what you have now, but re-weighted + new glyphs.
function VariantB({ state = 'active' }) {
  return (
    <div style={{
      width: 168, padding: 10,
      background: FW.shellIdle, backdropFilter: 'blur(18px)',
      border: `1px solid ${stateBorder(state)}`,
      borderRadius: 14, boxShadow: stateShadow(state),
      display: 'flex', flexDirection: 'column', gap: 8,
    }}>
      <div style={{ display: 'flex', gap: 6 }}>
        <BigCapture height={44} />
        <button style={{
          width: 40, height: 44, flexShrink: 0,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          background: 'linear-gradient(180deg, #1D2941 0%, #131B2A 100%)',
          color: FW.text2, border: '1px solid rgba(255,255,255,0.06)',
          borderRadius: 10, cursor: 'pointer',
        }}>
          <IconCrop size={17} />
        </button>
      </div>

      <div style={{ display: 'flex', gap: 6 }}>
        {state === 'paused' ? (
          <TintButton color={FW.paused} bg="rgba(242,178,60,0.18)" border="rgba(242,178,60,0.35)" width={36}>
            <IconResume size={13} />
          </TintButton>
        ) : (
          <TintButton color={FW.paused} bg="rgba(242,178,60,0.14)" border="rgba(242,178,60,0.3)" width={36}>
            <IconPause size={13} />
          </TintButton>
        )}
        <TintButton color={FW.stop} bg="rgba(242,85,106,0.14)" border="rgba(242,85,106,0.3)" width={36}>
          <IconStop size={13} />
        </TintButton>
        <TintButton color={FW.done} bg="rgba(61,209,127,0.14)" border="rgba(61,209,127,0.3)" width={36}>
          <IconDone size={14} />
        </TintButton>
        <div style={{ flex: 1 }} />
        <GhostSquare size={28} color={FW.muted}>
          <IconMore size={14} />
        </GhostSquare>
      </div>

      <ContextStrip state={state}
        caseId="TC-04"
        step={state === 'idle' ? 'idle' : 'Step 007'}
        elapsed={state === 'paused' ? 'paused' : '02:14'} />
    </div>
  );
}

// ─── Variant C · "Heads-up display" ──────────────────────────────────
// Re-frames the widget as an information panel first, action panel second.
// Top: case ID + step + elapsed, prominent. Middle: giant Capture + Crop.
// Bottom: consolidated Pause/Stop/Done with a single "⋮" overflow.
// The overall shape is still ~168×112 but reads more like a mini dashboard.
function VariantC({ state = 'active' }) {
  const accent = state === 'paused' ? FW.paused
              : state === 'active' ? FW.accent
              : FW.muted;
  return (
    <div style={{
      width: 168, padding: 10,
      background: FW.shellIdle, backdropFilter: 'blur(18px)',
      border: `1px solid ${stateBorder(state)}`,
      borderRadius: 14, boxShadow: stateShadow(state),
      display: 'flex', flexDirection: 'column', gap: 8,
    }}>
      {/* HUD header */}
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '2px 4px 0',
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          <span style={{
            width: 7, height: 7, borderRadius: 50, background: accent,
            boxShadow: state === 'active' ? `0 0 10px ${accent}` : 'none',
          }} />
          <span style={{
            fontFamily: 'ui-monospace, Consolas, monospace', fontSize: 11,
            color: FW.text, fontWeight: 600, letterSpacing: '0.02em',
          }}>TC-04</span>
          <span style={{ color: FW.muted, fontSize: 11 }}>·</span>
          <span style={{
            fontFamily: 'ui-monospace, Consolas, monospace', fontSize: 10,
            color: FW.text2, letterSpacing: '0.04em',
          }}>S·007</span>
        </div>
        <span style={{
          fontFamily: 'ui-monospace, Consolas, monospace', fontSize: 11,
          color: accent, fontVariantNumeric: 'tabular-nums',
        }}>{state === 'paused' ? 'PAUSED' : '02:14'}</span>
      </div>

      {/* Action row */}
      <div style={{ display: 'flex', gap: 6 }}>
        <BigCapture height={42} />
        <button style={{
          width: 38, height: 42, flexShrink: 0,
          background: 'linear-gradient(180deg, #1D2941 0%, #131B2A 100%)',
          color: FW.text2, border: '1px solid rgba(255,255,255,0.06)',
          borderRadius: 10, cursor: 'pointer',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
        }}><IconCrop size={16} /></button>
      </div>

      {/* Secondary row — icon-only, equal widths */}
      <div style={{
        display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 4,
        padding: 2, background: 'rgba(0,0,0,0.2)', borderRadius: 8,
        border: '1px solid rgba(255,255,255,0.03)',
      }}>
        {state === 'paused' ? (
          <MiniGlyph color={FW.paused}><IconResume size={13} /></MiniGlyph>
        ) : (
          <MiniGlyph color={FW.paused}><IconPause size={13} /></MiniGlyph>
        )}
        <MiniGlyph color={FW.stop}><IconStop size={13} /></MiniGlyph>
        <MiniGlyph color={FW.done}><IconDone size={14} /></MiniGlyph>
        <MiniGlyph color={FW.text2}><IconMore size={14} /></MiniGlyph>
      </div>
    </div>
  );
}

function MiniGlyph({ color, children }) {
  return (
    <button style={{
      height: 24, display: 'flex', alignItems: 'center', justifyContent: 'center',
      background: 'transparent', color, border: 'none', borderRadius: 5,
      cursor: 'pointer', padding: 0,
    }}>{children}</button>
  );
}

Object.assign(window, { VariantA, VariantB, VariantC });
