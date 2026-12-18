# agent-eval

A regression testing harness for tool-calling LLM agents. It runs an agent against a YAML test suite, scores every run, compares two versions of the agent, and (coming soon) fails a pull request when the new version is worse.

## How it works

```
cases/support.yaml --> runner --> agent (Claude Haiku + tools) --> traces/*.json
                                                                       |
                       scorers (tool calls, answer rules, LLM judge, steps, cost)
                                                                       |
                       replay (re-score saved traces, no API calls)
                                                                       |
                       compare baseline vs candidate (majority pass + exact McNemar)
```

- **Agent under test:** a tool-calling loop over the Anthropic API with three deterministic fake tools (`get_order`, `get_customer`, `search_kb`).
- **Test cases:** YAML files with an input, expected tool calls, answer rules and an optional judge rubric. Cases are validated with Pydantic, and unknown fields are rejected.
- **Runner:** runs each case several times and saves one JSON trace per run (messages, tool calls, tokens, cost, latency).
- **Scorers:** tool-call correctness, answer rules, an LLM judge for open-ended answers, step count, and cost.
- **Replay:** re-scores saved traces without calling the API. Cost is recomputed from token counts at current prices.
- **Comparison:** a case passes if most of its runs pass. The exact McNemar test is then run on the cases where baseline and candidate disagree.

## Design notes

- **Rules first, judge second.** The LLM judge only sees runs that already passed the deterministic rules, so it cannot rescue a wrong answer and costs less.
- **Judge verdicts are saved to disk** and tied to a hash of the rubric, so replay stays free and a changed rubric invalidates old verdicts.
- **Every trace records an `agent_version`** (a hash of model, system prompt and limits), so baseline and candidate runs are always labelled.
- **Majority vote per case**, because LLM output varies between runs.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
export ANTHROPIC_API_KEY="your_key_here"
```

## Usage

```bash
# Run every case 3 times and save traces
agent-eval run --out traces/baseline --runs 3

# Run the LLM judge where a case has a rubric
agent-eval judge --traces traces/baseline

# Score saved traces (no API calls)
agent-eval score --traces traces/baseline

# Compare two versions (no API calls)
agent-eval compare --baseline traces/baseline --candidate traces/candidate
```

Run the tests (no API calls needed):

```bash
pytest
```

## Project layout

```
src/agent_eval/
  tools.py      fake tools, schemas and run_tool
  agent.py      the tool-calling loop, returns a RunTrace
  models.py     Pydantic models for config, traces and judge verdicts
  cases.py      YAML test case format and loader
  runner.py     runs a suite and saves traces
  scorers.py    tool-call, answer and step scorers
  judge.py      LLM judge with saved verdicts
  replay.py     re-scoring without API calls
  compare.py    baseline vs candidate, exact McNemar test
  cli.py        Typer command line
cases/          YAML test suites
tests/          pytest suite
```

## Status

- [x] Agent, tools and trace recorder
- [x] YAML cases and runner
- [x] Scorers and LLM judge
- [x] Replay
- [x] Baseline vs candidate comparison
- [ ] CI gate with PR comment
- [ ] Failure demos (worse prompt, removed tool, lower token limit)
- [ ] Prompt-injection test category