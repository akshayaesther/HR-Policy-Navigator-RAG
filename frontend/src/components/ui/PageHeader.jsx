/** Page title and one-line explanation. */
export default function PageHeader({ title, children }) {
  return (
    <header className="mb-8">
      <h1 className="text-3xl font-semibold text-ink sm:text-4xl">{title}</h1>
      <div aria-hidden="true" className="mt-3 h-1 w-14 rounded-full bg-gradient-to-r from-accent to-secondary" />
      {children && <p className="mt-3 max-w-2xl text-sm text-muted sm:text-base">{children}</p>}
    </header>
  );
}
