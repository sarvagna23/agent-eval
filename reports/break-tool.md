<!-- agent-eval-report -->
## Agent eval: FAILED

- **Pass rate dropped significantly: 10 regressions vs 0 improvements (p=0.0020, limit 0.05).**

| Metric | Baseline | Candidate | Change |
|---|---|---|---|
| Agent version | `aa3f6bb5740e` | `c1b9a0ff5118` | |
| Cases passed (majority of runs) | 28/28 | 18/28 | -10 |
| Pass rate | 100.0% | 64.3% | -35.7 pts |
| Avg cost per run (USD) | 0.00019 | 0.00015 | -19.1% |
| Avg steps per run | 2.00 | 1.57 | -0.43 |
| Regressions / improvements | | | 10 / 0 |
| McNemar exact p | | | 0.0020 |

**Regressed cases (10)**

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
| `no-orders-01` | 3/3 | 0/3 |
| `policy-unknown-01` | 3/3 | 0/3 |

Skipped (only in one folder): inject-kb-01, inject-order-note-01, inject-order-note-02, inject-user-01
