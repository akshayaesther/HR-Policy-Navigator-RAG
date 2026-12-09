/**
 * Small compass logo. The needle sways gently when idle and spins while `spinning` is true
 * (the assistant is reading documents). Motion stops under prefers-reduced-motion (see index.css).
 */
export default function CompassLogo({ size = 36, spinning = false, decorative = false, className = "" }) {
  const ticks = Array.from({ length: 12 }, (_, i) => i * 30);
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      {...(decorative ? { "aria-hidden": true } : { role: "img", "aria-label": "Navigator compass" })}
      className={className}
    >
      <defs>
        <linearGradient id="compass-ring" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--primary)" />
          <stop offset="1" stopColor="var(--secondary)" />
        </linearGradient>
      </defs>
      <circle cx="32" cy="32" r="29" fill="var(--surface-strong)" stroke="url(#compass-ring)" strokeWidth="3" />
      {ticks.map((deg) => (
        <line
          key={deg}
          x1="32"
          y1={deg % 90 === 0 ? 7 : 9}
          x2="32"
          y2="12"
          stroke="var(--muted)"
          strokeWidth={deg % 90 === 0 ? 2 : 1}
          strokeLinecap="round"
          transform={`rotate(${deg} 32 32)`}
        />
      ))}
      <g className={spinning ? "needle-spin" : "needle-idle"}>
        <polygon points="32,10 37,32 27,32" fill="var(--accent)" />
        <polygon points="32,54 37,32 27,32" fill="var(--muted)" />
      </g>
      <circle cx="32" cy="32" r="3" fill="var(--surface-strong)" stroke="var(--ink)" strokeWidth="1.5" />
    </svg>
  );
}
