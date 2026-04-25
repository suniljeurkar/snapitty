// Snapitty app icon variants. Each renders at a given size via SVG so it stays
// crisp at any scale. The base is a 512×512 rounded-square; all interior
// geometry is sized from that.

// Shared palette — premium navy → bright-blue → teal with warm white accent.
const SnapPalette = {
  navy: '#0B2545',
  deepBlue: '#123A6B',
  blue: '#1E6FD9',
  brightBlue: '#3B8CFF',
  teal: '#21C7B8',
  mint: '#6EE7DE',
  white: '#FFFFFF',
  offWhite: '#F4F8FF',
  ink: '#0A1A33',
};

// Rounded-square "squircle" base. macOS superellipse-ish via large radius.
function IconBase({ size = 256, gradient, children, border = true, id }) {
  const r = size * 0.224; // ~22.4% — reads crisp at 16px and premium at 512px.
  const gid = `g-${id}`;
  return (
    <svg width={size} height={size} viewBox="0 0 512 512" xmlns="http://www.w3.org/2000/svg"
         style={{ display: 'block', borderRadius: r * (512 / size) * 0, overflow: 'visible' }}>
      <defs>
        <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
          {gradient.map((s, i) => (
            <stop key={i} offset={s[0]} stopColor={s[1]} />
          ))}
        </linearGradient>
        <clipPath id={`clip-${id}`}>
          <rect x="0" y="0" width="512" height="512" rx="115" ry="115" />
        </clipPath>
        <filter id={`inner-${id}`} x="-5%" y="-5%" width="110%" height="110%">
          <feGaussianBlur stdDeviation="0.5" />
        </filter>
      </defs>
      <g clipPath={`url(#clip-${id})`}>
        <rect x="0" y="0" width="512" height="512" fill={`url(#${gid})`} />
        {/* subtle top sheen */}
        <rect x="0" y="0" width="512" height="220" fill="white" opacity="0.06" />
        {children}
      </g>
      {border && (
        <rect x="0.5" y="0.5" width="511" height="511" rx="115" ry="115"
              fill="none" stroke="rgba(0,0,0,0.15)" strokeWidth="1" />
      )}
    </svg>
  );
}

// ───────────────────────────────────────────────────────────────────
// Variant 1 — "Frame + Shutter Dot"
// Classic camera-focus corner brackets around a central snap dot.
// Reads as: screen capture + lens. Geometric, calm, IDE-grade feel.
// ───────────────────────────────────────────────────────────────────
function IconFrameShutter({ size }) {
  return (
    <IconBase size={size} id="v1"
      gradient={[['0%', '#14407A'], ['60%', '#0E2E5E'], ['100%', '#081D3F']]}>
      {/* soft teal glow behind dot */}
      <circle cx="256" cy="256" r="140" fill="#1FC0B3" opacity="0.18" />
      <circle cx="256" cy="256" r="100" fill="#1FC0B3" opacity="0.10" />

      {/* Four corner brackets — capture frame */}
      {[
        { x: 96,  y: 96,  rot: 0 },
        { x: 416, y: 96,  rot: 90 },
        { x: 416, y: 416, rot: 180 },
        { x: 96,  y: 416, rot: 270 },
      ].map((c, i) => (
        <g key={i} transform={`translate(${c.x} ${c.y}) rotate(${c.rot})`}>
          <path d="M 0 60 L 0 8 Q 0 0 8 0 L 60 0"
                fill="none" stroke="#EAF2FF" strokeWidth="22" strokeLinecap="round" />
        </g>
      ))}

      {/* Shutter dot with gradient */}
      <defs>
        <radialGradient id="dot-v1" cx="0.35" cy="0.3" r="0.9">
          <stop offset="0%" stopColor="#6EE7DE" />
          <stop offset="55%" stopColor="#21C7B8" />
          <stop offset="100%" stopColor="#0F8F86" />
        </radialGradient>
      </defs>
      <circle cx="256" cy="256" r="62" fill="url(#dot-v1)" />
      <circle cx="232" cy="232" r="16" fill="white" opacity="0.55" />
    </IconBase>
  );
}

