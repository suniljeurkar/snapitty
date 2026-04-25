// Snapitty — app icon exploration canvas.
//
// Layout: one artboard per concept. Each artboard shows:
//   · the hero 256×256 icon centered on a warm surface
//   · a small row of size previews (128 / 64 / 32 / 16) to stress-test legibility
//   · a macOS dock and a Windows taskbar mockup so we can see it in situ
//   · a short rationale caption
//
// All five concepts share palette + rounded-square base; the differentiator is
// the interior composition.

const { DesignCanvas, DCSection, DCArtboard } = window;

const ARTBOARD_W = 560;
const ARTBOARD_H = 720;

function Hero({ Icon }) {
  return (
    <div style={{
      width: '100%', display: 'flex', justifyContent: 'center',
      padding: '28px 0 18px', background:
        'radial-gradient(ellipse at 50% 40%, #ffffff 0%, #f4f1ec 60%, #ebe7e0 100%)',
    }}>
      <div style={{
        filter: 'drop-shadow(0 22px 40px rgba(10,26,51,0.22)) drop-shadow(0 4px 10px rgba(10,26,51,0.12))',
        borderRadius: 56,
      }}>
        <Icon size={256} />
      </div>
    </div>
  );
}

function SizeRow({ Icon }) {
  const sizes = [128, 64, 32, 16];
  return (
    <div style={{
      display: 'flex', alignItems: 'flex-end', justifyContent: 'center',
      gap: 22, padding: '18px 24px 10px', background: '#fbfaf7',
      borderTop: '1px solid rgba(10,26,51,0.06)',
    }}>
      {sizes.map(s => (
        <div key={s} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6 }}>
          <div style={{
            filter: s >= 64 ? 'drop-shadow(0 3px 6px rgba(10,26,51,0.18))' : 'none',
          }}>
            <Icon size={s} />
          </div>
          <div style={{
            fontSize: 10, color: 'rgba(10,26,51,0.45)', fontFamily:
            'ui-monospace, SFMono-Regular, Menlo, monospace', letterSpacing: 0.5,
          }}>{s}px</div>
        </div>
      ))}
    </div>
  );
}

function MacDock({ Icon }) {
  return (
    <div style={{
      padding: '14px 18px 18px', background: '#fbfaf7',
    }}>
      <div style={{
        fontSize: 10, color: 'rgba(10,26,51,0.45)', fontFamily:
        'ui-monospace, SFMono-Regular, Menlo, monospace', letterSpacing: 0.5,
        textTransform: 'uppercase', marginBottom: 8,
      }}>macOS dock · 56px</div>
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        gap: 10, padding: '10px 14px',
        background: 'linear-gradient(180deg, rgba(255,255,255,0.8), rgba(255,255,255,0.55))',
        backdropFilter: 'blur(12px)',
        borderRadius: 20,
        border: '1px solid rgba(10,26,51,0.08)',
        boxShadow: '0 10px 30px rgba(10,26,51,0.12), inset 0 1px 0 rgba(255,255,255,0.6)',
      }}>
        {['#E8A5A5', '#A5C8E8', '#B5E8A5'].map((c, i) => (
          <div key={i} style={{
            width: 44, height: 44, borderRadius: 10,
            background: `linear-gradient(145deg, ${c}, ${c}cc)`,
            boxShadow: '0 2px 4px rgba(10,26,51,0.15)',
          }} />
        ))}
        <div style={{ filter: 'drop-shadow(0 3px 6px rgba(10,26,51,0.22))' }}>
          <Icon size={56} />
        </div>
        {['#C8A5E8', '#E8D7A5'].map((c, i) => (
          <div key={i} style={{
            width: 44, height: 44, borderRadius: 10,
            background: `linear-gradient(145deg, ${c}, ${c}cc)`,
            boxShadow: '0 2px 4px rgba(10,26,51,0.15)',
          }} />
        ))}
      </div>
    </div>
  );
}

function WinTaskbar({ Icon }) {
  return (
    <div style={{ padding: '6px 18px 18px', background: '#fbfaf7' }}>
      <div style={{
        fontSize: 10, color: 'rgba(10,26,51,0.45)', fontFamily:
        'ui-monospace, SFMono-Regular, Menlo, monospace', letterSpacing: 0.5,
        textTransform: 'uppercase', marginBottom: 8,
      }}>Windows taskbar · 24px</div>
      <div style={{
        display: 'flex', alignItems: 'center', gap: 18,
        padding: '6px 14px', background: 'rgba(32,40,56,0.92)',
        borderRadius: 8, border: '1px solid rgba(255,255,255,0.06)',
      }}>
        {/* Start-ish */}
        <div style={{
          width: 18, height: 18, borderRadius: 2,
          background: 'conic-gradient(from 0deg, #3B8CFF, #1E6FD9, #3B8CFF)',
          opacity: 0.9,
        }} />
        {/* search pill */}
        <div style={{
          flex: 1, height: 22, borderRadius: 11, background: 'rgba(255,255,255,0.08)',
          maxWidth: 140,
        }} />
        {/* apps */}
        {[0, 1].map(i => (
          <div key={i} style={{ width: 20, height: 20, borderRadius: 3, background: 'rgba(255,255,255,0.18)' }} />
        ))}
        <Icon size={24} />
        {[0, 1, 2].map(i => (
          <div key={i} style={{ width: 20, height: 20, borderRadius: 3, background: 'rgba(255,255,255,0.14)' }} />
        ))}
        <div style={{ marginLeft: 'auto', fontSize: 10, color: 'rgba(255,255,255,0.7)',
          fontFamily: '"Segoe UI", system-ui' }}>10:24 · Thu</div>
      </div>
    </div>
  );
}

