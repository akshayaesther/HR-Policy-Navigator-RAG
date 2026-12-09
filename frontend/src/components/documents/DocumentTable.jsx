import Button from "../ui/Button.jsx";
import StatusBadge from "../ui/StatusBadge.jsx";

function formatDate(value) {
  if (!value) return "—";
  return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

/** Table of indexed documents. `familyCounts` says how many versions each policy family has. */
export default function DocumentTable({ documents, familyCounts, onViewChanges, onDelete }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <caption className="sr-only">Indexed policy documents</caption>
        <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
          <tr>
            <th scope="col" className="px-4 py-3">Name</th>
            <th scope="col" className="px-4 py-3">Policy family</th>
            <th scope="col" className="px-4 py-3">Version</th>
            <th scope="col" className="px-4 py-3">Status</th>
            <th scope="col" className="px-4 py-3">Effective date</th>
            <th scope="col" className="px-4 py-3 text-right">Pages</th>
            <th scope="col" className="px-4 py-3 text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {documents.map((doc) => {
            const hasVersions = familyCounts[doc.doc_id] > 1;
            return (
              <tr key={doc.id} className="hover:bg-slate-50">
                <th scope="row" className="px-4 py-3 text-left font-medium text-slate-900">{doc.filename}</th>
                <td className="px-4 py-3 text-slate-600">{doc.doc_id}</td>
                <td className="px-4 py-3 text-slate-600">{doc.version || "—"}</td>
                <td className="px-4 py-3"><StatusBadge status={doc.status} /></td>
                <td className="px-4 py-3 text-slate-600">{formatDate(doc.effective_date)}</td>
                <td className="px-4 py-3 text-right text-slate-600">{doc.pages ?? "—"}</td>
                <td className="px-4 py-3">
                  <div className="flex justify-end gap-1">
                    <Button
                      variant="ghost"
                      onClick={() => onViewChanges(doc)}
                      disabled={!hasVersions}
                      title={hasVersions ? "Compare the two latest versions" : "Needs at least two versions of this policy"}
                      aria-label={`View changes for ${doc.doc_id}`}
                    >
                      View changes
                    </Button>
                    <Button variant="ghost" className="text-red-700 hover:bg-red-50" onClick={() => onDelete(doc)} aria-label={`Delete ${doc.filename}`}>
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
