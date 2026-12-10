import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../services/api.js", async () => {
  const actual = await vi.importActual("../services/api.js");
  return { ...actual, askQuestion: vi.fn() };
});
import { ApiError, askQuestion } from "../services/api.js";
import AssistantPage from "./AssistantPage.jsx";

const base = {
  mode: "hybrid_rerank", latency_ms: 93400, links_used: [], unverified_citations: [], mixed_refusal: false, model: "qwen2.5:7b-instruct",
  retrieved_chunks: [{ chunk_id: "c1", content: "Full-time staff get 20 days.", document: "Leave.pdf", page: 2, section: "Leave", score: 3.1234, rank: 1, version: "2.0" }],
};
const answered = {
  ...base, refused: false,
  answer: "Employees get 20 days (Leave.pdf, page 2).\n\nPolicy version(s) used: Leave.pdf, version 2.0, effective 2024-01-01.",
  citations: [{ document: "Leave.pdf", page: 2, section: "Leave", version: "2.0" }],
  cited_documents: ["leave.pdf"],
};

async function ask(text = "How many leave days?") {
  await userEvent.type(screen.getByLabelText("Your question"), text);
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
}

beforeEach(() => vi.clearAllMocks());

describe("AssistantPage", () => {
  it("shows three example questions that fill the question box without sending", async () => {
    render(<AssistantPage />);
    const examples = screen.getAllByRole("button", { name: /\?$/ });
    expect(examples).toHaveLength(3);
    await userEvent.click(examples[1]);
    expect(screen.getByLabelText("Your question")).toHaveValue("What was the carryover limit under the first leave policy?");
    expect(askQuestion).not.toHaveBeenCalled();
  });

  it("does not promise that every answer is cited", () => {
    render(<AssistantPage />);
    expect(screen.getByText(/Answers show the sources they were drawn from/)).toBeInTheDocument();
    expect(screen.getByText(/an answer with no valid citation is marked unverified/)).toBeInTheDocument();
    expect(screen.queryByText(/Every answer cites/)).not.toBeInTheDocument();
  });

  it("labels an answer without a valid citation as Unverified", async () => {
    askQuestion.mockResolvedValue({ ...answered, unverified: true, cited_documents: [], answer: "Employees get 20 days." });
    render(<AssistantPage />);
    await ask();
    expect(await screen.findByText("Unverified")).toBeInTheDocument();
    expect(screen.getByText(/has no valid citation/)).toBeInTheDocument();
  });

  it("shows no Unverified label on cited answers or refusals", async () => {
    askQuestion.mockResolvedValueOnce({ ...answered, unverified: false });
    askQuestion.mockResolvedValueOnce({
      ...base, refused: true, unverified: false, answer: "I cannot answer based on internal documentation.", citations: [],
    });
    render(<AssistantPage />);
    await ask();
    await screen.findByText(/Employees get 20 days/);
    await ask("What is the pet policy?");
    await screen.findByText("No answer from the documents");
    expect(screen.queryByText("Unverified")).not.toBeInTheDocument();
  });

  it("shows a source trail from the answer to the cited documents and pages", async () => {
    askQuestion.mockResolvedValue(answered);
    render(<AssistantPage />);
    await ask();
    const trail = await screen.findByRole("region", { name: "Source trail" });
    expect(trail).toHaveTextContent("Answer");
    expect(trail).toHaveTextContent("Leave.pdf");
    expect(trail).toHaveTextContent("version 2.0");
    expect(trail).toHaveTextContent("page 2");
  });

  it("hides the example hero once a question was asked", async () => {
    askQuestion.mockResolvedValue(answered);
    render(<AssistantPage />);
    await ask();
    await screen.findByText(/Employees get 20 days/);
    expect(screen.queryByRole("region", { name: "Getting started" })).not.toBeInTheDocument();
  });

  it("sends the chosen mode, date and Fast model", async () => {
    askQuestion.mockResolvedValue(answered);
    render(<AssistantPage />);
    await userEvent.selectOptions(screen.getByLabelText("Search mode"), "bm25");
    await userEvent.type(screen.getByLabelText(/as of date/i), "2024-06-01");
    await userEvent.click(screen.getByLabelText(/Fast/));
    await ask();
    await screen.findByText(/Employees get 20 days/);
    expect(askQuestion.mock.calls[0][0]).toEqual({
      query: "How many leave days?", mode: "bm25", model_choice: "fast", as_of_date: "2024-06-01",
    });
  });

  it("shows citation chips, version footer, latency and chunks for an answer", async () => {
    askQuestion.mockResolvedValue(answered);
    render(<AssistantPage />);
    await ask();
    expect(await screen.findByText("Leave.pdf · p. 2 · v2.0")).toBeInTheDocument();
    expect(screen.getByText(/^Policy version\(s\) used:/)).toBeInTheDocument();
    expect(screen.getByText("93.4 s")).toBeInTheDocument();
    expect(screen.getByText("Retrieved chunks (1)")).toBeInTheDocument();
    expect(screen.getByText("score 3.123")).toBeInTheDocument();
  });

  it("labels sources of a mixed refusal as related, not as support", async () => {
    askQuestion.mockResolvedValue({
      ...base, refused: true, mixed_refusal: true, answer: "I cannot answer based on internal documentation.",
      citations: [{ document: "Leave.pdf", page: 2, section: "Leave", version: "2.0" }],
    });
    render(<AssistantPage />);
    await ask();
    expect(await screen.findByText("Related sources retrieved")).toBeInTheDocument();
    expect(screen.queryByText("Cited in the answer")).not.toBeInTheDocument();
    expect(screen.getByText(/do not/)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Source trail" })).not.toBeInTheDocument();
  });

  it("shows a plain refusal without any sources", async () => {
    askQuestion.mockResolvedValue({ ...base, refused: true, model: null, answer: "I cannot answer based on internal documentation.", citations: [] });
    render(<AssistantPage />);
    await ask();
    expect(await screen.findByText("No answer from the documents")).toBeInTheDocument();
    expect(screen.queryByText("Related sources retrieved")).not.toBeInTheDocument();
    expect(screen.getByText(/no model call/)).toBeInTheDocument();
  });

  it("shows the linked policies panel and marks linked chunks", async () => {
    askQuestion.mockResolvedValue({
      ...answered,
      links_used: [{ source_chunk_id: "c0", target_chunk_id: "c1", source_document: "WFH.pdf", target_document: "Leave.pdf", relation: "references" }],
    });
    render(<AssistantPage />);
    await ask();
    expect(await screen.findByText("Linked policies (1)")).toBeInTheDocument();
    expect(screen.getByText("added via link")).toBeInTheDocument();
  });

  it("shows a waiting state with a Cancel button and cancels the request", async () => {
    askQuestion.mockImplementation((_body, signal) => new Promise((_resolve, reject) => {
      signal.addEventListener("abort", () => reject(new DOMException("aborted", "AbortError")));
    }));
    render(<AssistantPage />);
    await ask();
    expect(await screen.findByText("Reading policy documents…")).toBeInTheDocument();
    expect(screen.getByLabelText("Elapsed time")).toHaveTextContent("00:00");
    expect(screen.getByRole("button", { name: "Ask" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(await screen.findByText(/^Cancelled/)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByLabelText("Your question")).not.toBeDisabled());
  });

  it("explains how to start the backend when it is offline", async () => {
    askQuestion.mockRejectedValue(new ApiError("Cannot reach the backend at http://127.0.0.1:8000.", { offline: true }));
    render(<AssistantPage />);
    await ask();
    expect(await screen.findByText("The backend is not running")).toBeInTheDocument();
    expect(screen.getByText(/uvicorn backend.main:app/)).toBeInTheDocument();
  });

  it("explains a timeout (504)", async () => {
    askQuestion.mockRejectedValue(new ApiError("still generating", { status: 504 }));
    render(<AssistantPage />);
    await ask();
    expect(await screen.findByText(/time limit ran out/)).toBeInTheDocument();
  });
});
