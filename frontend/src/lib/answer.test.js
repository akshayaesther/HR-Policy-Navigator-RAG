import { describe, expect, it } from "vitest";
import { citationLabel, formatElapsed, formatLatency, splitAnswer } from "./answer.js";

describe("answer helpers", () => {
  it("splits the version footer from the answer body", () => {
    const { body, footer } = splitAnswer("20 days (a.pdf, page 2).\n\nPolicy version(s) used: a.pdf, version 1.0, effective 2024-01-01.");
    expect(body).toBe("20 days (a.pdf, page 2).");
    expect(footer).toMatch(/^Policy version\(s\) used: a\.pdf/);
  });
  it("returns no footer when there is none", () => {
    expect(splitAnswer("Plain.")).toEqual({ body: "Plain.", footer: null });
  });
  it("formats time and citations", () => {
    expect(formatElapsed(75)).toBe("01:15");
    expect(formatLatency(850)).toBe("850 ms");
    expect(formatLatency(93400)).toBe("93.4 s");
    expect(citationLabel({ document: "A.pdf", page: 2, version: "2.0" })).toBe("A.pdf · p. 2 · v2.0");
    expect(citationLabel({ document: "A.pdf", page: 2, version: null })).toBe("A.pdf · p. 2");
  });
});
