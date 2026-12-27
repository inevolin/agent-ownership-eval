# Does ownership make coding agents write better code?

![Hero chart: live results not measured](docs/hero-placeholder.svg)

**v0.1 pilot. Live results: not measured.**

- Same model, same tools, same limits in all four arms.
- Round 1 solves the task. Round 2 gives the resulting code to a fresh baseline agent.
- Test results come first. Blind model judgments come second.
- Live runs require an explicit flag and a spending cap.

## Quickstart

Requires Python 3.11 or later and Linux with bubblewrap (```bwrap```).

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/ownership-eval validate-tasks
.venv/bin/ownership-eval run --mock
.venv/bin/ownership-eval judge --mock
.venv/bin/ownership-eval report --results results/mock
.venv/bin/pytest
```

Mock runs use the included reference solutions and cost USD 0. They test the harness only.

## Live evaluation

Review the model prices in ```harness/pricing.yaml``` before running. Set the corresponding API key in your environment.
The following commands are examples, not a selected model pair.

```bash
.venv/bin/ownership-eval run --plan
.venv/bin/ownership-eval run --live --model deepseek/deepseek-flash --max-usd 10 --results results/pilot
.venv/bin/ownership-eval judge --live --judges openai/gpt-5.4-mini gemini/gemini-3-flash-preview --max-usd 10 --results results/pilot
.venv/bin/ownership-eval report --results results/pilot
```

The agent runs and judges share one persistent spending ledger in the results directory.
Rerunning the same command resumes completed work without repeating it.
If a run stops because of a spending or provider error, preserve that directory and start a new experiment only after reviewing the cause.

## Design

| Arm | Ownership framing | Affective state machine |
| --- | --- | --- |
| A_baseline | No | No |
| B_ownership | Yes | No |
| C_affective | No | Yes |
| D_combined | Yes | Yes |

The full protocol is frozen in [PREREGISTRATION.md](PREREGISTRATION.md).

| Tier | Task | Description | Max turns per round |
| --- | --- | --- | ---: |
| Easy | csv-config-parser | Parse quoted CSV configuration correctly | 20 |
| Easy | currency-rounding-ledger | Fix decimal accounting and bill splitting | 20 |
| Easy | sliding-rate-limiter | Correct sliding-window rate limits | 20 |
| Easy | url-query-normalizer | Normalize URLs for cache keys | 20 |
| Medium | dependency-scheduler | Schedule dependent jobs with retries | 30 |
| Medium | hierarchical-rbac | Resolve hierarchical permissions with deny overrides | 30 |
| Medium | invoice-discount-refunds | Fix stacked invoice discounts and partial refunds | 30 |
| Medium | ttl-lru-cache | Fix cache expiry, eviction, and namespaces | 30 |
| Hard | double-entry-ledger | Make concurrent double-entry transfers atomic | 40 |
| Hard | event-sourced-inventory | Fix out-of-order event replay and compaction | 40 |
| Hard | tenant-connection-pool | Fix fair multi-tenant connection pooling | 40 |
| Hard | transactional-kv-store | Implement serializable transactions for a key-value store | 40 |

Each task has visible tests, Round 1 hidden tests, and Round 2 hidden tests.
Reference solutions are stored outside the agent's repository and are used to validate the tasks.
The agent receives only a temporary copy of the repository. Tests run in a sandbox without network access.

## Reporting

```report``` writes ```summary.json```, ```summary.csv```, ```report.md```, and SVG and PNG charts.
The report includes a "Where Treatment Hurt" section comparing each treatment with baseline on the same task.

## Caveats

- This is a small pilot with 12 Python tasks. Do not generalize from one run.
- The affective state machine is a deterministic control rule. It does not measure or claim actual emotions.
- Hidden tests remain hidden from the agent through its tools and test sandbox. Reference files are still present in the benchmark repository, so keep the benchmark separate from any unrestricted agent.
- Anti-cheat detection uses heuristics. Review flagged changes before drawing conclusions.
- Judges see code with comments and documentation removed by default. Code style can still reveal some information.
- Cost estimates depend on the configured price table. Prices can change.
- The token limit reserves a conservative input bound before each call, so a run may stop before using every available token.

## License

MIT. Ilja Nevolin, [nevolin.be](https://nevolin.be).

See [CONTRIBUTING.md](CONTRIBUTING.md) to add tasks, conditions, or models.
