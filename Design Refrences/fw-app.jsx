// Present the 3 directions on a design canvas.
// Each artboard shows: the widget at all three states, on a darkened desktop
// mock so the glow reads honestly — plus a spec block + rationale.

const { DesignCanvas, DCSection, DCArtboard } = window;
const { VariantA, VariantB, VariantC } = window;
const {
  IconPause, IconStop, IconDone, IconResume,
  IconCrop, IconMore, IconCaptureFrame, CaptureDot,
} = window;

const DESKTOP_BG =
  'linear-gradient(135deg, #1a1f2a 0%, #222b3a 40%, #2a3548 100%)';

function Stage({ children, label }) {
  return (
    <div style={{
      background: DESKTOP_BG,
      padding: '22px 18px 18px',
      borderBottom: '1px solid rgba(10,26,51,0.08)',
      position: 'relative',
    }}>
      {/* Fake "app under test" window edges in the background */}
      <div style={{
        position: 'absolute', inset: 12,
        background: 'rgba(255,255,255,0.03)',
        border: '1px solid rgba(255,255,255,0.05)',
        borderRadius: 6, pointerEvents: 'none',
      }} />
      <div style={{
        position: 'absolute', top: 20, left: 28, right: 28, height: 14,
        background: 'rgba(255,255,255,0.04)', borderRadius: 3,
        pointerEvents: 'none',
      }} />
      <div style={{
        position: 'relative',
        display: 'flex', alignItems: 'flex-start', justifyContent: 'space-around',
        gap: 12, paddingTop: 24,
      }}>
        {children}
      </div>
      <div style={{
        position: 'absolute', bottom: 8, left: 0, right: 0, textAlign: 'center',
        fontFamily: 'ui-monospace, Consolas, monospace', fontSize: 9.5,
        letterSpacing: '0.16em', textTransform: 'uppercase',
        color: 'rgba(255,255,255,0.35)',
      }}>{label}</div>
    </div>
  );
}

function Labeled({ state, Variant }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}>
      <Variant state={state} />
      <div style={{
        fontFamily: 'ui-monospace, Consolas, monospace', fontSize: 9.5,
        color: 'rgba(255,255,255,0.55)', letterSpacing: '0.14em',
        textTransform: 'uppercase',
      }}>{state}</div>
    </div>
  );
}

function IconStrip() {
  // Quick "icon set" display so the user can judge the glyphs alone.
  const swatch = [
    { name: 'Pause',   color: '#F2B23C', I: IconPause },
    { name: 'Resume',  color: '#F2B23C', I: IconResume },
    { name: 'Stop',    color: '#F2556A', I: IconStop },
    { name: 'Done',    color: '#3DD17F', I: IconDone },
    { name: 'Crop',    color: '#A7B3C7', I: IconCrop },
    { name: 'More',    color: '#A7B3C7', I: IconMore },
    { name: 'Capture', color: '#E6ECF5', I: IconCaptureFrame },
  ];
  return (
    <div style={{
      display: 'flex', gap: 14, flexWrap: 'wrap',
      padding: '14px 16px', background: '#0E1520',
    }}>
      {swatch.map(s => (
        <div key={s.name} style={{
          display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6,
          width: 56,
        }}>
          <div style={{
            width: 44, height: 44, borderRadius: 10,
            background: 'rgba(255,255,255,0.04)',
            border: '1px solid rgba(255,255,255,0.06)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            color: s.color,
          }}>
            <s.I size={20} />
          </div>
          <div style={{
            fontFamily: 'ui-monospace, Consolas, monospace', fontSize: 9.5,
            color: 'rgba(255,255,255,0.55)', letterSpacing: '0.1em',
            textTransform: 'uppercase',
          }}>{s.name}</div>
        </div>
      ))}
      <div style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6,
        width: 56,
      }}>
        <div style={{
          width: 44, height: 44, borderRadius: 10,
          background: 'rgba(255,255,255,0.04)',
          border: '1px solid rgba(255,255,255,0.06)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
        }}>
          <CaptureDot size={22} />
        </div>
        <div style={{
          fontFamily: 'ui-monospace, Consolas, monospace', fontSize: 9.5,
          color: 'rgba(255,255,255,0.55)', letterSpacing: '0.1em',
          textTransform: 'uppercase',
        }}>Snap · Mark</div>
      </div>
    </div>
  );
}

