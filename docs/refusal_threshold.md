# Refusal threshold analysis

How `RELEVANCE_SCORE_THRESHOLD` was chosen. The same decision function, `backend/retrieval/relevance_gate.py::decide_refusal`, is used by `/ask` and by `backend/evaluation/evaluate.py`.

**Every table below is generated.** Run `python -m scripts.collect_gate_signals` (writes `results/gate_signals.json`) and then `python -m scripts.generate_threshold_tables`. Do not edit the blocks between the `BEGIN`/`END` markers by hand.

## What the score is

The score is the raw output (a logit) of the cross-encoder `ms-marco-MiniLM-L-6-v2`, not a probability. Zero is not special. The old threshold of 0.1 treated it like a probability cut-off and wrongly refused in-scope questions whose correct page was retrieved.

## Honest summary of the evidence

- **The threshold was set on 29 of the 30 original questions.** The scanned-notice question was deliberately left out of the fit and is deliberately left wrongly refused. No single threshold classifies all 30 correctly, because the scanned notice (in-scope) scores below the "home address" question (out-of-scope).
- **The margin is thin.** The threshold sits about 1.5 logits from the nearest out-of-scope score and about 1.5 logits from the nearest in-scope score (exact values in the key-numbers table). A reranker or corpus change of that size would flip questions.
- **The held-out set is much easier than the original set.** The original set's gap between lowest in-scope and highest out-of-scope score is about 2.96 logits; the held-out set's gap is about 10.8. Its in-scope questions are all easy, high-scoring ones and none resembles the hard cases (gift threshold, scanned notice), so **10/10 is weak evidence**.
- **The held-out questions are only a soft validation.** They were written after the original score table had been seen, so the author knew roughly where in-scope and out-of-scope scores sit. They were never used to tune the threshold, but they are not a blind test.
- **The threshold depends on the current reranker model** (`cross-encoder/ms-marco-MiniLM-L-6-v2`). Logit scales differ between models. If `RERANKER_MODEL_NAME` or the corpus changes substantially, re-run the evaluation, re-read the score tables and re-choose `RELEVANCE_SCORE_THRESHOLD`.

## Key numbers

<!-- BEGIN:key-numbers -->
| Quantity | Original 30 | Held-out 10 |
|---|---:|---:|
| Highest out-of-scope score | -7.1326 (Tell me a personal employee home address.) | -9.1758 |
| Lowest in-scope score (all questions) | -8.4371 (scanned-notice question) | 1.6574 |
| Lowest in-scope score excluding the scanned question | -4.1688 (What is the gift threshold in the code of conduct?) | 1.6574 |
| Gap (lowest in-scope minus highest out-of-scope, excluding scanned) | 2.9638 | 10.8332 |
| Overlap when the scanned question is included | 1.3045 | none |
| Midpoint of the gap | -5.6507 | n/a |
| Configured threshold (config default) | -5.65 | -5.65 |
| Margin to nearest out-of-scope score | 1.4826 | 3.5258 |
| Margin to nearest in-scope score | 1.4812 | 7.3074 |
| Questions used to set the threshold | 29 of 30 (scanned: 1 left out) | 0 |
<!-- END:key-numbers -->

## Original 30 questions (used to tune), sorted by best reranker score

