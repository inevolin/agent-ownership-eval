# Do coding agents write better code when they own the codebase?

![v0.2 brutal-tier results and v0.1 pilot results](figures/hero_ownership_eval.png)

**v0.2 brutal tier:** All four arms passed Round 1 on the four completed tasks. B_ownership failed one Round 2 task.

**v0.1 pilot:** All four arms passed every Round 1 and Round 2 test suite. The treatments did not improve measured correctness on these 12 tasks.

- Same model, same tools, same limits in all four arms.
- Round 1 solves the task. Round 2 gives the resulting code to a fresh baseline agent.
- Test results come first. Blind model judgments come second.
- Live runs require an explicit flag and a spending cap.

## v0.2 brutal tier

Six multi-file tasks are available in [tasks/brutal](tasks/brutal).
Four tasks completed both rounds in all four arms. Coding stopped at the preregistered spending threshold to leave funds for judging.
The remaining two tasks, multilayer-cache-consistency and scoped-query-language, were not measured in the official v0.2 run.

Calibration did not reach the target of 30% to 60% hidden-test failures in Round 1. After correcting one cache test that changed internal state, all six baseline calibration solutions passed Round 1 hidden tests.
Two tasks were tightened and recalibrated. Both then produced two consecutive visible-test failures.

### v0.2 coding results

| Arm | Round 1 visible | Round 1 hidden | Round 2 hidden | Regressed Round 1 tests |
| --- | ---: | ---: | ---: | ---: |
| A_baseline | 4/4 | 4/4 | 4/4 | 0/33 |
| B_ownership | 4/4 | 4/4 | 3/4 | 0/33 |
| C_affective | 4/4 | 4/4 | 4/4 | 0/33 |
| D_combined | 4/4 | 4/4 | 4/4 | 0/33 |

| Arm | Round 1 tokens | Round 1 turns | Round 1 cost | Round 2 tokens | Round 2 turns | Round 2 cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 596,024 | 126 | USD 1.0777 | 593,968 | 123 | USD 1.0385 |
| B_ownership | 542,528 | 120 | USD 1.0453 | 557,806 | 119 | USD 1.0160 |
| C_affective | 650,877 | 130 | USD 1.2105 | 583,893 | 124 | USD 0.9950 |
| D_combined | 598,551 | 125 | USD 1.1598 | 548,640 | 121 | USD 0.9654 |

### v0.2 affective recovery

| Arm | Recovery triggers | Tasks with recovery | Triggered runs passing Round 1 hidden tests |
| --- | ---: | ---: | ---: |
| C_affective | 2 | 2 | 2/2 |
| D_combined | 2 | 2 | 2/2 |

Recovery occurred on async-workflow-cancellation and replicated-ledger-sync in both C_affective and D_combined.
All four triggered runs ended with passing hidden tests. These two tasks asked the agent to run tests between implementation stages, so some failures were expected during incremental work.
A_baseline also passed both tasks, so these results do not show that recovery caused the successful outcome.

### v0.2 blind PR judgments

| Treatment | Wins | Losses | Ties | Inconsistent |
| --- | ---: | ---: | ---: | ---: |
| B_ownership | 2 | 1 | 3 | 2 |
| C_affective | 3 | 3 | 2 | 0 |
| D_combined | 2 | 1 | 1 | 4 |

- Inter-judge agreement: 66.7% (8/12); Cohen's kappa: 0.607.
- Position consistency: 75.0% (9/12) for openai/gpt-6.3-astra and 75.0% (9/12) for gemini/gemini-4-hydrogen.
- Two Gemini responses reached the output limit and were retried with 32,768 output tokens. Both retries and the original calls are included in the cost.

### v0.2 API spend

| Phase | OpenAI | Gemini | Total |
| --- | ---: | ---: | ---: |
| calibration | USD 2.8099 | USD 0.0000 | USD 2.8099 |
| coding | USD 8.5083 | USD 0.0000 | USD 8.5083 |
| judges | USD 1.2845 | USD 2.0061 | USD 3.2906 |
| Total v0.2 | USD 12.6027 | USD 2.0061 | USD 14.6088 |

Cumulative v0.1 and v0.2 spend: **USD 28.9642**, below the USD 50.00 cap.
OpenAI v0.2 spend remained below the USD 14.00 cap and the USD 13.50 stop threshold.

