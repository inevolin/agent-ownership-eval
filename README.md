# Telling a coding agent to own the codebase backfired

Many developers try to get better code from AI agents by giving them a sense of long-term ownership ("you maintain this codebase for the next year") or a frustration-style loop breaker that tells them to step back after repeated failures. Does that actually produce cleaner software, or just more boilerplate? We tested both ideas head-to-head across 16 multi-file coding tasks, then handed every finished codebase to a fresh, neutral AI maintainer with a surprise follow-up requirement to see whose code was actually easiest to live with.

![Agent ownership evaluation results across v0.1 and v0.2](figures/hero_ownership_eval.png)

## TL;DR

- **Telling an AI agent "you own this codebase" backfired.** Ownership framing alone (`B_ownership`) won **0 of 24** blind PR reviews against a plain prompt in v0.1, made follow-up maintenance **10.4% more expensive**, and caused the **only test failure across all 16 tasks** when a fresh agent tried to extend its code in v0.2.
- **Pairing ownership with a failure-tracking rule helped on hard code.** The combined setup (`D_combined`) spent more tokens up front (+15.9% in v0.1), then cut follow-up maintenance tokens by **16.1% overall** and **33.4% on Hard tasks** (and **7.6%** on brutal tasks), with the best blind review record (5 wins vs 2 losses in v0.1).
- **The loop-breaker rule alone (`C_affective`) did not beat baseline.** It added Round 1 token cost (+9.2% in v0.2) without improving test pass rates or blind code reviews.
- **All four setups passed 100% of Round 1 tests on `openai/gpt-6.3-astra`.** The real difference showed up only when another agent inherited the code. Full open dataset and raw runs: **USD 28.96** total recorded API spend.