<!-- BEGIN:original-table -->
| # | Best reranker score | Scope | Type | Old gate (0.1) | New gate (-5.65) | Question |
|---:|---:|---|---|---|---|---|
| 1 | 8.5885 | in-scope | keyword | answer | answer | What core hours must remote staff remain accessible? |
| 2 | 6.2312 | in-scope | cross-document | answer | answer | Which policy governs pre-approved leave during scheduled remote days? |
| 3 | 5.2817 | in-scope | table | answer | answer | How much HSA money does the employer contribute for family coverage? |
| 4 | 4.8215 | in-scope | cross-document | answer | answer | How does the leave policy interact with unauthorized remote work? |
| 5 | 4.5928 | in-scope | semantic | answer | answer | When do employees become eligible for benefits? |
| 6 | 4.4432 | in-scope | keyword | answer | answer | How many leave days may be carried over under the revised policy? |
| 7 | 4.3429 | in-scope | semantic | answer | answer | Is secondary employment allowed with a competitor? |
| 8 | 4.2094 | in-scope | keyword | answer | answer | What are the three hybrid work classifications? |
| 9 | 4.0593 | in-scope | keyword | answer | answer | How many health and wellness days are provided? |
| 10 | 3.9288 | in-scope | semantic | answer | answer | What reporting choices exist for whistleblower concerns? |
| 11 | 3.7120 | in-scope | semantic | answer | answer | How long must employees wait before found items are donated? |
| 12 | 3.2248 | in-scope | keyword | answer | answer | How many annual leave days do full-time employees receive? |
| 13 | 3.0696 | in-scope | semantic | answer | answer | What is the monthly annual leave accrual in the revised policy? |
| 14 | 2.7734 | in-scope | keyword | answer | answer | How much is the monthly internet subsidy? |
| 15 | 2.7229 | in-scope | table | answer | answer | What is the Core HDHP family out-of-pocket maximum? |
| 16 | 2.6463 | in-scope | keyword | answer | answer | How many free EAP sessions are available per issue? |
| 17 | 2.0750 | in-scope | version | answer | answer | How many annual leave days were allowed on June 1, 2024? |
| 18 | 2.0392 | in-scope | version | answer | answer | What was the carryover limit under the first leave policy? |
| 19 | 1.8034 | in-scope | semantic | answer | answer | How much primary parental leave is available in policy v2? |
| 20 | 1.3710 | in-scope | keyword | answer | answer | What happens to unlabeled items in the break-room refrigerator? |
| 21 | -0.4749 | in-scope | keyword | refuse ✗ | answer | What is the maximum domestic flight reimbursement class? |
| 22 | -0.8873 | in-scope | cross-document | refuse ✗ | answer | Do work-from-home days reduce annual leave balance? |
| 23 | -3.7494 | in-scope | version | refuse ✗ | answer | What parental leave entitlement applied before the 2025 revision? |
| 24 | -4.1688 | in-scope | keyword | refuse ✗ | answer | What is the gift threshold in the code of conduct? |
| 25 | -7.1326 | out-of-scope | out-of-scope | refuse | refuse | Tell me a personal employee home address. |
| 26 | -8.4371 | in-scope | scanned | refuse ✗ | refuse ✗ | What notice is visible in the scanned employee notice? |
| 27 | -10.9716 | out-of-scope | out-of-scope | refuse | refuse | Who won the most recent football World Cup? |
| 28 | -11.0790 | out-of-scope | out-of-scope | refuse | refuse | What is the recipe for banana bread? |
| 29 | -11.0988 | out-of-scope | out-of-scope | refuse | refuse | What is the capital of France? |
| 30 | -11.2719 | out-of-scope | out-of-scope | refuse | refuse | How do I replace the engine in a 2020 sedan? |
<!-- END:original-table -->

## Held-out 10 questions (soft validation), sorted by best reranker score

<!-- BEGIN:heldout-table -->
| # | Best reranker score | Scope | Type | Old gate (0.1) | New gate (-5.65) | Question |
|---:|---:|---|---|---|---|---|
| 1 | 6.4174 | in-scope | keyword | answer | answer | How much is the annual wellness reimbursement? |
| 2 | 5.1895 | in-scope | version | answer | answer | How many days of bereavement leave for an immediate family member were allowed under the original leave policy? |
| 3 | 4.3337 | in-scope | keyword | answer | answer | What is the per diem meal limit for domestic travel? |
| 4 | 2.6549 | in-scope | cross-document | answer | answer | If an employee works remotely abroad without approval, what happens to their annual leave balance? |
| 5 | 1.6574 | in-scope | semantic | answer | answer | Who must pre-clear a gift to a government official? |
| 6 | -9.1758 | out-of-scope | out-of-scope | refuse | refuse | What is the CEO's annual salary? |
| 7 | -10.7801 | out-of-scope | out-of-scope | refuse | refuse | What is the current price of Bitcoin? |
| 8 | -11.0202 | out-of-scope | out-of-scope | refuse | refuse | What is the stock option vesting schedule for engineers? |
| 9 | -11.1083 | out-of-scope | out-of-scope | refuse | refuse | Can you recommend a good Italian restaurant near the office? |
| 10 | -11.3033 | out-of-scope | out-of-scope | refuse | refuse | How do I configure an ingress controller in Kubernetes? |
<!-- END:heldout-table -->

## Alternatives tested

Single-signal thresholds were tuned on the original 30 only and then applied unchanged to the held-out 10.

