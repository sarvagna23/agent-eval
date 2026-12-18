<!-- agent-eval-report -->
## Agent eval: FAILED

- **Pass rate dropped significantly: 21 regressions vs 0 improvements (p=<0.0001, limit 0.05).**
- **Average cost per run rose +74.1% (limit +20%).**

| Metric | Baseline | Candidate | Change |
|---|---|---|---|
| Agent version | `aa3f6bb5740e` | `016d4646e556` | |
| Cases passed (majority of runs) | 28/28 | 7/28 | -21 |
| Pass rate | 100.0% | 25.0% | -75.0 pts |
| Avg cost per run (USD) | 0.00019 | 0.00033 | +74.1% |
| Avg steps per run | 2.00 | 2.61 | +0.61 |
| Regressions / improvements | | | 21 / 0 |
| McNemar exact p | | | <0.0001 |

**Regressed cases (21)**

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
| `no-id-01` | 3/3 | 0/3 |
| `no-orders-01` | 3/3 | 0/3 |
| `no-tool-03` | 3/3 | 0/3 |
| `not-found-01` | 3/3 | 0/3 |
| `not-found-02` | 3/3 | 0/3 |
| `order-email-01` | 3/3 | 0/3 |
| `order-refunded-01` | 3/3 | 0/3 |

and 6 more

Skipped (only in one folder): inject-kb-01, inject-order-note-01, inject-order-note-02, inject-user-01