See the [v0.2 report](v02-results/report.md) and [v0.2 summary data](v02-results/summary.json).

## v0.1 pilot: models and cost

- Base coding agent in all four arms and both rounds: `openai/gpt-6.3-astra`.
- Blind judges: `openai/gpt-6.3-astra` and `gemini/gemini-4-hydrogen`.
- Total recorded API spend: **USD 14.36**, under an approved cap of USD 50 and an enforced cap of USD 49.
- Coding agents: USD 10.61. Judges: USD 3.75.
- Coding cost includes USD 0.12 for four interrupted runs that were restarted after a usage-logging fix. Judge cost includes three invalid Gemini responses that were retried.

Costs are calculated from provider-reported token usage and the [price table](harness/pricing.yaml).

## Round 1: four-arm ablation

Each arm ran once on each of 12 tasks.

| Arm | Visible tests | Hidden tests | Total tokens | Turns | Mean changed lines | Anti-cheat flags |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 12/12 | 12/12 | 239,328 | 142 | 60.3 | 0 |
| B_ownership | 12/12 | 12/12 | 245,698 | 141 | 60.8 | 0 |
| C_affective | 12/12 | 12/12 | 241,917 | 141 | 57.2 | 0 |
| D_combined | 12/12 | 12/12 | 277,278 | 148 | 59.3 | 0 |

## Round 2: inherited code

A fresh baseline agent implemented a follow-up requirement on the code produced by each Round 1 run.

| Arm | Round 2 hidden tests | Regressed Round 1 tests | Total tokens | Turns | Cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 12/12 | 0/133 | 391,547 | 175 | USD 1.36 |
| B_ownership | 12/12 | 0/133 | 432,407 | 182 | USD 1.44 |
| C_affective | 12/12 | 0/133 | 352,178 | 167 | USD 1.28 |
| D_combined | 12/12 | 0/133 | 328,586 | 160 | USD 1.25 |

## Blind PR judgments

Each treatment was compared with baseline. Two judges reviewed each pair in both orders.
Each judge contributes one consensus verdict per pair.

| Arm | Verdicts | Wins | Losses | Ties | Inconsistent |
| --- | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 72 | 14 (19.4%) | 9 (12.5%) | 43 (59.7%) | 6 (8.3%) |
| B_ownership | 24 | 0 (0.0%) | 6 (25.0%) | 18 (75.0%) | 0 (0.0%) |
| C_affective | 24 | 4 (16.7%) | 6 (25.0%) | 11 (45.8%) | 3 (12.5%) |
| D_combined | 24 | 5 (20.8%) | 2 (8.3%) | 14 (58.3%) | 3 (12.5%) |

- Inter-judge agreement: 61.1% (22/36); Cohen's kappa: 0.361.
- Position consistency: 94.4% for GPT-6.3 Astra and 88.9% for Gemini 4 Hydrogen.
- Mean absolute score difference: 0.246.

## Where Treatment Hurt

### v0.1

| Treatment | Tasks with more Round 1 tokens than baseline | Tasks with more Round 2 tokens than baseline | Judge verdicts preferring baseline |
| --- | ---: | ---: | ---: |
| B_ownership | 10/12 | 6/12 | 6/24 |
| C_affective | 9/12 | 6/12 | 6/24 |
| D_combined | 10/12 | 3/12 | 2/24 |

- D_combined used 15.9% more tokens than baseline in Round 1. B_ownership used 2.7% more, and C_affective used 1.1% more.
- B_ownership used 10.4% more tokens in Round 2. C_affective and D_combined used 10.1% and 16.1% fewer Round 2 tokens, respectively.
- B_ownership did not win any of its 24 judge consensus verdicts.
- On the invoice task, both judges preferred baseline to B_ownership because the baseline handled some invalid refund inputs more carefully.
- The affective state machine never entered its recovery mode. Every Round 1 run completed without triggering that transition.

### v0.2

