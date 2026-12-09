import Button from "../ui/Button.jsx";
import StatusBadge from "../ui/StatusBadge.jsx";

function formatDate(value) {
  if (!value) return "—";
  return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

// On phones each row becomes a card: the header row is hidden and every cell shows its own label.
const cell = "flex items-center justify-between gap-3 px-4 py-1.5 before:text-xs before:font-bold before:uppercase before:tracking-[0.1em] before:text-muted before:content-[attr(data-label)] md:table-cell md:px-3 md:py-3.5 md:before:content-none";

/** Policy family ids like "benefits_insurance_policy": allow a line break after each underscore, never mid-word. */
function BreakableId({ value }) {
  return value.split("_").map((part, i, all) => (
    <span key={i}>{part}{i < all.length - 1 && <>_<wbr /></>}</span>
  ));
}

/** Table of indexed documents (cards on a phone). `familyCounts` says how many versions each policy family has. */
export default function DocumentTable({ documents, familyCounts, onViewChanges, onDelete }) {
  return (
    <div className="md:glass md:overflow-x-auto md:rounded-panel">
      <table className="block min-w-full text-sm md:table">
        <caption className="sr-only">Indexed policy documents</caption>
        <thead className="sr-only md:not-sr-only md:table-header-group">
          <tr className="text-left text-xs font-bold uppercase tracking-[0.1em] text-muted md:border-b md:border-line">
            <th scope="col" className="px-3 py-3.5">Name</th>
            <th scope="col" className="px-3 py-3.5">Policy family</th>
            <th scope="col" className="px-3 py-3.5">Version</th>
            <th scope="col" className="px-3 py-3.5">Status</th>
            <th scope="col" className="px-3 py-3.5">Effective date</th>
            <th scope="col" className="px-3 py-3.5 text-right">Pages</th>
            <th scope="col" className="px-3 py-3.5 text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="block space-y-4 md:table-row-group md:space-y-0 md:divide-y md:divide-line">
          {documents.map((doc) => {
            const hasVersions = familyCounts[doc.doc_id] > 1;
            return (
              <tr
                key={doc.id}
                className="glass block rounded-card py-3 transition-colors md:table-row md:rounded-none md:border-0 md:bg-transparent md:py-0 md:shadow-none md:[backdrop-filter:none] md:hover:bg-surface-hover"
              >
                <th scope="row" className="flex items-center gap-3 px-4 py-1.5 text-left font-semibold text-ink md:table-cell md:px-3 md:py-3.5">
                  <span className="flex items-center gap-3">
                    <span aria-hidden="true" className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-control bg-accent-soft text-accent-text">
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><path d="M14 3v5h5M9 13h6M9 17h6" />
                      </svg>
                    </span>
                    <span className="break-words md:min-w-[9rem] md:break-words">{doc.filename}</span>
                  </span>
                </th>
                <td data-label="Policy family" className={`${cell} text-muted md:max-w-[10rem]`}><span><BreakableId value={doc.doc_id} /></span></td>
                <td data-label="Version" className={`${cell} text-muted`}>{doc.version || "—"}</td>
                <td data-label="Status" className={cell}><StatusBadge status={doc.status} /></td>
                <td data-label="Effective date" className={`${cell} text-muted`}>{formatDate(doc.effective_date)}</td>
                <td data-label="Pages" className={`${cell} text-muted md:text-right`}>{doc.pages ?? "—"}</td>
                <td className="px-4 pt-2 md:table-cell md:px-3 md:py-3.5">
                  <div className="flex flex-wrap justify-end gap-1 md:flex-nowrap md:whitespace-nowrap">
                    <Button
                      variant="ghost"
                      className="px-3"
                      onClick={() => onViewChanges(doc)}
                      disabled={!hasVersions}
                      title={hasVersions ? "Compare the two latest versions" : "Needs at least two versions of this policy"}
                      aria-label={`View changes for ${doc.doc_id}`}
                    >
                      View changes
                    </Button>
                    <Button variant="ghostDanger" className="px-3" onClick={() => onDelete(doc)} aria-label={`Delete ${doc.filename}`}>
                      Delete
                    </Button>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
