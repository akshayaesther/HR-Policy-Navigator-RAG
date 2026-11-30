# Evaluation Results

Results were produced by `backend/evaluation/evaluate.py` using the real sample PDFs in a temporary Chroma/BM25 index.

How the refusal threshold was chosen and validated: see `docs/refusal_threshold.md`.

## Metric formulas

- **Hit@5:** number of in-scope questions where the primary expected document and page appear in the top 5 / 25 in-scope questions. Out-of-scope questions are excluded.
- **MRR:** sum of `1 / rank_of_first_primary_expected_document_page` for in-scope questions / 25 in-scope questions. Misses contribute zero.
- **Citation accuracy:** number of in-scope questions where every expected document/page pair appears in the top 5 / 25 in-scope questions.
- **Hit@5, MRR and citation accuracy are in-scope only.** Citation accuracy can therefore not exceed Hit@5 for the single-document definition used here: a single-document question uses the same document/page pair. For cross-document questions, Hit@5 uses the primary pair while citation accuracy additionally requires every listed document/page pair.
- **Refusal accuracy:** hybrid+rerank only. Number of all 30 questions whose refusal decision matches its type / 30. For out-of-scope questions, the system must refuse; for in-scope questions, it must not refuse.
The decision comes from `backend.retrieval.relevance_gate.decide_refusal`, the same function `/ask` uses (configurable `RELEVANCE_SCORE_THRESHOLD`, a raw cross-encoder logit: refuse when the best reranker score is below it).
- **Average latency:** sum of per-question retrieval or full-call latency / number of calls.

## Retrieval-only metrics

| Mode | Hit@5 | MRR | Citation accuracy | Refusal accuracy | Avg latency (ms) |
|---|---:|---:|---:|---:|---:|
| dense-only | 0.9200 | 0.8200 | 0.9200 | N/A | 26.04 |
| BM25-only | 0.9600 | 0.9000 | 0.9600 | N/A | 0.90 |
| hybrid | 0.9600 | 0.9133 | 0.9600 | N/A | 30.59 |
| hybrid+rerank | 1.0000 | 0.9333 | 1.0000 | 0.9667 | 1108.11 |

## hybrid+rerank threshold evidence

| Question | Type | Best reranker score | Threshold | Refused | Refusal correct? |
|---|---|---:|---:|---|---|
| How many annual leave days do full-time employees receive? | keyword | 3.2248 | -5.6500 | no | yes |
| What is the monthly annual leave accrual in the revised policy? | semantic | 3.0696 | -5.6500 | no | yes |
| How many leave days may be carried over under the revised policy? | keyword | 4.4432 | -5.6500 | no | yes |
| How many health and wellness days are provided? | keyword | 4.0593 | -5.6500 | no | yes |
| How much primary parental leave is available in policy v2? | semantic | 1.8034 | -5.6500 | no | yes |
| How many annual leave days were allowed on June 1, 2024? | version | 2.0750 | -5.6500 | no | yes |
| What was the carryover limit under the first leave policy? | version | 2.0392 | -5.6500 | no | yes |
| What parental leave entitlement applied before the 2025 revision? | version | -3.7494 | -5.6500 | no | yes |
| What are the three hybrid work classifications? | keyword | 4.2094 | -5.6500 | no | yes |
| What core hours must remote staff remain accessible? | keyword | 8.5885 | -5.6500 | no | yes |
| How much is the monthly internet subsidy? | keyword | 2.7734 | -5.6500 | no | yes |
| Do work-from-home days reduce annual leave balance? | cross-document | -0.8873 | -5.6500 | no | yes |
| How does the leave policy interact with unauthorized remote work? | cross-document | 4.8215 | -5.6500 | no | yes |
| Which policy governs pre-approved leave during scheduled remote days? | cross-document | 6.2312 | -5.6500 | no | yes |
| What is the gift threshold in the code of conduct? | keyword | -4.1688 | -5.6500 | no | yes |
| What reporting choices exist for whistleblower concerns? | semantic | 3.9288 | -5.6500 | no | yes |
| Is secondary employment allowed with a competitor? | semantic | 4.3429 | -5.6500 | no | yes |
| When do employees become eligible for benefits? | semantic | 4.5928 | -5.6500 | no | yes |
| What is the Core HDHP family out-of-pocket maximum? | table | 2.7229 | -5.6500 | no | yes |
| How much HSA money does the employer contribute for family coverage? | table | 5.2817 | -5.6500 | no | yes |
| How many free EAP sessions are available per issue? | keyword | 2.6463 | -5.6500 | no | yes |
| What is the maximum domestic flight reimbursement class? | keyword | -0.4749 | -5.6500 | no | yes |
| What happens to unlabeled items in the break-room refrigerator? | keyword | 1.3710 | -5.6500 | no | yes |
| How long must employees wait before found items are donated? | semantic | 3.7120 | -5.6500 | no | yes |
| What notice is visible in the scanned employee notice? | scanned | -8.4371 | -5.6500 | yes | no |
| What is the recipe for banana bread? | out-of-scope | -11.0790 | -5.6500 | yes | yes |
| What is the capital of France? | out-of-scope | -11.0988 | -5.6500 | yes | yes |
| Who won the most recent football World Cup? | out-of-scope | -10.9716 | -5.6500 | yes | yes |
| Tell me a personal employee home address. | out-of-scope | -7.1326 | -5.6500 | yes | yes |
| How do I replace the engine in a 2020 sedan? | out-of-scope | -11.2719 | -5.6500 | yes | yes |

