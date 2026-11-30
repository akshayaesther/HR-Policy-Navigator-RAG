# Evaluation question changelog

Every edit to `backend/evaluation/questions.json` (the original 30 questions) is listed here. Questions have no id field, so the id is the 1-based position in the file (the line number minus 1). No other question was changed.

| # | Question | Field | Old | New | Reason |
|---:|---|---|---|---|---|
| 19 | What is the Core HDHP family out-of-pocket maximum? | `reference_answer` | The Core HDHP family out-of-pocket maximum is 9000 dollars. | The Core HDHP family out-of-pocket maximum is 12000 dollars. | `Benefits_Insurance_Policy.pdf` page 1, plan table: Core HDHP + HSA shows Out-of-Pocket Max (Indiv / Family) = $6,000 / $12,000. $9,000 is the Standard PPO family figure. See `docs/hdhp_reference_page1.png`. |

The held-out questions (`heldout_questions.json`) have not been edited since they were written.
