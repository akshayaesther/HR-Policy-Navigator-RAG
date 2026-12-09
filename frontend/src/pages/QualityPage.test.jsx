import { render, screen } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../services/api.js", async () => {
  const actual = await vi.importActual("../services/api.js");
  return { ...actual, getQuality: vi.fn() };
});
import { ApiError, getQuality } from "../services/api.js";
import QualityPage from "./QualityPage.jsx";

beforeAll(() => {
  globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
});
beforeEach(() => vi.clearAllMocks());

const summary = {
  note: "Small test sets: 30 original questions and 10 held-out questions.",
  datasets: [
    {
      key: "original_30", label: "Original 30 questions", question_count: 30,
      retrieval: [
        { mode: "dense-only", hit_at_5: 0.92, mrr: 0.82, gate_refusal_accuracy: null },
        { mode: "hybrid+rerank", hit_at_5: 1.0, mrr: 0.9333, gate_refusal_accuracy: 0.9667 },
      ],
      full_pipeline: { refusal_accuracy: 0.9, answer_correctness: 0.88, generation_errors: 0 },
    },
    { key: "heldout_10", label: "Held-out 10 questions", question_count: 10, retrieval: [], full_pipeline: null },
  ],
};

describe("QualityPage", () => {
  it("shows the small-test-set note and the exact saved numbers", async () => {
    getQuality.mockResolvedValue(summary);
    render(<QualityPage />);
    expect(await screen.findByRole("note")).toHaveTextContent("Small test sets");
    expect(screen.getByText("0.933")).toBeInTheDocument(); // MRR from the saved file
    expect(screen.getByText("0.967")).toBeInTheDocument(); // gate refusal accuracy
    expect(screen.getByText(/refusal accuracy 90.0%, answer correctness 88.0%/)).toBeInTheDocument();
    expect(screen.getByText(/n=30/)).toBeInTheDocument();
    expect(screen.queryByText(/Held-out 10 questions \(n/)).not.toBeInTheDocument(); // nothing invented
  });

  it("says so when no results exist", async () => {
    getQuality.mockResolvedValue({ note: "n", datasets: [{ key: "a", label: "A", retrieval: [], full_pipeline: null }] });
    render(<QualityPage />);
    expect(await screen.findByText("No saved evaluation results found")).toBeInTheDocument();
  });

  it("shows the offline message", async () => {
    getQuality.mockRejectedValue(new ApiError("Cannot reach the backend", { offline: true }));
    render(<QualityPage />);
    expect(await screen.findByText("The backend is not running")).toBeInTheDocument();
  });
});