// ───────────────────────────────────────────────────────────────────
// Variant 2 — "S-Shutter"
// A monogram S formed from two offset rounded-rect screen panels with a
// small check inside the top one. Leans wordmark, product-y.
// ───────────────────────────────────────────────────────────────────
function IconSMark({ size }) {
  return (
    <IconBase size={size} id="v2"
      gradient={[['0%', '#1E6FD9'], ['100%', '#0B2545']]}>
      {/* back card (offset, lighter) */}
      <g transform="translate(0,0)">
        <rect x="108" y="108" width="260" height="180" rx="28"
              fill="#0B2545" opacity="0.55" />
        <rect x="108" y="108" width="260" height="180" rx="28"
              fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="2" />
      </g>
      {/* front card */}
      <g>
        <rect x="144" y="224" width="260" height="180" rx="28"
              fill="#EAF2FF" />
        {/* title bar */}
        <rect x="144" y="224" width="260" height="40" rx="28" fill="#C7D8F0" />
        <rect x="144" y="252" width="260" height="12" fill="#C7D8F0" />
        <circle cx="168" cy="244" r="6" fill="#1E6FD9" opacity="0.6" />
        <circle cx="186" cy="244" r="6" fill="#21C7B8" opacity="0.7" />
        <circle cx="204" cy="244" r="6" fill="#3B8CFF" opacity="0.7" />

        {/* check mark inside front panel */}
        <path d="M 188 330 L 232 372 L 340 278"
              fill="none" stroke="#21C7B8" strokeWidth="26"
              strokeLinecap="round" strokeLinejoin="round" />
      </g>
    </IconBase>
  );
}

// ───────────────────────────────────────────────────────────────────
// Variant 3 — "Aperture Page"
// Document page with a subtle aperture/lens glyph punched into it.
// Leans documentation + capture. QA-report vibe.
// ───────────────────────────────────────────────────────────────────
function IconAperturePage({ size }) {
  return (
    <IconBase size={size} id="v3"
      gradient={[['0%', '#0E2E5E'], ['100%', '#050F26']]}>
      {/* page */}
      <g>
        <path d="M 136 96
                 L 336 96
                 L 400 160
                 L 400 416
                 Q 400 440 376 440
                 L 136 440
                 Q 112 440 112 416
                 L 112 120
                 Q 112 96 136 96 Z"
              fill="#F4F8FF" />
        {/* folded corner */}
        <path d="M 336 96 L 400 160 L 336 160 Z" fill="#C7D8F0" />
        <path d="M 336 96 L 400 160 L 336 160 Z" fill="none"
              stroke="rgba(0,0,0,0.08)" strokeWidth="2" />

        {/* aperture lens */}
        <g transform="translate(256 278)">
          <circle r="68" fill="#123A6B" />
          <circle r="68" fill="url(#apGrad)" />
          <defs>
            <radialGradient id="apGrad" cx="0.3" cy="0.25" r="0.9">
              <stop offset="0%" stopColor="#3B8CFF" />
              <stop offset="55%" stopColor="#1E6FD9" />
              <stop offset="100%" stopColor="#0B2545" />
            </radialGradient>
          </defs>
          {/* 6 aperture blades */}
          {[0, 60, 120, 180, 240, 300].map((a, i) => (
            <path key={i} transform={`rotate(${a})`}
                  d="M 0 -68 L 34 -10 L -34 -10 Z"
                  fill="#EAF2FF" opacity="0.12" />
          ))}
          <circle r="22" fill="#6EE7DE" />
          <circle r="22" fill="none" stroke="white" strokeWidth="3" opacity="0.5" />
        </g>

        {/* doc lines */}
        <rect x="152" y="128" width="120" height="12" rx="6" fill="#C7D8F0" />
        <rect x="152" y="156" width="80" height="10" rx="5" fill="#DCE6F5" />

        <rect x="152" y="380" width="150" height="10" rx="5" fill="#DCE6F5" />
        <rect x="152" y="400" width="100" height="10" rx="5" fill="#DCE6F5" />
      </g>
    </IconBase>
  );
}

