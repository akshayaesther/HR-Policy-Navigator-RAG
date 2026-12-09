/** Page title and one-line explanation. */
export default function PageHeader({ title, children }) {
  return (
    <header className="mb-6">
      <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
      {children && <p className="mt-1 max-w-2xl text-sm text-slate-600">{children}</p>}
    </header>
  );
}
