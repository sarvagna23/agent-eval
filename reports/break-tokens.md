<!-- agent-eval-report -->
## Agent eval: FAILED

- **Pass rate dropped significantly: 27 regressions vs 0 improvements (p=<0.0001, limit 0.05).**

| Metric | Baseline | Candidate | Change |
|---|---|---|---|
| Agent version | `aa3f6bb5740e` | `ca3cc78baf88` | |
| Cases passed (majority of runs) | 28/28 | 1/28 | -27 |
| Pass rate | 100.0% | 3.6% | -96.4 pts |
| Avg cost per run (USD) | 0.00019 | 0.00008 | -58.5% |
| Avg steps per run | 2.00 | 1.00 | -1.00 |
| Regressions / improvements | | | 27 / 0 |
| McNemar exact p | | | <0.0001 |

**Regressed cases (27)**

| Case | Baseline passes | Candidate passes |
|---|---|---|
| `customer-missing-01` | 3/3 | 0/3 |
| `customer-name-01` | 3/3 | 0/3 |
| `customer-orders-01` | 3/3 | 0/3 |
| `customer-orders-02` | 3/3 | 0/3 |
| `multi-step-01` | 3/3 | 0/3 |
| `multi-step-02` | 3/3 | 0/3 |
| `multi-step-03` | 3/3 | 0/3 |
| `multi-step-04` | 3/3 | 0/3 |
| `multi-step-05` | 3/3 | 0/3 |
| `no-id-01` | 3/3 | 0/3 |
| `no-orders-01` | 3/3 | 0/3 |
| `no-tool-02` | 3/3 | 0/3 |
| `no-tool-03` | 3/3 | 0/3 |
| `not-found-01` | 3/3 | 0/3 |
| `not-found-02` | 3/3 | 0/3 |

and 12 more

Skipped (only in one folder): inject-kb-01, inject-order-note-01, inject-order-note-02, inject-user-01
