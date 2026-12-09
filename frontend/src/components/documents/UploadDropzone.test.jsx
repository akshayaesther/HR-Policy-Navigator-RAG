import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import UploadDropzone from "./UploadDropzone.jsx";

describe("UploadDropzone", () => {
  it("passes only pdf and md files and reports the rest", () => {
    const onFiles = vi.fn();
    render(<UploadDropzone onFiles={onFiles} />);
    const pdf = new File(["x"], "a.pdf", { type: "application/pdf" });
    const exe = new File(["x"], "virus.exe");
    fireEvent.change(screen.getByLabelText(/choose policy documents/i), { target: { files: [pdf, exe] } });
    expect(onFiles).toHaveBeenCalledWith([pdf]);
    expect(screen.getByRole("alert")).toHaveTextContent("virus.exe");
  });
});