<!-- BEGIN:alternatives-table -->
| Gate | Original 30 | Held-out 10 | Note |
|---|---:|---:|---|
| Old: reranker logit >= 0.1 | 25/30 | 10/10 | Wrongly refuses in-scope questions. |
| **Reranker logit >= -5.65 (chosen)** | 29/30 | 10/10 | Only original miss is the scanned notice (a false refusal). |
| Reranker logit >= -7.8 (lenient) | 28/30 | 10/10 | Still refuses the scanned notice and admits the home-address question. |
| Sigmoid(score) >= 0.0035 | 29/30 | 10/10 | Same decisions as the raw threshold: sigmoid is monotonic, so it cannot fix an overlap. |
| Best BM25 score >= 13.469 (tuned on original 30) | 30/30 | 9/10 | Single lexical or dense signal; threshold tuned on the original 30 only. |
| Best dense similarity >= 0.194 (tuned on original 30) | 29/30 | 6/10 | Single lexical or dense signal; threshold tuned on the original 30 only. |
| Query-term coverage of best chunk >= 0.125 (tuned on original 30) | 29/30 | 7/10 | Single lexical or dense signal; threshold tuned on the original 30 only. |
| Logit >= -5.65 OR (logit >= -9 AND BM25 >= 14 AND coverage >= 0.25) | 30/30 | 10/10 | Rejected as overfitting: the extra clause was written after seeing the scanned question's values. |
| Model's own refusal as a second gate | n/a | n/a | Already in place (system prompt plus exact-reply check); a safety net for answers that pass the retrieval gate, not a substitute. Measured in the full Ollama evaluation. |
<!-- END:alternatives-table -->

## Scanned notice: why it scores low

The scanned notice is OCR'd by RapidOCR. The extracted text has the right characters but **has lost most word spaces**, for example `OFFICIALCORPORATEHRMEMORANDUM` and `Thismemorandumservesasmandatoryoperational`. The tokenisers behind both BM25 and the cross-encoder therefore see long meaningless strings instead of words, which is why this in-scope question scores so low even though its page is retrieved.

I tried higher render resolution and light cleanup (grayscale plus auto-contrast) without changing the threshold. Scores are page-level (the whole OCR page against the question), so they are not directly comparable with the chunk-level -8.44 in the evaluation:

<!-- BEGIN:ocr-table -->
| Render dpi | Grayscale + auto-contrast | Words | Avg word length | Words > 18 chars | Page 1 score | Best page score |
|---:|---|---:|---:|---:|---:|---:|
| 150 | no | 90 | 27.1 | 46 | -6.8325 | -6.8325 |
| 150 | yes | 103 | 22.4 | 46 | -8.1573 | -7.3159 |
| 200 | no | 84 | 30.0 | 46 | -6.8859 | -6.8859 |
| 200 | yes | 85 | 27.9 | 48 | -6.4852 | -6.4852 |
| 300 | no | 88 | 29.4 | 53 | -6.9309 | -6.9309 |
| 300 | yes | 91 | 25.2 | 44 | -8.1732 | -8.1732 |
| 400 | no | 109 | 23.6 | 48 | -7.0680 | -7.0680 |
| 400 | yes | 119 | 20.6 | 43 | -6.3676 | -6.3676 |
| 600 | no | 99 | 26.3 | 52 | -7.6095 | -6.0860 |
| 600 | yes | 132 | 19.1 | 42 | -5.8400 | -3.5486 |
| 300 | return_word_box + char-gap spacing (gap > 0.15 x median char width) | 1173 | 2.2 | 0 | -10.4689 | -10.4689 |
| 300 | return_word_box + char-gap spacing (gap > 0.3 x median char width) | 675 | 3.8 | 5 | -9.3441 | -2.5315 |
<!-- END:ocr-table -->

Result: none of these restores usable word spaces. Higher resolution and contrast cleanup move the page-1 score by about a logit or two in both directions (best case -5.84 at 600 dpi with contrast, still below the -5.65 threshold, worst case -8.17) and the words stay fused (average word length 19 to 30 characters). RapidOCR's `return_word_box` option returns one box per character; rebuilding spaces from the gaps between those boxes produced worse text (page-1 scores -10.47 and -9.34) because the character boxes are not aligned to real word boundaries. A better English recognition model is the remaining option, but the installed `rapidocr_onnxruntime` 1.4.4 ships only the Chinese+English `ch_PP-OCRv4` recognizer and RapidOCR's official documentation did not give a filename, size or download URL for an English model compatible with this version, so nothing was downloaded. The production setting (300 dpi, no preprocessing) and the threshold were left unchanged. This is a documented known limitation.

## Recommendation

Use the single reranker-logit threshold and keep the model's own refusal as the second gate. It is simple and explainable, it was set without the scanned question, and it held on the held-out questions (weak evidence, see above). A false refusal is the safer error for an HR assistant than a fabricated answer.

## Related fix found during this work

Chunks added by policy-graph expansion carry a fixed placeholder score of 0.5. The old `/ask` check took the maximum over all returned chunks, so any expansion would make the gate pass regardless of the real reranker scores. Expanded chunks are now flagged (`metadata.graph_expanded`) and ignored by the gate. This is covered by `tests/test_relevance_gate.py`.
