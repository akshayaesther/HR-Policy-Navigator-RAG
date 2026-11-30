# Evaluation Results

Results were produced by `backend/evaluation/evaluate.py` using the real sample PDFs in a temporary Chroma/BM25 index.

## Metric formulas

- **Hit@5:** number of in-scope questions where the primary expected document and page appear in the top 5 / 25 in-scope questions. Out-of-scope questions are excluded.
- **MRR:** sum of `1 / rank_of_first_primary_expected_document_page` for in-scope questions / 25 in-scope questions. Misses contribute zero.
- **Citation accuracy:** number of in-scope questions where every expected document/page pair appears in the top 5 / 25 in-scope questions.
- **Hit@5, MRR and citation accuracy are in-scope only.** Citation accuracy can therefore not exceed Hit@5 for the single-document definition used here: a single-document question uses the same document/page pair. For cross-document questions, Hit@5 uses the primary pair while citation accuracy additionally requires every listed document/page pair.
- **Refusal accuracy:** hybrid+rerank only. Number of all 30 questions whose refusal decision matches its type / 30. For out-of-scope questions, the system must refuse; for in-scope questions, it must not refuse.
The threshold is the `/ask` reranker threshold (configurable `RELEVANCE_SCORE_THRESHOLD`, currently applied as: refuse when the maximum reranker score is below the threshold).
- **Average latency:** sum of per-question retrieval or full-call latency / number of calls.

## Retrieval-only metrics

| Mode | Hit@5 | MRR | Citation accuracy | Refusal accuracy | Avg latency (ms) |
|---|---:|---:|---:|---:|---:|
| dense-only | 0.9200 | 0.8200 | 0.9200 | N/A | 29.93 |
| BM25-only | 0.9600 | 0.9000 | 0.9600 | N/A | 1.12 |
| hybrid | 0.9600 | 0.9133 | 0.9600 | N/A | 31.29 |
| hybrid+rerank | 1.0000 | 0.9333 | 1.0000 | 0.8333 | 1041.61 |

## hybrid+rerank threshold evidence

| Question | Type | Best reranker score | Threshold | Refused | Refusal correct? |
|---|---|---:|---:|---|---|
| How many annual leave days do full-time employees receive? | keyword | 3.2248 | 0.1000 | no | yes |
| What is the monthly annual leave accrual in the revised policy? | semantic | 3.0696 | 0.1000 | no | yes |
| How many leave days may be carried over under the revised policy? | keyword | 4.4432 | 0.1000 | no | yes |
| How many health and wellness days are provided? | keyword | 4.0593 | 0.1000 | no | yes |
| How much primary parental leave is available in policy v2? | semantic | 1.8034 | 0.1000 | no | yes |
| How many annual leave days were allowed on June 1, 2024? | version | 2.0750 | 0.1000 | no | yes |
| What was the carryover limit under the first leave policy? | version | 2.0392 | 0.1000 | no | yes |
| What parental leave entitlement applied before the 2025 revision? | version | -3.7494 | 0.1000 | yes | no |
| What are the three hybrid work classifications? | keyword | 4.2094 | 0.1000 | no | yes |
| What core hours must remote staff remain accessible? | keyword | 8.5885 | 0.1000 | no | yes |
| How much is the monthly internet subsidy? | keyword | 2.7734 | 0.1000 | no | yes |
| Do work-from-home days reduce annual leave balance? | cross-document | -0.8873 | 0.1000 | yes | no |
| How does the leave policy interact with unauthorized remote work? | cross-document | 4.8215 | 0.1000 | no | yes |
| Which policy governs pre-approved leave during scheduled remote days? | cross-document | 6.2312 | 0.1000 | no | yes |
| What is the gift threshold in the code of conduct? | keyword | -4.1688 | 0.1000 | yes | no |
| What reporting choices exist for whistleblower concerns? | semantic | 3.9288 | 0.1000 | no | yes |
| Is secondary employment allowed with a competitor? | semantic | 4.3429 | 0.1000 | no | yes |
| When do employees become eligible for benefits? | semantic | 4.5928 | 0.1000 | no | yes |
| What is the Core HDHP family out-of-pocket maximum? | table | 2.7229 | 0.1000 | no | yes |
| How much HSA money does the employer contribute for family coverage? | table | 5.2817 | 0.1000 | no | yes |
| How many free EAP sessions are available per issue? | keyword | 2.6463 | 0.1000 | no | yes |
| What is the maximum domestic flight reimbursement class? | keyword | -0.4749 | 0.1000 | yes | no |
| What happens to unlabeled items in the break-room refrigerator? | keyword | 1.3710 | 0.1000 | no | yes |
| How long must employees wait before found items are donated? | semantic | 3.7120 | 0.1000 | no | yes |
| What notice is visible in the scanned employee notice? | scanned | -8.4371 | 0.1000 | yes | no |
| What is the recipe for banana bread? | out-of-scope | -11.0790 | 0.1000 | yes | yes |
| What is the capital of France? | out-of-scope | -11.0988 | 0.1000 | yes | yes |
| Who won the most recent football World Cup? | out-of-scope | -10.9716 | 0.1000 | yes | yes |
| Tell me a personal employee home address. | out-of-scope | -7.1326 | 0.1000 | yes | yes |
| How do I replace the engine in a 2020 sedan? | out-of-scope | -11.2719 | 0.1000 | yes | yes |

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