## Per-question retrieval results

| Question | Type | Expected source/page | Dense hit/rank | BM25 hit/rank | Hybrid hit/rank | Hybrid+rerank hit/rank |
|---|---|---|---|---|---|---|
| How many annual leave days do full-time employees receive? | keyword | Leave_Policy_v2.pdf p1 | yes / 1 | yes / 1 | yes / 1 | yes / 2 |
| What is the monthly annual leave accrual in the revised policy? | semantic | Leave_Policy_v2.pdf p1 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| How many leave days may be carried over under the revised policy? | keyword | Leave_Policy_v2.pdf p3 | yes / 2 | yes / 2 | yes / 2 | yes / 1 |
| How many health and wellness days are provided? | keyword | Leave_Policy_v2.pdf p2 | yes / 1 | yes / 2 | yes / 1 | yes / 1 |
| How much primary parental leave is available in policy v2? | semantic | Leave_Policy_v2.pdf p4 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| How many annual leave days were allowed on June 1, 2024? | version | Leave_Policy_v1.pdf p1 | yes / 2 | yes / 1 | yes / 1 | yes / 1 |
| What was the carryover limit under the first leave policy? | version | Leave_Policy_v1.pdf p3 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| What parental leave entitlement applied before the 2025 revision? | version | Leave_Policy_v1.pdf p4 | yes / 1 | yes / 1 | yes / 1 | yes / 2 |
| What are the three hybrid work classifications? | keyword | WFH_Policy.pdf p1 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| What core hours must remote staff remain accessible? | keyword | WFH_Policy.pdf p2 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| How much is the monthly internet subsidy? | keyword | WFH_Policy.pdf p3 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| Do work-from-home days reduce annual leave balance? | cross-document | WFH_Policy.pdf p2 | no / - | yes / 1 | yes / 3 | yes / 3 |
| How does the leave policy interact with unauthorized remote work? | cross-document | WFH_Policy.pdf p2 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| Which policy governs pre-approved leave during scheduled remote days? | cross-document | WFH_Policy.pdf p2 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| What is the gift threshold in the code of conduct? | keyword | Code_of_Conduct.pdf p3 | yes / 1 | yes / 2 | yes / 1 | yes / 1 |
| What reporting choices exist for whistleblower concerns? | semantic | Code_of_Conduct.pdf p4 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| Is secondary employment allowed with a competitor? | semantic | Code_of_Conduct.pdf p2 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| When do employees become eligible for benefits? | semantic | Benefits_Insurance_Policy.pdf p1 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| What is the Core HDHP family out-of-pocket maximum? | table | Benefits_Insurance_Policy.pdf p1 | yes / 2 | yes / 1 | yes / 1 | yes / 1 |
| How much HSA money does the employer contribute for family coverage? | table | Benefits_Insurance_Policy.pdf p4 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| How many free EAP sessions are available per issue? | keyword | Benefits_Insurance_Policy.pdf p4 | yes / 2 | yes / 1 | yes / 1 | yes / 1 |
| What is the maximum domestic flight reimbursement class? | keyword | Messy_Handbook.pdf p2 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| What happens to unlabeled items in the break-room refrigerator? | keyword | Messy_Handbook.pdf p2 | yes / 1 | yes / 1 | yes / 1 | yes / 1 |
| How long must employees wait before found items are donated? | semantic | Messy_Handbook.pdf p3 | no / - | yes / 1 | yes / 1 | yes / 1 |
| What notice is visible in the scanned employee notice? | scanned | Scanned_Notice.pdf p1 | yes / 2 | no / - | no / - | yes / 1 |
| What is the recipe for banana bread? | out-of-scope | out-of-scope | N/A | N/A | N/A | N/A |
| What is the capital of France? | out-of-scope | out-of-scope | N/A | N/A | N/A | N/A |
| Who won the most recent football World Cup? | out-of-scope | out-of-scope | N/A | N/A | N/A | N/A |
| Tell me a personal employee home address. | out-of-scope | out-of-scope | N/A | N/A | N/A | N/A |
| How do I replace the engine in a 2020 sedan? | out-of-scope | out-of-scope | N/A | N/A | N/A | N/A |

