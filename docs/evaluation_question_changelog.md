# Evaluation question changelog

Every edit to `backend/evaluation/questions.json` (the original 30 questions) is listed here. Questions have no id field, so the id is the 1-based position in the file (the line number minus 1). This file also records one correction to an expected-facts entry (row 23). No other question was changed.

| # | Question | Field | Old | New | Reason |
|---:|---|---|---|---|---|
| 19 | What is the Core HDHP family out-of-pocket maximum? | `reference_answer` | The Core HDHP family out-of-pocket maximum is 9000 dollars. | The Core HDHP family out-of-pocket maximum is 12000 dollars. | `Benefits_Insurance_Policy.pdf` page 1, plan table: Core HDHP + HSA shows Out-of-Pocket Max (Indiv / Family) = $6,000 / $12,000. $9,000 is the Standard PPO family figure. See `docs/hdhp_reference_page1.png`. |
| 23 | What happens to unlabeled items in the break-room refrigerator? | expected key facts (`KEY_FACTS` in `backend/evaluation/evaluate.py`; the checker and `questions.json` are unchanged) | `friday` AND `dispose\|disposed\|discard\|thrown` | `dispose\|disposed\|discard\|thrown` | The question asks only what happens to unlabeled items; the "every Friday" timing is in the neighbouring sentence of `Messy_Handbook.pdf` page 2 ("purged every Friday at 5:00 PM") and is not what was asked. The model answer ("disposed of without exception") is correct. Both scores are reported in `docs/evaluation_results.md` (before and after this correction). Changed after the full evaluation had been run, so the saved JSON still holds the old verdict. |

The held-out questions (`heldout_questions.json`) have not been edited since they were written.
