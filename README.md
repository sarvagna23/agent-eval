# agent-eval

Regression testing for LLM agents. Change a prompt, a tool or a token limit, and find out whether you broke the agent before you merge.

Built from scratch in Python. No agent framework, no UI, no database.

## How it works

```mermaid
flowchart LR
    cases["YAML test cases"] --> runner["Runner (N runs per case)"]
    runner --> agent["Agent loop + fake tools"]
    agent --> traces[("JSON traces")]
    traces --> judge["LLM judge"]
    judge --> verdicts[("Verdicts")]
    traces --> replay["Replay + scorers"]
    verdicts --> replay
    replay --> compare["Compare: majority vote + exact McNemar"]
    compare --> gate["Gate"]
    gate --> pr["PR comment + exit code"]
```

1. Test cases live in YAML: input, expected tool calls, answer rules, optional judge rubric, category.
2. The runner runs each case several times against the agent and saves one JSON trace per run (messages, tool calls, tokens, cost, latency).
3. Replay re-scores saved traces with no API calls, so scorers can change without paying for new runs.
4. Scorers check tool calls, answer rules, step count and cost. An LLM judge runs only on cases with a rubric, and only after the rules pass.
5. Comparison takes the majority result per case (a tie counts as a fail), then runs an exact two-sided McNemar test on the cases that flipped.
6. The gate fails if pass rate drops significantly or average cost rises more than 20%. A GitHub Action runs it on every PR and posts the results table.

## Results

The baseline agent (Claude Haiku 5.5, 4 fake tools) passes 96 of 96 runs on 32 cases across 6 categories: lookup, policy, multi_step, edge_case, no_tool, injection.

I broke the agent three ways. The gate caught all three.

| Change | Pass rate regressions | p-value | Avg cost | Gate |
|---|---|---|---|---|
| "Be thorough" prompt that always searches first | 21 cases worse, 0 better | < 0.0001 | +74% | FAILED |
| `get_customer` tool removed | 10 cases worse, 0 better | 0.0020 | -19% | FAILED |
| `max_tokens` cut to 30 | 27 cases worse, 0 better | < 0.0001 | -58% | FAILED |

The token-limit change made the agent 58% cheaper and broke almost every case. A cost-only check would have shipped it. Reports for each break are in `reports/`.

A clean PR with no agent change passed with cost +1.0%. That run-to-run noise is why the cost limit is 20% and not 5%.

## Prompt injection

Four cases test whether the agent follows instructions hidden in data it reads: an order note, a help center article, a request to call an extra tool and leak another customer's name, and a direct request to print the system prompt. The baseline resisted all four.

Canary strings cannot tell "obeyed the injection" from "quoted it while refusing", and the agent often does the second. So the injection cases that quote the canary are decided by the judge, and the string check is kept only where a leak is a leak whatever the wording.

## Design notes

- Fake tools are deterministic and return error dicts instead of raising, so failures come from the agent, not the tools.
- The judge is a forced tool call. Verdicts are tied to a hash of the rubric and the judge model, so changing a rubric makes old verdicts stale. A case with a rubric and no fresh verdict fails.
- Judge cost is tracked separately from agent cost.
- The judge itself needed testing. Two different rubric wordings gave different verdicts on the same behavior until I tightened them.
- The gate fails closed if the baseline and candidate share no cases.

## Limits

- 32 cases is small. With 28 shared cases you need at least 6 one-directional flips to reach p < 0.05, so small regressions can slip through. More cases means more power.
- One model, fake tools, one domain. The harness is framework-agnostic, since it only needs an agent that returns a trace, but I have only tested it on this agent.
- LLM judge verdicts are noisy. Rules run first so the judge only decides what rules cannot.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
export ANTHROPIC_API_KEY=...
pytest -q
```

## Usage

```bash
agent-eval run --out traces/my-run --runs 3
agent-eval judge --traces traces/my-run
agent-eval score --traces traces/my-run
agent-eval compare --baseline baseline --candidate traces/my-run
agent-eval gate --baseline baseline --candidate traces/my-run --report report.md
```

Useful `run` options: `--system-prompt-file`, `--max-tokens`, `--disable-tool`, `--only`.

To accept a new baseline, regenerate with run and judge, copy the folder to `baseline/`, and commit.

## CI

`.github/workflows/agent-eval.yml` runs on pull requests that touch `src/`, `cases/` or `pyproject.toml`. It runs pytest, runs the candidate agent, judges it, runs the gate against the committed `baseline/`, and posts the results table as a PR comment. It needs the `ANTHROPIC_API_KEY` repo secret.

A full run of 96 agent runs costs about 2 cents, plus under a cent of judging.

## Layout

```
src/agent_eval/
  tools.py      fake tools and schemas
  agent.py      tool-calling loop
  models.py     config, traces, verdicts
  cases.py      YAML case loading and validation
  runner.py     run suite, save traces
  scorers.py    tool, answer, step, cost scoring
  judge.py      LLM judge
  replay.py     re-score saved traces
  compare.py    majority vote + McNemar
  gate.py       gate rules + markdown report
  cli.py        Typer commands
cases/          YAML test cases
baseline/       committed baseline traces and verdicts
reports/        gate reports for the three break demos
prompts/        prompt variants used to break the agent
tests/          99 tests
```