function Caption({ title, rationale, tag }) {
  return (
    <div style={{
      padding: '14px 22px 20px', background: '#ffffff',
      borderTop: '1px solid rgba(10,26,51,0.06)',
    }}>
      <div style={{
        display: 'flex', alignItems: 'baseline', gap: 10, marginBottom: 6,
      }}>
        <div style={{
          fontSize: 15, fontWeight: 600, color: '#0A1A33', letterSpacing: -0.2,
        }}>{title}</div>
        <div style={{
          fontSize: 10, padding: '2px 7px', borderRadius: 10,
          background: '#EAF2FF', color: '#1E6FD9',
          fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
          textTransform: 'uppercase', letterSpacing: 0.6,
        }}>{tag}</div>
      </div>
      <div style={{
        fontSize: 12.5, lineHeight: 1.5, color: 'rgba(10,26,51,0.65)',
        textWrap: 'pretty',
      }}>{rationale}</div>
    </div>
  );
}

function IconArtboard({ Icon, title, rationale, tag }) {
  return (
    <div style={{
      width: '100%', height: '100%', background: '#ffffff',
      display: 'flex', flexDirection: 'column',
      fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif',
    }}>
      <Hero Icon={Icon} />
      <SizeRow Icon={Icon} />
      <MacDock Icon={Icon} />
      <WinTaskbar Icon={Icon} />
      <Caption title={title} rationale={rationale} tag={tag} />
    </div>
  );
}

function App() {
  const variants = [
    {
      id: 'frame-shutter',
      label: '01 · Frame + Shutter',
      Icon: window.IconFrameShutter,
      title: 'Frame + Shutter',
      tag: 'Concept A',
      rationale: 'Camera-style focus brackets around a teal snap dot. Reads instantly as "capture region" — the clearest product metaphor. Strong at every size.',
    },
    {
      id: 's-mark',
      label: '02 · S-Mark',
      Icon: window.IconSMark,
      title: 'S-Mark · Stacked Cards',
      tag: 'Concept B',
      rationale: 'Two offset window panels form an implicit S, with a teal check inside. Skews wordmark-y and feels more like a named product than a generic utility.',
    },
    {
      id: 'aperture-page',
      label: '03 · Aperture Page',
      Icon: window.IconAperturePage,
      title: 'Aperture Page',
      tag: 'Concept C',
      rationale: 'A document page with a lens aperture punched through it. Leans into the QA-evidence + Word export side of the product. Richer but still balanced.',
    },
    {
      id: 'crosshair',
      label: '04 · Crosshair',
      Icon: window.IconCrosshair,
      title: 'Crosshair Snap',
      tag: 'Concept D',
      rationale: 'Minimalist capture reticle with a teal check core. Most legible at 16–24px — excellent for taskbar, tray, and favicons. Flattest of the set.',
    },
    {
      id: 'stack',
      label: '05 · Stacked Snaps',
      Icon: window.IconStack,
      title: 'Stacked Snaps',
      tag: 'Concept E',
      rationale: 'A fanned pile of screenshot cards with a snap-check badge. Tells the full story — capture, organize, verify — but is the densest; watch 16px.',
    },
  ];

  return (
    <DesignCanvas>
      <DCSection id="hero" title="Snapitty · App Icon" subtitle="5 directions for Windows / macOS / web branding">
        {variants.map(v => (
          <DCArtboard key={v.id} id={v.id} label={v.label}
                      width={ARTBOARD_W} height={ARTBOARD_H}>
            <IconArtboard Icon={v.Icon} title={v.title}
                          rationale={v.rationale} tag={v.tag} />
          </DCArtboard>
        ))}
      </DCSection>

      <DCSection id="scale" title="Scale study · 512 → 16"
                 subtitle="Stress-test the clear winner; Snapitty must work at every resolution">
        {variants.map(v => (
          <DCArtboard key={v.id + '-scale'} id={v.id + '-scale'}
                      label={v.label.replace(/^\d+ · /, '') + ' · scale'}
                      width={560} height={320}>
            <div style={{
              width: '100%', height: '100%', background: '#fbfaf7',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              gap: 24, padding: 24, boxSizing: 'border-box',
              fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif',
            }}>
              {[256, 128, 64, 32, 16].map(s => (
                <div key={s} style={{
                  display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8,
                }}>
                  <div style={{
                    filter: s >= 64 ? 'drop-shadow(0 8px 18px rgba(10,26,51,0.18))' : 'none',
                  }}>
                    <v.Icon size={s} />
                  </div>
                  <div style={{
                    fontSize: 10, color: 'rgba(10,26,51,0.45)',
                    fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
                    letterSpacing: 0.5,
                  }}>{s}</div>
                </div>
              ))}
            </div>
          </DCArtboard>
        ))}
      </DCSection>
    </DesignCanvas>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
