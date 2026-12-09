const VARIANTS = {
  primary:
    "bg-primary-fill text-on-primary shadow-glass hover:brightness-110 disabled:bg-surface-hover disabled:text-muted disabled:shadow-none",
  accent: "bg-accent-fill text-on-accent font-bold shadow-glass hover:brightness-110 disabled:bg-surface-hover disabled:text-muted disabled:shadow-none",
  secondary: "border border-line-strong bg-surface text-ink hover:bg-surface-hover disabled:text-muted",
  danger: "bg-danger-soft text-danger ring-1 ring-inset ring-danger/50 hover:bg-danger/20 disabled:text-muted disabled:ring-line",
  ghost: "text-primary hover:bg-surface-hover disabled:text-muted",
  ghostDanger: "text-danger hover:bg-danger-soft disabled:text-muted",
};

/** Plain button with one consistent look. `variant` is primary, accent, secondary, danger, ghost or ghostDanger. */
export default function Button({ variant = "primary", className = "", ...props }) {
  return (
    <button
      type="button"
      className={`inline-flex items-center justify-center gap-2 rounded-control px-4 py-2.5 text-sm font-semibold transition-all duration-200 active:scale-[0.98] disabled:cursor-not-allowed disabled:active:scale-100 ${VARIANTS[variant]} ${className}`}
      {...props}
    />
  );
}
