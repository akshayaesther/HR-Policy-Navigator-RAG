/** Large, faint compass rose used as a watermark. Purely decorative (hidden from assistive technology). */
export default function CompassRose({ className = "" }) {
  const minor = Array.from({ length: 36 }, (_, i) => i * 10);
  return (
    <svg viewBox="0 0 400 400" aria-hidden="true" focusable="false" className={className}>
      <g fill="none" stroke="currentColor" strokeLinecap="round">
        <circle cx="200" cy="200" r="190" strokeWidth="1.5" />
        <circle cx="200" cy="200" r="168" strokeWidth="0.75" strokeDasharray="2 6" />
        <circle cx="200" cy="200" r="120" strokeWidth="0.75" />
        {minor.map((deg) => (
          <line key={deg} x1="200" y1={deg % 90 === 0 ? 4 : deg % 30 === 0 ? 14 : 20} x2="200" y2="30" strokeWidth={deg % 90 === 0 ? 2 : 0.75} transform={`rotate(${deg} 200 200)`} />
        ))}
      </g>
      <g fill="currentColor">
        <polygon points="200,28 214,186 200,200 186,186" />
        <polygon points="200,372 214,214 200,200 186,214" opacity="0.55" />
        <polygon points="28,200 186,186 200,200 186,214" opacity="0.55" />
        <polygon points="372,200 214,186 200,200 214,214" opacity="0.55" />
        <g opacity="0.4">
          <polygon points="200,200 286,114 214,186" />
          <polygon points="200,200 286,286 214,214" />
          <polygon points="200,200 114,286 186,214" />
          <polygon points="200,200 114,114 186,186" />
        </g>
      </g>
    </svg>
  );
}