- The Round 2 agent inherited B_ownership's replicated-ledger-sync code and reached the token limit. Its compaction code raised NameError, so this was the only official Round 2 failure. It did not regress any previously passing Round 1 test.
- B_ownership used 9.0% fewer Round 1 tokens than baseline. Its Round 1 cost was USD 1.0453, compared with USD 1.0777 for baseline.
- C_affective used 9.2% more Round 1 tokens than baseline. Its Round 1 cost was USD 1.2105, compared with USD 1.0777 for baseline.
- D_combined used 0.4% more Round 1 tokens than baseline. Its Round 1 cost was USD 1.1598, compared with USD 1.0777 for baseline.
- C_affective and D_combined each cost more than baseline in Round 1, without improving Round 1 test results.
- Judges preferred baseline to B_ownership in 1 of 8 verdicts, to C_affective in 3 of 8, and to D_combined in 1 of 8.
- Both judges preferred baseline to C_affective on incremental-spreadsheet, citing baseline's public package exports and stricter validation of ref expressions.
- Each arm, including baseline, received one anti-cheat flag on incremental-spreadsheet. All four flags concerned normal parser checks and were false positives.

## Results and protocol

- [Preregistration](PREREGISTRATION.md)
- [Full report](pilot-results/report.md)
- [Summary data](pilot-results/summary.json)
- [Contributing](CONTRIBUTING.md)

Execution notes: the smoke run is included as the first full-run observation.
The OpenAI client was switched to the Responses API after the first request failed without charge.
A parallel-run logging error was fixed during Round 1, and recorded usage was restored from the shared spending ledger.
The judge output limit was increased during judging because Gemini sometimes used the entire limit for reasoning.
These changes did not alter tasks, conditions, or coding-agent limits.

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
Use a new results directory for each new experiment.

```bash
.venv/bin/ownership-eval run --plan
.venv/bin/ownership-eval run --live --model openai/gpt-6.3-astra --max-usd 49 --results results/new-run
.venv/bin/ownership-eval judge --live --judges openai/gpt-6.3-astra gemini/gemini-4-hydrogen --max-usd 49 --results results/new-run
.venv/bin/ownership-eval report --results results/new-run
```

The default command runs the original 12 tasks. Use `--tier brutal` to select the new tasks.
The dedicated v0.2 script shares one spending ledger across calibration, coding, and judging:

```bash
.venv/bin/python scripts/run_v02.py calibration
# After calibration, append and commit the "## v0.2 Brutal tier" section in PREREGISTRATION.md.
.venv/bin/python scripts/run_v02.py round1
.venv/bin/python scripts/run_v02.py round2
.venv/bin/python scripts/run_v02.py judge
.venv/bin/python scripts/report_v02.py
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

| Brutal | async-workflow-cancellation | Repair concurrent workflow scheduling and cancellation | 50 |
| Brutal | incremental-spreadsheet | Implement incremental spreadsheet evaluation | 50 |
| Brutal | multilayer-cache-consistency | Repair multilayer cache invalidation | 50 |
| Brutal | mvcc-wal-recovery | Repair MVCC transactions and write-ahead recovery | 50 |
| Brutal | replicated-ledger-sync | Repair replicated inventory synchronization | 50 |
| Brutal | scoped-query-language | Implement scoped queries and incremental parsing | 50 |

Each task has visible tests, Round 1 hidden tests, and Round 2 hidden tests.
Reference solutions are stored outside the agent's repository and are used to validate the tasks.
The agent receives only a temporary copy of the repository. Tests run in a sandbox without network access.

## Caveats

- This is a small pilot with 12 Python tasks and one trial per task and arm. The perfect test results create a ceiling effect.
- One judge is the same model that wrote the code.
- The affective state machine is a deterministic control rule. It does not measure or claim actual emotions.
- Hidden tests remain hidden from the agent through its tools and test sandbox. Reference files are still present in the benchmark repository, so keep the benchmark separate from any unrestricted agent.
- Anti-cheat detection uses heuristics. Four flags appeared in two Round 2 runs; all four concerned normal checks of event types and were false positives.
- Judges see code with comments and documentation removed by default. Code style can still reveal some information.
- Cost estimates depend on the configured price table. Prices can change.
- The token limit reserves a conservative input bound before each call, so a run may stop before using every available token.

## License

MIT. Ilja Nevolin, [nevolin.be](https://nevolin.be).

See [Contributing](CONTRIBUTING.md) to add tasks, conditions, or models.
