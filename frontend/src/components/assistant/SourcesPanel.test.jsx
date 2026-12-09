import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import AnswerCard from "./AnswerCard.jsx";
import SourcesPanel from "./SourcesPanel.jsx";

const leave = { document: "Leave.pdf", page: 2, section: "Leave", version: "2.0" };
const wfh = { document: "WFH.pdf", page: 1, section: "Remote", version: "1.2" };
const chunks = [
  { chunk_id: "a", document: "Leave.pdf", page: 2, section: "Leave", content: "Full-time staff get 24 days." },
  { chunk_id: "b", document: "WFH.pdf", page: 1, section: "Remote", content: "Remote work is two days a week." },
];

describe("SourcesPanel", () => {
  const groups = [{ label: "Cited in the answer", citations: [leave] }, { label: "Also retrieved", citations: [wfh] }];

  it("shows the passage in a panel below the chips, one at a time", async () => {
    render(<SourcesPanel groups={groups} chunks={chunks} />);
    expect(screen.queryByText(/24 days/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Leave.pdf · p. 2 · v2.0" }));
    expect(screen.getByRole("region", { name: "Source text" })).toHaveTextContent("Full-time staff get 24 days.");
    await userEvent.click(screen.getByRole("button", { name: "WFH.pdf · p. 1 · v1.2" }));
    expect(screen.queryByText(/24 days/)).not.toBeInTheDocument();
    expect(screen.getByText(/two days a week/)).toBeInTheDocument();
  });

  it("toggles on the same chip, closes with the Close button and with Escape", async () => {
    render(<SourcesPanel groups={groups} chunks={chunks} />);
    const chip = screen.getByRole("button", { name: /Leave.pdf/ });
    await userEvent.click(chip);
    expect(chip).toHaveAttribute("aria-expanded", "true");
    await userEvent.click(chip);
    expect(chip).toHaveAttribute("aria-expanded", "false");
    await userEvent.click(chip);
    await userEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByText(/24 days/)).not.toBeInTheDocument();
    await userEvent.click(chip);
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByText(/24 days/)).not.toBeInTheDocument();
  });

  it("makes every chip reachable with Tab and openable with Enter or Space", async () => {
    render(<SourcesPanel groups={groups} chunks={chunks} />);
    await userEvent.tab();
    expect(screen.getByRole("button", { name: /Leave.pdf/ })).toHaveFocus();
    await userEvent.tab();
    expect(screen.getByRole("button", { name: /WFH.pdf/ })).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    expect(screen.getByText(/two days a week/)).toBeInTheDocument();
    await userEvent.keyboard(" ");
    expect(screen.queryByText(/two days a week/)).not.toBeInTheDocument();
  });

  it("has no hover tooltip (no title attribute) that could cover neighbouring chips", () => {
    const { container } = render(<SourcesPanel groups={groups} chunks={chunks} />);
    expect(container.querySelectorAll("[title]")).toHaveLength(0);
  });

  it("says so when a source has no passage text", async () => {
    render(<SourcesPanel groups={groups} chunks={[]} />);
    await userEvent.click(screen.getByRole("button", { name: /Leave.pdf/ }));
    expect(screen.getByText(/No passage text is available/)).toBeInTheDocument();
  });
});

describe("AnswerCard source groups", () => {
  const base = {
    answer: "24 days (Leave.pdf, page 2).", unverified_citations: [], retrieved_chunks: chunks,
    mode: "hybrid_rerank", latency_ms: 1000, model: "m", links_used: [],
  };

  it("labels cited and also-retrieved sources separately", () => {
    render(<AnswerCard result={{ ...base, citations: [wfh, leave], cited_documents: ["leave.pdf"] }} />);
    expect(within(screen.getByRole("group", { name: "Cited in the answer" })).getByText("Leave.pdf · p. 2 · v2.0")).toBeInTheDocument();
    expect(within(screen.getByRole("group", { name: "Also retrieved" })).getByText("WFH.pdf · p. 1 · v1.2")).toBeInTheDocument();
  });

  it("shows only the neutral group when the answer cited nothing valid", () => {
    render(<AnswerCard result={{ ...base, citations: [leave, wfh], cited_documents: [] }} />);
    expect(screen.getByRole("group", { name: "Retrieved sources (the answer did not cite a source)" })).toBeInTheDocument();
    expect(screen.queryByText("Cited in the answer")).not.toBeInTheDocument();
    expect(screen.queryByText("Also retrieved")).not.toBeInTheDocument();
  });
});