// ───────────────────────────────────────────────────────────────────
// Variant 4 — "Crosshair Snap"
// Minimal: capture crosshair + check mark, very flat, very crisp.
// Best at tiny sizes (16px, taskbar).
// ───────────────────────────────────────────────────────────────────
function IconCrosshair({ size }) {
  return (
    <IconBase size={size} id="v4"
      gradient={[['0%', '#3B8CFF'], ['55%', '#1E6FD9'], ['100%', '#123A6B']]}>
      {/* outer ring */}
      <circle cx="256" cy="256" r="160" fill="none"
              stroke="white" strokeWidth="26" opacity="0.95" />
      {/* crosshair arms breaking the ring */}
      <rect x="246" y="56"  width="20" height="70" rx="10" fill="white" />
      <rect x="246" y="386" width="20" height="70" rx="10" fill="white" />
      <rect x="56"  y="246" width="70" height="20" rx="10" fill="white" />
      <rect x="386" y="246" width="70" height="20" rx="10" fill="white" />
      {/* teal check inside */}
      <circle cx="256" cy="256" r="96" fill="#0B2545" />
      <circle cx="256" cy="256" r="96" fill="url(#ch-inner)" />
      <defs>
        <radialGradient id="ch-inner" cx="0.3" cy="0.25" r="0.95">
          <stop offset="0%" stopColor="#1E6FD9" />
          <stop offset="100%" stopColor="#0B2545" />
        </radialGradient>
      </defs>
      <path d="M 206 258 L 244 296 L 316 222"
            fill="none" stroke="#6EE7DE" strokeWidth="26"
            strokeLinecap="round" strokeLinejoin="round" />
    </IconBase>
  );
}

// ───────────────────────────────────────────────────────────────────
// Variant 5 — "Stacked Snaps"
// Three stacked screenshot cards, each a thin blue panel with a title bar,
// the top one featuring a teal snap-dot corner. Conveys: capture + organize.
// ───────────────────────────────────────────────────────────────────
function IconStack({ size }) {
  return (
    <IconBase size={size} id="v5"
      gradient={[['0%', '#0E4B9E'], ['100%', '#0A2347']]}>
      {/* Card 3 (back) */}
      <g transform="translate(60 150) rotate(-8 150 100)">
        <rect x="0" y="0" width="300" height="200" rx="22" fill="#C7D8F0" />
        <rect x="0" y="0" width="300" height="36" rx="22" fill="#A9BFDF" />
        <rect x="0" y="22" width="300" height="14" fill="#A9BFDF" />
      </g>
      {/* Card 2 (mid) */}
      <g transform="translate(96 180) rotate(-2 150 100)">
        <rect x="0" y="0" width="320" height="210" rx="22" fill="#E6EEFB" />
        <rect x="0" y="0" width="320" height="38" rx="22" fill="#C7D8F0" />
        <rect x="0" y="22" width="320" height="16" fill="#C7D8F0" />
        <rect x="22" y="66"  width="220" height="14" rx="6" fill="#C7D8F0" />
        <rect x="22" y="90"  width="180" height="12" rx="6" fill="#DCE6F5" />
      </g>
      {/* Card 1 (front) */}
      <g transform="translate(80 210) rotate(5 160 110)">
        <rect x="0" y="0" width="340" height="220" rx="24" fill="#FFFFFF" />
        <rect x="0" y="0" width="340" height="40" rx="24" fill="#EAF2FF" />
        <rect x="0" y="24" width="340" height="16" fill="#EAF2FF" />
        <circle cx="22" cy="20" r="6" fill="#1E6FD9" opacity="0.6" />
        <circle cx="42" cy="20" r="6" fill="#3B8CFF" opacity="0.6" />
        <circle cx="62" cy="20" r="6" fill="#21C7B8" opacity="0.8" />
        {/* mini screenshot content */}
        <rect x="22" y="64"  width="296" height="14" rx="6" fill="#DCE6F5" />
        <rect x="22" y="88"  width="210" height="10" rx="5" fill="#E6EEFB" />
        <rect x="22" y="108" width="180" height="10" rx="5" fill="#E6EEFB" />
        {/* snap badge */}
        <g transform="translate(250 140)">
          <circle r="42" fill="#0B2545" />
          <circle r="42" fill="url(#stk)" />
          <defs>
            <radialGradient id="stk" cx="0.3" cy="0.25" r="0.9">
              <stop offset="0%" stopColor="#6EE7DE" />
              <stop offset="100%" stopColor="#0F8F86" />
            </radialGradient>
          </defs>
          <path d="M -14 2 L -2 14 L 18 -8"
                fill="none" stroke="white" strokeWidth="7"
                strokeLinecap="round" strokeLinejoin="round" />
        </g>
      </g>
    </IconBase>
  );
}

Object.assign(window, {
  SnapPalette,
  IconFrameShutter,
  IconSMark,
  IconAperturePage,
  IconCrosshair,
  IconStack,
});