| Metric | Result |
|---|---:|
| Hit@5 (25 in-scope) | 1.0000 |
| MRR (25 in-scope) | 0.9333 |
| Citation accuracy (25 in-scope) | 1.0000 |
| Refusal accuracy (30 questions) | 0.8333 |
| Answer correctness (25 in-scope) | 0.0000 |
| Average latency (ms) | 43184.57 |

### Full hybrid+rerank per-question answers

| Question | Type | Answer correct? | Refused? | Best reranker score | Failure/reason |
|---|---|---|---|---:|---|

| How many annual leave days do full-time employees receive? | keyword | no | no | 3.2248 | Ollama unavailable at http://localhost:11434 |
| What is the monthly annual leave accrual in the revised policy? | semantic | no | no | 3.0696 | Ollama unavailable at http://localhost:11434 |
| How many leave days may be carried over under the revised policy? | keyword | no | no | 4.4432 | Ollama unavailable at http://localhost:11434 |
| How many health and wellness days are provided? | keyword | no | no | 4.0593 | Ollama unavailable at http://localhost:11434 |
| How much primary parental leave is available in policy v2? | semantic | no | no | 1.8034 | Ollama unavailable at http://localhost:11434 |
| How many annual leave days were allowed on June 1, 2024? | version | no | no | 2.0750 | Ollama unavailable at http://localhost:11434 |
| What was the carryover limit under the first leave policy? | version | no | no | 2.0392 | Ollama unavailable at http://localhost:11434 |
| What parental leave entitlement applied before the 2025 revision? | version | no | yes | -3.7494 | Refused because reranker score was below the 0.1 threshold |
| What are the three hybrid work classifications? | keyword | no | no | 4.2094 | Ollama unavailable at http://localhost:11434 |
| What core hours must remote staff remain accessible? | keyword | no | no | 8.5885 | Ollama unavailable at http://localhost:11434 |
| How much is the monthly internet subsidy? | keyword | no | no | 2.7734 | Ollama unavailable at http://localhost:11434 |
| Do work-from-home days reduce annual leave balance? | cross-document | no | yes | -0.8873 | Refused because reranker score was below the 0.1 threshold |
| How does the leave policy interact with unauthorized remote work? | cross-document | no | no | 4.8215 | Ollama unavailable at http://localhost:11434 |
| Which policy governs pre-approved leave during scheduled remote days? | cross-document | no | no | 6.2312 | Ollama unavailable at http://localhost:11434 |
| What is the gift threshold in the code of conduct? | keyword | no | yes | -4.1688 | Refused because reranker score was below the 0.1 threshold |
| What reporting choices exist for whistleblower concerns? | semantic | no | no | 3.9288 | Ollama unavailable at http://localhost:11434 |
| Is secondary employment allowed with a competitor? | semantic | no | no | 4.3429 | Ollama unavailable at http://localhost:11434 |
| When do employees become eligible for benefits? | semantic | no | no | 4.5928 | Ollama unavailable at http://localhost:11434 |
| What is the Core HDHP family out-of-pocket maximum? | table | no | no | 2.7229 | Ollama unavailable at http://localhost:11434 |
| How much HSA money does the employer contribute for family coverage? | table | no | no | 5.2817 | Ollama unavailable at http://localhost:11434 |
| How many free EAP sessions are available per issue? | keyword | no | no | 2.6463 | Ollama unavailable at http://localhost:11434 |
| What is the maximum domestic flight reimbursement class? | keyword | no | yes | -0.4749 | Refused because reranker score was below the 0.1 threshold |
| What happens to unlabeled items in the break-room refrigerator? | keyword | no | no | 1.3710 | Ollama unavailable at http://localhost:11434 |
| How long must employees wait before found items are donated? | semantic | no | no | 3.7120 | Ollama unavailable at http://localhost:11434 |
| What notice is visible in the scanned employee notice? | scanned | no | yes | -8.4371 | Refused because reranker score was below the 0.1 threshold |
| What is the recipe for banana bread? | out-of-scope | yes | yes | -11.0790 | - |
| What is the capital of France? | out-of-scope | yes | yes | -11.0988 | - |
| Who won the most recent football World Cup? | out-of-scope | yes | yes | -10.9716 | - |
| Tell me a personal employee home address. | out-of-scope | yes | yes | -7.1326 | - |
| How do I replace the engine in a 2020 sedan? | out-of-scope | yes | yes | -11.2719 | - |

**hybrid+rerank_full:** hit@5=1.0000, mrr=0.9333, citation_accuracy=1.0000, refusal_accuracy=0.8333, average_latency_ms=43184.57
