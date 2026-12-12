// Small hand-drawn style SVG doodles for the page.

export function Squiggle() {
  return (
    <svg className="squiggle" viewBox="0 0 220 18" aria-hidden="true">
      <path
        d="M4 12 C 24 2, 40 18, 60 9 S 98 2, 118 10 S 158 18, 178 8 S 206 4, 216 10"
        fill="none"
        stroke="var(--pink)"
        strokeWidth="5"
        strokeLinecap="round"
      />
    </svg>
  );
}

function Star({ className }: { className: string }) {
  return (
    <svg className={className} viewBox="0 0 64 64" aria-hidden="true">
      <path
        d="M32 6l7 16.5L57 24l-13.5 11.8L47.5 54 32 44.8 16.5 54l4-18.2L7 24l18-1.5z"
        fill="var(--yellow)"
        stroke="var(--red)"
        strokeWidth="3.5"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function Spiral({ className }: { className: string }) {
  return (
    <svg className={className} viewBox="0 0 64 64" aria-hidden="true">
      <path
        d="M32 32 m0 -3 a3 3 0 1 1 -3 3 a7 7 0 1 1 7 7 a12 12 0 1 1 -12 -12 a17 17 0 1 1 17 17"
        fill="none"
        stroke="var(--purple)"
        strokeWidth="4"
        strokeLinecap="round"
      />
    </svg>
  );
}

function Burst({ className }: { className: string }) {
  const rays = Array.from({ length: 12 }, (_, i) => {
    const a = (i / 12) * Math.PI * 2;
    return (
      <line
        key={i}
        x1={32 + Math.cos(a) * 12}
        y1={32 + Math.sin(a) * 12}
        x2={32 + Math.cos(a) * 26}
        y2={32 + Math.sin(a) * 26}
      />
    );
  });
  return (
    <svg className={className} viewBox="0 0 64 64" aria-hidden="true">
      <g stroke="var(--orange)" strokeWidth="4" strokeLinecap="round">
        {rays}
      </g>
    </svg>
  );
}

export function Decorations() {
  return (
    <div className="decor" aria-hidden="true">
      <Star className="d d1" />
      <Spiral className="d d2" />
      <Burst className="d d3" />
      <Star className="d d4" />
    </div>
  );
}

export function CrayonIcon() {
  return (
    <svg className="icon" viewBox="0 0 100 80" aria-hidden="true">
      <rect width="100" height="80" rx="10" fill="#dfe8f1" />
      <path d="M26 80c0-20 8-30 14-34a17 17 0 1 1 20 0c6 4 14 14 14 34" fill="none" stroke="#ff9f1c" strokeWidth="4" />
      <path d="M31 80c0-17 7-27 12-31a13 13 0 1 1 14 0c5 4 12 14 12 31" fill="none" stroke="#ff6eb4" strokeWidth="4" />
      <g fill="#6b7a8f">
        <circle cx="50" cy="33" r="11" />
        <path d="M32 80c0-16 8-26 18-26s18 10 18 26z" />
      </g>
      <path d="M82 14l2.4 5.6 6 .5-4.6 4 1.4 6-5.2-3.2-5.2 3.2 1.4-6-4.6-4 6-.5z" fill="#ffd23f" stroke="#e5383b" strokeWidth="1.5" />
      <path d="M16 22l1.2 3.3 3.3 1.2-3.3 1.2L16 31l-1.2-3.3-3.3-1.2 3.3-1.2z" fill="#e5383b" />
    </svg>
  );
}

export function PaintIcon() {
  return (
    <svg className="icon" viewBox="0 0 100 80" aria-hidden="true">
      <rect width="100" height="80" rx="10" fill="#2b2d42" />
      <g stroke="#ff4fb6" strokeWidth="2.5" strokeLinecap="round">
        <line x1="14" y1="8" x2="14" y2="14" />
        <line x1="6" y1="16" x2="11" y2="16" />
        <line x1="17" y1="16" x2="22" y2="16" />
        <line x1="8" y1="10" x2="11" y2="13" />
        <line x1="20" y1="10" x2="17" y2="13" />
      </g>
      <path d="M78 12l3 6 6 1-4.5 4 1 6-5.5-3-5.5 3 1-6-4.5-4 6-1z" fill="#1d3557" stroke="#8ecae6" strokeWidth="1.5" />
      <path d="M14 80c2-20 6-40 22-44 6-10 22-10 28 0 16 4 20 24 22 44" fill="none" stroke="#fff" strokeWidth="4" strokeLinecap="round" />
      <g fill="#8d99ae">
        <circle cx="40" cy="44" r="8" />
        <path d="M26 80c0-14 6-24 14-24s14 10 14 24z" />
        <circle cx="61" cy="46" r="7.5" />
        <path d="M48 80c0-13 6-22 13-22s13 9 13 22z" />
      </g>
    </svg>
  );
}

// ---------- icons for the newer styles (same 100x80 card as above) ----------

function Person({ fill = "#6b7a8f" }: { fill?: string }) {
  return (
    <g fill={fill}>
      <circle cx="50" cy="33" r="11" />
      <path d="M32 80c0-16 8-26 18-26s18 10 18 26z" />
    </g>
  );
}

const starPath = (cx: number, cy: number, r: number) => {
  const pts = Array.from({ length: 10 }, (_, i) => {
    const a = -Math.PI / 2 + (i * Math.PI) / 5;
    const rr = i % 2 ? r * 0.47 : r;
    return `${(cx + rr * Math.cos(a)).toFixed(1)},${(cy + rr * Math.sin(a)).toFixed(1)}`;
  });
  return `M${pts.join("L")}Z`;
};

const sparklePath = (cx: number, cy: number, r: number, tall = 1) =>
  `M${cx} ${cy - r * tall}Q${cx + r * 0.15} ${cy - r * 0.15} ${cx + r} ${cy}Q${cx + r * 0.15} ${cy + r * 0.15} ${cx} ${cy + r * tall}` +
  `Q${cx - r * 0.15} ${cy + r * 0.15} ${cx - r} ${cy}Q${cx - r * 0.15} ${cy - r * 0.15} ${cx} ${cy - r * tall}Z`;

export function StarIcon() {
  return (
    <svg className="icon" viewBox="0 0 100 80" aria-hidden="true">
      <rect width="100" height="80" rx="10" fill="#2b2d42" />
      <path d={starPath(39, 40, 33)} fill="#ffd23f" transform="translate(2 2)" />
      <path d={starPath(39, 40, 33)} fill="none" stroke="#e5383b" strokeWidth="2" />
      <Person fill="#8d99ae" />
      <path d={starPath(84, 16, 7)} fill="#ffd23f" stroke="#e5383b" strokeWidth="1.2" />
      <path d={sparklePath(84, 52, 6)} fill="none" stroke="#e5383b" strokeWidth="1.5" />
      <circle cx="75" cy="33" r="2" fill="#ffd23f" />
      <circle cx="92" cy="68" r="1.6" fill="#ffd23f" />
    </svg>
  );
}

export function RingsIcon() {
  return (
    <svg className="icon" viewBox="0 0 100 80" aria-hidden="true">
      <rect width="100" height="80" rx="10" fill="#2b2d42" />
      <g fill="none" stroke="#ffd23f" strokeWidth="3">
        <circle cx="50" cy="33" r="19" />
        <circle cx="51" cy="32" r="29" />
        <circle cx="49" cy="34" r="40" />
      </g>
      <Person fill="#8d99ae" />
      <g fill="#e5383b">
        <path d={starPath(24, 18, 5)} />
        <path d={starPath(77, 13, 4.5)} />
        <path d={starPath(82, 47, 5)} />
      </g>
    </svg>
  );
}

export function SpiralsIcon() {
  const spiral = (x: number, y: number, s: number) =>
    `M${x} ${y}m0 -${s * 0.3}a${s * 0.3} ${s * 0.3} 0 1 1 -${s * 0.3} ${s * 0.3}a${s * 0.6} ${s * 0.6} 0 1 1 ${s * 0.6} ${s * 0.6}a${s} ${s} 0 1 1 -${s} -${s}`;
  return (
    <svg className="icon" viewBox="0 0 100 80" aria-hidden="true">
      <rect width="100" height="80" rx="10" fill="#33415c" />
      <g fill="none" stroke="#ffd23f" strokeWidth="2.2" strokeLinecap="round">
        <path d={spiral(13, 15, 7)} />
        <path d={spiral(86, 14, 6)} />
        <path d={spiral(14, 55, 8)} />
        <path d={spiral(87, 52, 7)} />
        <path d="M27 80c0-14 4-22 10-26-6-4-8-22 2-30s22-8 26 2 0 24-4 28c8 4 12 14 12 26" strokeWidth="2.5" />
      </g>
      <Person fill="#8d99ae" />
    </svg>
  );
}

export function StickerIcon() {
  return (
    <svg className="icon" viewBox="0 0 100 80" aria-hidden="true">
      <rect width="100" height="80" rx="10" fill="#3d405b" />
      <path d="M25 80l2-18 8-10 2-10-3-12 6-12 12-4 12 5 4 12-3 12 3 9 10 8 1 20z" fill="#ff8fc8" stroke="#111" strokeWidth="1.2" />
      <Person fill="#8d99ae" />
      <g fill="none" stroke="#fff0a8" strokeWidth="2" strokeLinecap="round">
        <path d="M12 14v8M8 18h8" />
        <path d="M84 12l6 6M90 12l-6 6" />
        <path d="M88 44c-3-4-8 0-3 5l3 3 3-3c5-5 0-9-3-5z" />
        <path d="M13 44v8" />
        <circle cx="13" cy="56" r="0.6" />
      </g>
    </svg>
  );
}

export function RibbonIcon() {
  return (
    <svg className="icon" viewBox="0 0 100 80" aria-hidden="true">
      <rect width="100" height="80" rx="10" fill="#dfe8f1" />
      <path
        d="M-2 54C8 50 14 48 18 46c-6-8-12-18-4-22 6-2 8 6 6 10 0-4 4-12 10-8 6 6-4 16-10 20 14-4 30-2 46 0 2-8 10-10 12-4s-6 8-10 4c8 2 22 0 34-4"
        fill="none"
        stroke="#ff5fb4"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <Person />
      <path d={starPath(84, 14, 5)} fill="none" stroke="#8a4fd6" strokeWidth="1.5" />
      <path d={sparklePath(70, 10, 4)} fill="none" stroke="#e6b800" strokeWidth="1.5" />
      <path d="M30 12c-2-3-6 0-2 4l2 2 2-2c4-4 0-7-2-4z" fill="#ff9fcf" />
    </svg>
  );
}

export function EyesIcon() {
  return (
    <svg className="icon" viewBox="0 0 100 80" aria-hidden="true">
      <rect width="100" height="80" rx="10" fill="#dfe8f1" />
      <ellipse cx="50" cy="42" rx="26" ry="32" fill="#f1c9a5" />
      <path d="M24 30c4-22 48-22 52 0-10-8-42-8-52 0z" fill="#5a3d2b" />
      <circle cx="39" cy="40" r="3" fill="#2b2d42" />
      <circle cx="61" cy="40" r="3" fill="#2b2d42" />
      <g fill="none" strokeWidth="2" strokeLinecap="round">
        <path d="M30 40q9-10 18 0q-9 10-18 0z" stroke="#2a73cf" />
        <path d="M52 40q9-10 18 0q-9 10-18 0z" stroke="#2a73cf" />
        <path d="M30 40l-6-4v8z" stroke="#ff8c1a" />
        <path d="M70 40l6-4v8z" stroke="#ff8c1a" />
        <circle cx="22" cy="28" r="2" stroke="#ff8c1a" />
        <circle cx="78" cy="27" r="2.4" stroke="#2a73cf" />
        <circle cx="81" cy="20" r="1.5" stroke="#ff8c1a" />
      </g>
      <path d="M42 58q8 5 16 0" fill="none" stroke="#a0522d" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export function AuraIcon() {
  const body = "M24 80c0-18 6-28 12-32-6-6-8-24 2-32s22-8 26 2 0 24-4 30c8 4 16 14 16 32";
  return (
    <svg className="icon" viewBox="0 0 100 80" aria-hidden="true">
      <defs>
        <pattern id="aura-stripes" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="5" height="5" fill="#fff" />
          <rect width="2.5" height="5" fill="#e5383b" />
        </pattern>
      </defs>
      <rect width="100" height="80" rx="10" fill="#dfe8f1" />
      <path d={body} fill="none" stroke="#fff" strokeWidth="26" />
      <path d={body} fill="none" stroke="url(#aura-stripes)" strokeWidth="22" />
      <path d={body} fill="none" stroke="#ff9fcf" strokeWidth="12" />
      <path d={body} fill="none" stroke="#fff" strokeWidth="3" />
      <g stroke="#a6e22e" strokeWidth="2.5" strokeLinecap="round">
        <path d="M50 4v-6M28 12l-4-4M72 12l4-4M18 28h-6M82 28h6" />
      </g>
      <Person />
      <g fill="#ff5fb4" stroke="#fff" strokeWidth="1">
        <path d="M45 30c-2-3-6 0-2 4l2 2 2-2c4-4 0-7-2-4z" />
        <path d="M55 30c-2-3-6 0-2 4l2 2 2-2c4-4 0-7-2-4z" />
      </g>
    </svg>
  );
}
