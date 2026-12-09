/** Small animated ring for "working" states. */
export default function Spinner({ className = "h-5 w-5" }) {
  return (
    <span
      role="presentation"
      className={`inline-block animate-spin rounded-full border-2 border-accent border-t-transparent ${className}`}
    />
  );
}