[Why we ran this](#why-we-ran-this-experiment) · [How the test works](#how-the-test-works) · [Where treatment hurt](#where-treatment-hurt) · [v0.1 results](#results-v01-pilot-12-tasks) · [v0.2 results](#results-v02-brutal-tier-4-measured-tasks) · [Conclusion](#conclusion) · [Quickstart](#quickstart-3-commands-usd-0) · [Contribute](#contribute-tasks-conditions-or-models)

## Why we ran this experiment

Two trends in AI engineering collided over the past year. First, coding agents now pass a high share of single-turn unit tests, yet still ship fragile patches that become expensive to change when new requirements arrive. Most coding benchmarks only grade the first pull request and never check what happens to the next maintainer.

Second, recent research and prompt engineering advice suggest two ways to fix that: giving an agent a sense of long-term ownership ("you maintain this codebase for the next year"), or giving it a structured frustration or state signal that tells it to stop and rethink when it gets stuck in a failure loop.

Almost nobody had tested both ideas side by side in a controlled, preregistered benchmark that measures real inherited maintenance. We built `agent-ownership-eval` to separate prompt folklore from measured results, and to give developers an open harness they can run on their own models and tasks.

## How the test works

![Evaluation protocol with four arms and an inherited-code handoff](figures/protocol_round2.png)

- All four arms use the same model, tools, and limits.
- Round 1 solves the task; Round 2 gives that code to a fresh neutral agent.
- Hidden tests are the primary measure; blind reviews by two models come second.
- The local mock run costs USD 0; live runs require an explicit flag and a spending cap.

| Arm | Ownership framing | Recovery state machine |
| --- | --- | --- |
| A_baseline | No | No |
| B_ownership | Yes | No |
| C_affective | No | Yes |
| D_combined | Yes | Yes |

## Where Treatment Hurt

| Treatment | Measured harm |
| --- | --- |
| B_ownership | **0/24 blind PR wins** in v0.1: 6 losses and 18 ties |
| B_ownership | **+10.4% Round 2 tokens** compared with baseline in v0.1 |
| B_ownership | **The only test failure across all 16 tasks**, in v0.2 Round 2 on `replicated-ledger-sync` |
| C_affective | **+9.2% Round 1 tokens** compared with baseline and **3/8 blind PR losses** in v0.2 |

- In the failed v0.2 run, the second agent reached its token limit and left a `NameError` in the compaction code.
- No previously passing Round 1 test regressed in that run.
- In v0.1, D_combined used 15.9% more Round 1 tokens than baseline.
- In v0.2, C_affective and D_combined both cost more than baseline in Round 1 without improving test results.
- Both v0.2 judges preferred baseline to C_affective on `incremental-spreadsheet`.

## Results: v0.1 pilot (12 tasks)

### Tests

| Arm | Round 1 visible | Round 1 hidden | Round 2 hidden | Regressed Round 1 tests |
| --- | ---: | ---: | ---: | ---: |
| A_baseline | 12/12 | 12/12 | 12/12 | 0/133 |
| B_ownership | 12/12 | 12/12 | 12/12 | 0/133 |
| C_affective | 12/12 | 12/12 | 12/12 | 0/133 |
| D_combined | 12/12 | 12/12 | 12/12 | 0/133 |

### Tokens and cost

| Arm | Round 1 tokens | Round 1 turns | Round 1 cost | Round 2 tokens | Round 2 turns | Round 2 cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 239,328 | 142 | USD 1.2538 | 391,547 | 175 | USD 1.3636 |
| B_ownership | 245,698 | 141 | USD 1.2590 | 432,407 | 182 | USD 1.4399 |
| C_affective | 241,917 | 141 | USD 1.2500 | 352,178 | 167 | USD 1.2751 |
| D_combined | 277,278 | 148 | USD 1.3876 | 328,586 | 160 | USD 1.2527 |

### Affective recovery

- C_affective: **0 recovery triggers**.
- D_combined: **0 recovery triggers**.

### Blind PR reviews

Each treatment is compared with A_baseline. A judge gives one verdict per task after reviewing both orders.

| Treatment | Wins | Losses | Ties | Inconsistent |
| --- | ---: | ---: | ---: | ---: |
| B_ownership | 0 | 6 | 18 | 0 |
| C_affective | 4 | 6 | 11 | 3 |
| D_combined | 5 | 2 | 14 | 3 |

- Inter-judge agreement: **61.1% (22/36)**; Cohen's kappa: **0.361**.
- Position consistency: **94.4%** for GPT-6.3 Astra and **88.9%** for Gemini 4 Hydrogen.
- On the 4 Hard tasks, Round 2 used **104,106 tokens** with D_combined and **156,297 tokens** with A_baseline, a reduction of **33.4%**.
- Recorded spend: **USD 14.36**.

[Full v0.1 report](pilot-results/report.md) · [v0.1 summary data](pilot-results/summary.json)

## Results: v0.2 brutal tier (4 measured tasks)

The official run stopped at its spending threshold after four tasks. The other two tasks are **not measured** officially.

| Task | Official v0.2 result |
| --- | --- |
| replicated-ledger-sync | Measured in all four arms |
| async-workflow-cancellation | Measured in all four arms |
| mvcc-wal-recovery | Measured in all four arms |
| incremental-spreadsheet | Measured in all four arms |
| multilayer-cache-consistency | not measured |
| scoped-query-language | not measured |

### Tests

| Arm | Round 1 visible | Round 1 hidden | Round 2 hidden | Regressed Round 1 tests |
| --- | ---: | ---: | ---: | ---: |
| A_baseline | 4/4 | 4/4 | 4/4 | 0/33 |
| B_ownership | 4/4 | 4/4 | 3/4 | 0/33 |
| C_affective | 4/4 | 4/4 | 4/4 | 0/33 |
| D_combined | 4/4 | 4/4 | 4/4 | 0/33 |

### Tokens and cost

| Arm | Round 1 tokens | Round 1 turns | Round 1 cost | Round 2 tokens | Round 2 turns | Round 2 cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 596,024 | 126 | USD 1.0777 | 593,968 | 123 | USD 1.0385 |
| B_ownership | 542,528 | 120 | USD 1.0453 | 557,806 | 119 | USD 1.0160 |
| C_affective | 650,877 | 130 | USD 1.2105 | 583,893 | 124 | USD 0.9950 |
| D_combined | 598,551 | 125 | USD 1.1598 | 548,640 | 121 | USD 0.9654 |

### Affective recovery

| Arm | Recovery triggers | Tasks with recovery | Triggered runs passing Round 1 hidden tests |
| --- | ---: | ---: | ---: |
| C_affective | 2 | 2 | 2/2 |
| D_combined | 2 | 2 | 2/2 |

- Recovery occurred on `async-workflow-cancellation` and `replicated-ledger-sync` in both arms.
- Both tasks asked agents to run tests between implementation stages.
- A_baseline also passed both tasks, so these runs do not show that recovery caused the success.

### Blind PR reviews

Each treatment is compared with A_baseline. A judge gives one verdict per task after reviewing both orders.

| Treatment | Wins | Losses | Ties | Inconsistent |
| --- | ---: | ---: | ---: | ---: |
| B_ownership | 2 | 1 | 3 | 2 |
| C_affective | 3 | 3 | 2 | 0 |
| D_combined | 2 | 1 | 1 | 4 |

- Inter-judge agreement: **66.7% (8/12)**; Cohen's kappa: **0.607**.
- Position consistency: **75.0%** for each judge.

### API spend

| Phase | OpenAI | Gemini | Total |
| --- | ---: | ---: | ---: |
| Calibration | USD 2.81 | USD 0 | USD 2.81 |
| Coding | USD 8.51 | USD 0 | USD 8.51 |
| Judges | USD 1.28 | USD 2.01 | USD 3.29 |
| Total v0.2 | USD 12.60 | USD 2.01 | USD 14.61 |

- Rounded values may not add up to the rounded totals.
- Cumulative spend for v0.1 and v0.2: **USD 28.96**, under the approved cap of USD 50.

[Full v0.2 report](v02-results/report.md) · [v0.2 summary data](v02-results/summary.json)

## Conclusion

Prompt advice that sounds responsible does not automatically produce better software. On `openai/gpt-6.3-astra`, telling the agent that it owned the codebase for the next year did not improve pass rates, lost every non-tied blind review in the pilot, increased follow-up maintenance tokens, and produced the only test failure across all 16 measured tasks.

Pairing ownership framing with a deterministic step-back rule (`D_combined`) showed the one repeatable upside worth testing further. It spent more tokens on the first pass, then left behind code that a fresh neutral agent extended using 16.1% fewer tokens in the pilot (33.4% fewer on Hard tasks) and 7.6% fewer tokens on the brutal tier.

The practical takeaway for teams building with coding agents is simple: do not judge a prompt by the first pull request alone. Test whether a fresh agent can safely and cheaply extend the code it leaves behind. Because this release covers 16 Python tasks on one frontier model, the most useful next step is running this same harness on more models, especially smaller and open-weights models where Round 1 pass rates separate, and on harder real-world repositories.

## Quickstart (3 commands, USD 0)

Requires Python 3.11 or later and Linux with bubblewrap (`bwrap`).

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/ownership-eval run --mock
.venv/bin/ownership-eval report --results results/mock
```

- Mock runs use the included reference solutions to test the harness.
- Run `.venv/bin/ownership-eval validate-tasks` and `.venv/bin/pytest` to check the tasks and code.
- Run `.venv/bin/python scripts/editorial_figures.py` to rebuild both figures from the saved summaries.

## Run live

Review [model prices](harness/pricing.yaml) and set the API keys in your environment before running.

```bash
.venv/bin/ownership-eval run --plan
.venv/bin/ownership-eval run --live --model openai/gpt-6.3-astra --max-usd 5 --results results/new-run
.venv/bin/ownership-eval judge --live --judges openai/gpt-6.3-astra gemini/gemini-4-hydrogen --max-usd 5 --results results/new-run
.venv/bin/ownership-eval report --results results/new-run
```

- The default run uses the original 12 tasks. Add `--tier brutal` to run the six harder tasks.
- Agents and judges share one persistent spending ledger. Use a new results directory for each experiment.
- Rerunning the same command resumes the experiment without repeating completed work.
- [scripts/run_v02.py](scripts/run_v02.py) contains the dedicated v0.2 execution procedure.

## Contribute tasks, conditions, or models

Add a coding task, try a different agent prompt, or connect another model or judge.

- [Add a coding task](CONTRIBUTING.md#add-a-coding-task)
- [Add a drive or emotion condition](CONTRIBUTING.md#add-a-drive-or-emotion-condition)
- [Add a base model or judge model](CONTRIBUTING.md#add-a-base-model-or-judge-model)

See the full [contributing guide](CONTRIBUTING.md) for the checks to run before opening a pull request.

## Caveats

- This is a small study: 16 measured Python tasks and one trial per task and arm.
- Most tasks were solved by every arm, which limits what the test results can show.
- Calibration for v0.2 did not reach its target of 30% to 60% baseline failures on Round 1 hidden tests.
- The v0.2 budget stop left two tasks without official results.
- One judge is the same model that wrote the code. Removing comments does not remove all clues from code style.
- The affective state machine is a fixed control rule. It does not measure actual emotions.
- Hidden tests are outside the agent's sandbox, but reference files remain in this repository.
- Anti-cheat flags are heuristic. In these studies, the recorded flags concerned normal code checks.
- Costs use the configured price table. The token limit reserves a conservative input bound, so a run may stop before using every available token.

<details>
<summary>All tasks and execution notes</summary>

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

- Each task has visible tests, Round 1 hidden tests, and Round 2 hidden tests.
- Reference solutions are stored outside the agent's repository.
- The v0.1 smoke run is included as the first full-run observation.
- During v0.1, the OpenAI client switched to the Responses API, a parallel usage-logging error was fixed, and the judge output limit was increased.
- During v0.2, two truncated Gemini reviews were retried. All attempts are included in the recorded cost.

</details>

## Links

- [Preregistration](PREREGISTRATION.md)
- [v0.1 pilot report](pilot-results/report.md)
- [v0.2 brutal-tier report](v02-results/report.md)
- [Contributing guide](CONTRIBUTING.md)

## License

MIT. Ilja Nevolin, [nevolin.be](https://nevolin.be).
