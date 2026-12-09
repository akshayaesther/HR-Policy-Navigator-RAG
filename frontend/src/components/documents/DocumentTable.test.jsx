import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import DocumentTable from "./DocumentTable.jsx";

const docs = [
  { id: "leave_v1.pdf", filename: "leave_v1.pdf", doc_id: "leave", version: "1.0", status: "superseded", effective_date: "2023-01-01", pages: 3 },
  { id: "leave_v2.pdf", filename: "leave_v2.pdf", doc_id: "leave", version: "2.0", status: "active", effective_date: "2024-01-01", pages: 4 },
  { id: "wfh.md", filename: "wfh.md", doc_id: "wfh", version: null, status: "active", effective_date: null, pages: 1 },
];

describe("DocumentTable", () => {
  it("shows status badges, pages and dashes for missing values", () => {
    render(<DocumentTable documents={docs} familyCounts={{ leave: 2, wfh: 1 }} onViewChanges={() => {}} onDelete={() => {}} />);
    expect(screen.getByText("superseded")).toBeInTheDocument();
    expect(screen.getAllByText("active")).toHaveLength(2);
    expect(screen.getByRole("row", { name: /wfh.md/ })).toHaveTextContent("—");
  });

  it("enables View changes only for families with two versions", async () => {
    const onViewChanges = vi.fn();
    render(<DocumentTable documents={docs} familyCounts={{ leave: 2, wfh: 1 }} onViewChanges={onViewChanges} onDelete={() => {}} />);
    expect(screen.getByRole("button", { name: "View changes for wfh" })).toBeDisabled();
    await userEvent.click(screen.getAllByRole("button", { name: "View changes for leave" })[0]);
    expect(onViewChanges).toHaveBeenCalledWith(docs[0]);
  });

  it("asks to delete the chosen document", async () => {
    const onDelete = vi.fn();
    render(<DocumentTable documents={docs} familyCounts={{}} onViewChanges={() => {}} onDelete={onDelete} />);
    await userEvent.click(screen.getByRole("button", { name: "Delete wfh.md" }));
    expect(onDelete).toHaveBeenCalledWith(docs[2]);
  });
});
