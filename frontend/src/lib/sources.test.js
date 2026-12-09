import { describe, expect, it } from "vitest";
import { ALSO_LABEL, CITED_LABEL, DOC_STYLES, NONE_CITED_LABEL, chunksFor, documentStyles, groupSources, trailFor } from "./sources.js";

const leave = { document: "Leave_Policy_v2.pdf", page: 1, section: "Leave" };
const wfh = { document: "WFH_Policy.pdf", page: 2, section: "Remote" };

describe("groupSources", () => {
  it("splits cited documents from the others (case-insensitive)", () => {
    const groups = groupSources({ citations: [wfh, leave], cited_documents: ["leave_policy_v2.pdf"] });
    expect(groups).toEqual([
      { label: CITED_LABEL, citations: [leave] },
      { label: ALSO_LABEL, citations: [wfh] },
    ]);
  });
  it("drops an empty group", () => {
    expect(groupSources({ citations: [leave], cited_documents: ["leave_policy_v2.pdf"] })).toHaveLength(1);
  });
  it("uses one neutral group when nothing valid was cited", () => {
    expect(groupSources({ citations: [leave, wfh], cited_documents: [] })).toEqual([
      { label: NONE_CITED_LABEL, citations: [leave, wfh] },
    ]);
    expect(groupSources({ citations: [leave, wfh] })[0].label).toBe(NONE_CITED_LABEL);
  });
  it("returns nothing without citations", () => {
    expect(groupSources({ citations: [], cited_documents: [] })).toEqual([]);
  });
  it("finds the passages behind a citation", () => {
    const chunks = [{ chunk_id: "1", ...leave, content: "a" }, { chunk_id: "2", ...wfh, content: "b" }];
    expect(chunksFor(leave, chunks).map((c) => c.content)).toEqual(["a"]);
  });
});

describe("documentStyles", () => {
  it("gives each document its own style, in order of first appearance, and the same style on repeat", () => {
    const groups = [{ label: CITED_LABEL, citations: [leave, { ...leave, page: 3 }, wfh] }];
    const styles = documentStyles(groups);
    expect(styles.get(leave.document)).toBe(DOC_STYLES[0]);
    expect(styles.get(wfh.document)).toBe(DOC_STYLES[1]);
    expect(styles.size).toBe(2);
  });
});

describe("trailFor", () => {
  it("lists each cited document once with sorted unique pages and its version", () => {
    const groups = [{ label: CITED_LABEL, citations: [{ ...leave, page: 3, version: "2.0" }, { ...leave, page: 1, version: "2.0" }, { ...leave, page: 3, version: "2.0" }] }];
    expect(trailFor(groups)).toEqual([{ document: leave.document, version: "2.0", pages: [1, 3] }]);
  });

  it("is empty when nothing was validly cited", () => {
    expect(trailFor([{ label: NONE_CITED_LABEL, citations: [leave] }])).toEqual([]);
    expect(trailFor([{ label: ALSO_LABEL, citations: [leave] }])).toEqual([]);
  });
});
