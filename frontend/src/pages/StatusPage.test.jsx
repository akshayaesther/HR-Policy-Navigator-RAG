import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../services/api.js", async () => {
  const actual = await vi.importActual("../services/api.js");
  return { ...actual, getHealth: vi.fn(), getMetrics: vi.fn() };
});
import { ApiError, getHealth, getMetrics } from "../services/api.js";
import StatusPage from "./StatusPage.jsx";

beforeEach(() => {
  vi.clearAllMocks();
  getHealth.mockResolvedValue({ status: "healthy", environment: "development" });
});

describe("StatusPage", () => {
  it("shows count, median latency and refusal rate", async () => {
    getMetrics.mockResolvedValue({ request_count: 5, error_count: 1, refused_count: 1, median_latency_ms: 92900, refusal_rate: 0.25 });
    render(<StatusPage />);
    expect(await screen.findByText("92.9 s")).toBeInTheDocument();
    expect(screen.getByText("25.0%")).toBeInTheDocument();
    expect(screen.getByText("5")).toBeInTheDocument();
    expect(screen.getByText(/1 failed/)).toBeInTheDocument();
    expect(screen.getByText(/Backend healthy/)).toBeInTheDocument();
  });

  it("shows an empty state and dashes before any question", async () => {
    getMetrics.mockResolvedValue({ request_count: 0, error_count: 0, refused_count: 0, median_latency_ms: null, refusal_rate: null });
    render(<StatusPage />);
    expect(await screen.findByText(/No questions have been asked/)).toBeInTheDocument();
    expect(screen.getAllByText("—")).toHaveLength(2);
  });

  it("shows the offline message", async () => {
    getHealth.mockRejectedValue(new ApiError("Cannot reach the backend", { offline: true }));
    getMetrics.mockRejectedValue(new ApiError("Cannot reach the backend", { offline: true }));
    render(<StatusPage />);
    expect(await screen.findByText("The backend is not running")).toBeInTheDocument();
  });
});