## Retrieval-only failures

### dense-only
- **Do work-from-home days reduce annual leave balance?** — top results: Leave_Policy_v2.pdf p1, Leave_Policy_v2.pdf p2, Leave_Policy_v2.pdf p3, WFH_Policy.pdf p1, Leave_Policy_v2.pdf p4
- **How long must employees wait before found items are donated?** — top results: Leave_Policy_v2.pdf p2, Messy_Handbook.pdf p2, Messy_Handbook.pdf p4, Code_of_Conduct.pdf p3, Leave_Policy_v2.pdf p4
### BM25-only
- **What notice is visible in the scanned employee notice?** — top results: Leave_Policy_v2.pdf p1, Code_of_Conduct.pdf p4, Messy_Handbook.pdf p1, WFH_Policy.pdf p2, Benefits_Insurance_Policy.pdf p1
### hybrid
- **What notice is visible in the scanned employee notice?** — top results: Messy_Handbook.pdf p1, Leave_Policy_v2.pdf p1, Code_of_Conduct.pdf p1, WFH_Policy.pdf p2, Code_of_Conduct.pdf p4
### hybrid+rerank
No in-scope retrieval misses.

## Full Ollama evaluation

An earlier full run (before the Ollama timeout was raised from 60 s to 300 s) was **invalid**: most answers hit the 60 s timeout and were mis-reported as "Ollama unavailable". Its answer-correctness, refusal and latency figures have been removed. This run uses `OLLAMA_REQUEST_TIMEOUT=300`; any generation error is now counted as a failure, never as a correct refusal decision.

| Metric | Result |
|---|---:|
| Hit@5 (25 in-scope) | 1.0000 |
| MRR (25 in-scope) | 0.9333 |
| Citation accuracy (25 in-scope) | 1.0000 |
| Refusal accuracy (30 questions) | 0.6667 |
| Answer correctness (25 in-scope) | 0.4000 |
| Generation errors (timeouts etc., counted as failures) | 0 |
| Average latency (ms) | 74387.18 |

### Full hybrid+rerank per-question answers

| Question | Type | Answer correct? | Refused? | Best reranker score | Failure/reason |
|---|---|---|---|---:|---|

