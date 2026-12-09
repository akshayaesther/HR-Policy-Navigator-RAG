import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { deleteDocument, listDocuments, uploadDocument } from "../services/api.js";
import ChangesPanel from "../components/documents/ChangesPanel.jsx";
import DocumentTable from "../components/documents/DocumentTable.jsx";
import UploadDropzone from "../components/documents/UploadDropzone.jsx";
import UploadList from "../components/documents/UploadList.jsx";
import ConfirmDialog from "../components/ui/ConfirmDialog.jsx";
import ErrorMessage from "../components/ui/ErrorMessage.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";
import Spinner from "../components/ui/Spinner.jsx";

/** Documents page: upload, list, delete and compare policy versions. */
export default function DocumentsPage() {
  const [documents, setDocuments] = useState(null); // null = still loading
  const [loadError, setLoadError] = useState(null);
  const [uploads, setUploads] = useState([]);
  const [toDelete, setToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);
  const [changesFor, setChangesFor] = useState(null);
  const nextId = useRef(0);

  const refresh = useCallback(async () => {
    try {
      setDocuments(await listDocuments());
      setLoadError(null);
    } catch (error) {
      setLoadError(error);
      setDocuments((current) => current ?? []);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const familyCounts = useMemo(() => {
    const counts = {};
    (documents || []).forEach((d) => { counts[d.doc_id] = (counts[d.doc_id] || 0) + 1; });
    return counts;
  }, [documents]);

  async function handleFiles(files) {
    const items = files.map((file) => ({ id: nextId.current++, name: file.name, state: "uploading", file }));
    setUploads((current) => [...items, ...current]);
    const patch = (id, change) => setUploads((cur) => cur.map((u) => (u.id === id ? { ...u, ...change } : u)));
    for (const item of items) { // one at a time: indexing is CPU heavy
      try {
        const result = await uploadDocument(item.file);
        patch(item.id, { state: result.skipped ? "skipped" : "done" });
      } catch (error) {
        patch(item.id, { state: "error", message: error.message });
      }
    }
    refresh();
  }

  async function confirmDelete() {
    setDeleting(true);
    setDeleteError(null);
    try {
      await deleteDocument(toDelete.id);
      if (changesFor === toDelete.doc_id) setChangesFor(null);
      setToDelete(null);
      refresh();
    } catch (error) {
      setDeleteError(error);
    } finally {
      setDeleting(false);
    }
  }

  const uploading = uploads.some((u) => u.state === "uploading");

  return (
    <div>
      <PageHeader title="Documents">
        Upload the policy documents the assistant is allowed to read. Newer versions of a policy automatically
        supersede older ones.
      </PageHeader>

      <UploadDropzone onFiles={handleFiles} disabled={uploading} />
      <UploadList items={uploads} onDismiss={() => setUploads((cur) => cur.filter((u) => u.state === "uploading"))} />

      <div className="mt-8">
        {loadError && <ErrorMessage error={loadError} onRetry={refresh} />}
        {documents === null && !loadError && (
          <p className="flex items-center gap-2 text-sm text-slate-600"><Spinner className="h-4 w-4" /> Loading documents…</p>
        )}
        {documents && documents.length === 0 && !loadError && (
          <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center">
            <p className="font-medium text-slate-800">No documents yet</p>
            <p className="mt-1 text-sm text-slate-500">Drop a PDF or Markdown policy above to get started.</p>
          </div>
        )}
        {documents && documents.length > 0 && (
          <DocumentTable
            documents={documents}
            familyCounts={familyCounts}
            onViewChanges={(doc) => setChangesFor(doc.doc_id)}
            onDelete={(doc) => { setDeleteError(null); setToDelete(doc); }}
          />
        )}
      </div>

      {changesFor && <ChangesPanel docId={changesFor} onClose={() => setChangesFor(null)} />}

      <ConfirmDialog
        open={Boolean(toDelete)}
        title="Delete this document?"
        busy={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setToDelete(null)}
      >
        <p>
          <strong>{toDelete?.filename}</strong> will be removed from the documents folder and from the search index.
          This cannot be undone.
        </p>
        {deleteError && <div className="mt-3"><ErrorMessage error={deleteError} /></div>}
      </ConfirmDialog>
    </div>
  );
}