function Caption({ title, subtitle, trade, spec }) {
  return (
    <div style={{ padding: '16px 22px 20px', background: '#fff',
      fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI Variable", "Segoe UI", system-ui, sans-serif' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, marginBottom: 8 }}>
        <div style={{ fontSize: 16, fontWeight: 600, color: '#0A1A33', letterSpacing: '-0.01em' }}>{title}</div>
        <div style={{
          fontSize: 10, padding: '2px 7px', borderRadius: 10,
          background: '#EAF2FF', color: '#1E6FD9',
          fontFamily: 'ui-monospace, Consolas, monospace',
          textTransform: 'uppercase', letterSpacing: '0.1em',
        }}>{subtitle}</div>
      </div>
      <div style={{ fontSize: 12.5, lineHeight: 1.55, color: 'rgba(10,26,51,0.72)', textWrap: 'pretty', marginBottom: 10 }}>{trade}</div>
      <div style={{
        fontFamily: 'ui-monospace, Consolas, monospace', fontSize: 11,
        color: 'rgba(10,26,51,0.6)', lineHeight: 1.6,
        background: '#F6F4EF', border: '1px solid rgba(10,26,51,0.08)',
        borderRadius: 6, padding: '8px 10px',
      }}>{spec}</div>
    </div>
  );
}

function App() {
  return (
    <DesignCanvas>

      <DCSection id="icons" title="Icon set · pause · stop · done · more"
        subtitle="Redrawn on a 24-px grid, single-color, softened terminals so they don't read as media-player glyphs">
        <DCArtboard id="glyphs" label="Glyph set · all states" width={640} height={160}>
          <IconStrip />
        </DCArtboard>
      </DCSection>

      <DCSection id="variants" title="Three floating-widget directions"
        subtitle="All at 168-px wide · giant Capture · clear outer glow on state · new pause / stop / done glyphs">

        <DCArtboard id="A" label="A · One hero button" width={620} height={400}>
          <div style={{ background: '#fff', height: '100%', display: 'flex', flexDirection: 'column' }}>
            <Stage label="A · One hero button · idle / active / paused">
              <Labeled state="idle"   Variant={VariantA} />
              <Labeled state="active" Variant={VariantA} />
              <Labeled state="paused" Variant={VariantA} />
            </Stage>
            <Caption
              title="One hero button"
              subtitle="Concept A · cleanest"
              trade="Top row is 100% Capture + a single ⋮ overflow that carries crop and every secondary command. The action row below shrinks to the three verbs you actually reach for — pause, stop, done — with labels. Tiniest visual noise, largest primary target."
              spec="W 168 · H 118 · pad 10 · Capture 48h · overflow 48×48 · action row 28h · context strip 14h"
            />
          </div>
        </DCArtboard>

        <DCArtboard id="B" label="B · Capture + Crop twins" width={620} height={400}>
          <div style={{ background: '#fff', height: '100%', display: 'flex', flexDirection: 'column' }}>
            <Stage label="B · Capture + Crop twins · idle / active / paused">
              <Labeled state="idle"   Variant={VariantB} />
              <Labeled state="active" Variant={VariantB} />
              <Labeled state="paused" Variant={VariantB} />
            </Stage>
            <Caption
              title="Capture + Crop twins"
              subtitle="Concept B · familiar"
              trade="Keeps the current Capture-beside-Crop mental model but re-weights them so Capture is unambiguously primary (gradient + teal mark) and Crop is a quieter, same-height sibling. Secondary row is icon-only and compact, ⋮ lives at the far right where the old close-looking glyph used to sit."
              spec="W 168 · H 118 · Capture 44h + Crop 40×44 · icon row 28h · glyph size 13–14 px"
            />
          </div>
        </DCArtboard>

        <DCArtboard id="C" label="C · Heads-up display" width={620} height={400}>
          <div style={{ background: '#fff', height: '100%', display: 'flex', flexDirection: 'column' }}>
            <Stage label="C · Heads-up · case ID + step + elapsed">
              <Labeled state="idle"   Variant={VariantC} />
              <Labeled state="active" Variant={VariantC} />
              <Labeled state="paused" Variant={VariantC} />
            </Stage>
            <Caption
              title="Heads-up display"
              subtitle="Concept C · most informative"
              trade="Adds a thin HUD strip at the top — case ID, step, elapsed — so testers glance at the floater for status instead of tabbing to the main window. Secondary actions collapse into a grouped micro-toolbar. Trade-off: most dense of the three; glyphs get smaller."
              spec="W 168 · H 126 · HUD 18h · Capture 42h + Crop 38×42 · toolbar 28h · glyphs 13 px"
            />
          </div>
        </DCArtboard>

      </DCSection>

    </DesignCanvas>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