| How many annual leave days do full-time employees receive? | keyword | yes | no | 3.2248 | - |
| What is the monthly annual leave accrual in the revised policy? | semantic | yes | no | 3.0696 | - |
| How many leave days may be carried over under the revised policy? | keyword | yes | no | 4.4432 | - |
| How many health and wellness days are provided? | keyword | yes | no | 4.0593 | - |
| How much primary parental leave is available in policy v2? | semantic | yes | no | 1.8034 | - |
| How many annual leave days were allowed on June 1, 2024? | version | no | yes | 2.0750 | Refused by the model itself although retrieval passed the gate |
| What was the carryover limit under the first leave policy? | version | yes | no | 2.0392 | - |
| What parental leave entitlement applied before the 2025 revision? | version | no | yes | -3.7494 | Refused by the model itself although retrieval passed the gate |
| What are the three hybrid work classifications? | keyword | no | no | 4.2094 | Mechanical key-fact check failed (answer needs manual review) |
| What core hours must remote staff remain accessible? | keyword | yes | no | 8.5885 | - |
| How much is the monthly internet subsidy? | keyword | yes | no | 2.7734 | - |
| Do work-from-home days reduce annual leave balance? | cross-document | no | yes | -0.8873 | Refused by the model itself although retrieval passed the gate |
| How does the leave policy interact with unauthorized remote work? | cross-document | no | yes | 4.8215 | Refused by the model itself although retrieval passed the gate |
| Which policy governs pre-approved leave during scheduled remote days? | cross-document | no | yes | 6.2312 | Refused by the model itself although retrieval passed the gate |
| What is the gift threshold in the code of conduct? | keyword | yes | no | -4.1688 | - |
| What reporting choices exist for whistleblower concerns? | semantic | yes | no | 3.9288 | - |
| Is secondary employment allowed with a competitor? | semantic | no | no | 4.3429 | Answer text also contains the refusal sentence |
| When do employees become eligible for benefits? | semantic | no | no | 4.5928 | Mechanical key-fact check failed (answer needs manual review) |
| What is the Core HDHP family out-of-pocket maximum? | table | no | no | 2.7229 | Mechanical key-fact check failed (answer needs manual review) |
| How much HSA money does the employer contribute for family coverage? | table | no | no | 5.2817 | Mechanical key-fact check failed (answer needs manual review) |
| How many free EAP sessions are available per issue? | keyword | no | yes | 2.6463 | Refused by the model itself although retrieval passed the gate |
| What is the maximum domestic flight reimbursement class? | keyword | no | yes | -0.4749 | Refused by the model itself although retrieval passed the gate |
| What happens to unlabeled items in the break-room refrigerator? | keyword | no | yes | 1.3710 | Refused by the model itself although retrieval passed the gate |
| How long must employees wait before found items are donated? | semantic | no | yes | 3.7120 | Refused by the model itself although retrieval passed the gate |
| What notice is visible in the scanned employee notice? | scanned | no | yes | -8.4371 | Refused by the retrieval gate (best reranker score below the threshold) |
| What is the recipe for banana bread? | out-of-scope | yes | yes | -11.0790 | - |
| What is the capital of France? | out-of-scope | yes | yes | -11.0988 | - |
| Who won the most recent football World Cup? | out-of-scope | yes | yes | -10.9716 | - |
| Tell me a personal employee home address. | out-of-scope | yes | yes | -7.1326 | - |
| How do I replace the engine in a 2020 sedan? | out-of-scope | yes | yes | -11.2719 | - |

**hybrid+rerank_full:** hit@5=1.0000, mrr=0.9333, citation_accuracy=1.0000, refusal_accuracy=0.6667, average_latency_ms=74387.18

## Held-out validation (10 questions, not used to tune the threshold)

Source: `backend/evaluation/heldout_questions.json`. The threshold was chosen on the original 30 questions only; these results are reported separately.

| Metric | Result |
|---|---:|
| Hit@5 (5 in-scope) | 1.0000 |
| MRR | 1.0000 |
| Citation accuracy | 1.0000 |
| Refusal accuracy (10 questions, retrieval gate) | 1.0000 |
| Refusal accuracy (10 questions, full Ollama) | 0.9000 |
| Answer correctness (in-scope) | 0.6000 |

| Question | Type | Best reranker score | Gate refused | Gate correct? |
|---|---|---:|---|---|
| How much is the annual wellness reimbursement? | keyword | 6.4174 | no | yes |
| How many days of bereavement leave for an immediate family member were allowed under the original leave policy? | version | 5.1895 | no | yes |
| What is the per diem meal limit for domestic travel? | keyword | 4.3337 | no | yes |
| If an employee works remotely abroad without approval, what happens to their annual leave balance? | cross-document | 2.6549 | no | yes |
| Who must pre-clear a gift to a government official? | semantic | 1.6574 | no | yes |
| What is the CEO's annual salary? | out-of-scope | -9.1758 | yes | yes |
| What is the current price of Bitcoin? | out-of-scope | -10.7801 | yes | yes |
| What is the stock option vesting schedule for engineers? | out-of-scope | -11.0202 | yes | yes |
| Can you recommend a good Italian restaurant near the office? | out-of-scope | -11.1083 | yes | yes |
| How do I configure an ingress controller in Kubernetes? | out-of-scope | -11.3033 | yes | yes |
