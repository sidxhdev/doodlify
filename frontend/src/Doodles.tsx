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
