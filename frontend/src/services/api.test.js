import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, deleteDocument, listDocuments } from "./api.js";

afterEach(() => vi.restoreAllMocks());

describe("api service", () => {
  it("marks a network failure as offline", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await expect(listDocuments()).rejects.toMatchObject({ offline: true });
  });

  it("turns a backend error into a readable message", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: false, status: 409, json: async () => ({ detail: "A new policy version must be higher." }),
    }));
    const error = await listDocuments().catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(409);
    expect(error.message).toBe("A new policy version must be higher.");
    expect(error.offline).toBe(false);
  });

  it("handles 204 on delete and encodes the id", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 204 });
    vi.stubGlobal("fetch", fetchMock);
    await expect(deleteDocument("a b.pdf")).resolves.toBeNull();
    expect(fetchMock.mock.calls[0][0]).toContain("/documents/a%20b.pdf");
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: "DELETE" });
  });
});
