/** 0.9333 -> "0.933" (retrieval scores are shown as the saved decimals, not percentages). */
export const score = (v) => (v === null || v === undefined ? "—" : Number(v).toFixed(3));

/** 0.9 -> "90.0%". */
export const percent = (v) => (v === null || v === undefined ? "—" : `${(Number(v) * 100).toFixed(1)}%`);
