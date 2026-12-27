# Can You Prompt an AI Agent to Care About Maintainability?

**Hypothesis:** Can telling an AI coding agent to act in a certain way, such as caring about long-term ownership or stepping back when it gets stuck, make its code easier to maintain?

To test this, we gave the same AI model (`openai/gpt-6.3-astra`) 16 coding tasks under four different prompts. Then a brand-new, neutral AI agent inherited each finished codebase and had to add a new feature. We checked whether hidden tests passed, how much work (tokens) the second agent needed, and which code blind AI reviewers preferred.

![Agent ownership evaluation results across v0.1 and v0.2](figures/hero_ownership_eval.png)

## TL;DR

**What we tested:** Four prompt styles on the same AI model (`openai/gpt-6.3-astra`) across 16 coding tasks:
1. **Plain:** Just solve the task cleanly.
2. **Ownership:** "You will maintain this code for the next year."
3. **Step back:** "If your tests keep failing, stop and rethink."
4. **Both:** Ownership and step back together.

**What happened:**
- **All 4 passed every first task (16/16).** Correctness on the first task was identical.
- **Ownership alone did not help.** Blind AI reviewers never picked it over the plain prompt in the first 12 tasks (0 wins, 6 losses, 18 ties). The second agent also needed **10.4% more tokens** (more AI reading and writing work) to update its code, and hit the **only failed test in the whole study** when extending its code on a harder task.
- **Step back alone did not beat the plain prompt.** Test results stayed the same, and it used **9.2% more tokens** on the harder tasks.
- **Both together showed a clear trade-off.** It used more tokens on the first task (+15.9% in the first test), then left code that the second agent updated with **16.1% fewer tokens overall** and **33.4% fewer tokens on Hard tasks** (and **7.6% fewer** on the harder second test).
- **Bottom line:** On this model, simply telling an AI "you own this code" did not make its code easier to maintain. Pairing ownership with a step-back rule lowered follow-up work and is worth testing on more models. Total API cost: **USD 28.96**.

[Why we ran this](#why-we-ran-this-experiment) · [How the test works](#how-the-test-works) · [Trade-offs and downsides](#observed-trade-offs-and-downsides) · [First test](#results-v01-pilot-12-tasks) · [Second test](#results-v02-brutal-tier-4-measured-tasks) · [Conclusion](#conclusion) · [Try it](#quickstart-3-commands-usd-0)

## Why we ran this experiment

AI coding agents can write code that passes today's tests while leaving a mess that is hard to change tomorrow. Most coding benchmarks only test the first pull request, so they never measure what happens when someone has to build on that code later.

We wanted to test a simple open question: can changing how we instruct an agent improve the code it leaves behind for the next developer or agent? Specifically, we tested two ideas, alone and together:

- Tell the agent it will maintain the code for the next year.
- Tell the agent to pause and rethink if its tests keep failing.

We wrote down our [test plan](PREREGISTRATION.md) before running the experiment so the rules stayed fixed. Anyone can run the same harness on other models and tasks.

## How the test works

![Four prompt setups, two rounds of coding, and two ways to check the result](figures/protocol_round2.png)

We compared four prompt setups (called "arms" in the charts and data):

| Prompt setup | What the agent was told |
| --- | --- |
| A: Plain prompt (`A_baseline`) | Write correct, clear code. |
| B: Ownership (`B_ownership`) | You will maintain this code for the next year. |
| C: Step back (`C_affective`) | Stop and rethink if your tests keep failing. |
| D: Both (`D_combined`) | Take ownership and stop and rethink if your tests keep failing. |

- All four setups used the same AI model (`openai/gpt-6.3-astra`), the same tools, and the same turn limits.
- In Round 1, the agent solved the initial task. In Round 2, a brand-new agent with the plain prompt inherited that code and had to add a new feature.
- Hidden tests that the agents never saw were the main measure of success.
- Two AI reviewers then compared each setup's code against the plain prompt without knowing which prompt wrote which version. Each reviewer saw every pair twice in both orders, and a win or loss only counted when the reviewer gave the same answer both times.

## Observed trade-offs and downsides

- **Ownership alone (`B_ownership`) in the first test:** **0 wins, 6 losses, and 18 ties** out of 24 blind reviews, and **10.4% more tokens** for the second agent than with the plain prompt.
- **Ownership alone (`B_ownership`) in the second test:** the **only failed test across all 16 tasks**, where the second agent ran out of tokens on `replicated-ledger-sync` and left a `NameError`.
- **Step back alone (`C_affective`) in the second test:** **9.2% more tokens** on the first task than the plain prompt, with reviewers preferring the plain prompt in **3 of 8** reviews.
- **Both together (`D_combined`) in the first test:** **15.9% more tokens** on the first task than the plain prompt before lowering Round 2 token usage.

## Results: v0.1 pilot (12 tasks)

- All four setups passed all 12 tasks in both rounds.
- Combining ownership with the step-back rule gave the largest savings for the next agent.
- On the 4 Hard tasks, that combination used **33.4% fewer tokens** in Round 2. The step-back rule itself never activated in this first test.

| Prompt setup | Tasks passed in Round 2 | Round 2 tokens vs plain prompt | Blind review wins |
| --- | ---: | ---: | ---: |
| A: Plain prompt | 12/12 | Reference | Reference |
| B: Ownership | 12/12 | +10.4% | 0/24 |
| C: Step back | 12/12 | -10.1% | 4/24 |
| D: Both | 12/12 | -16.1% | 5/24 |

<details>
<summary>Full v0.1 numbers (tokens, costs, and judge breakdown)</summary>

### Tests

| Prompt setup | Round 1 visible | Round 1 hidden | Round 2 hidden | Regressed Round 1 tests |
| --- | ---: | ---: | ---: | ---: |
| A_baseline | 12/12 | 12/12 | 12/12 | 0/133 |
| B_ownership | 12/12 | 12/12 | 12/12 | 0/133 |
| C_affective | 12/12 | 12/12 | 12/12 | 0/133 |
| D_combined | 12/12 | 12/12 | 12/12 | 0/133 |

### Tokens and cost

| Prompt setup | Round 1 tokens | Round 1 turns | Round 1 cost | Round 2 tokens | Round 2 turns | Round 2 cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 239,328 | 142 | USD 1.2538 | 391,547 | 175 | USD 1.3636 |
| B_ownership | 245,698 | 141 | USD 1.2590 | 432,407 | 182 | USD 1.4399 |
| C_affective | 241,917 | 141 | USD 1.2500 | 352,178 | 167 | USD 1.2751 |
| D_combined | 277,278 | 148 | USD 1.3876 | 328,586 | 160 | USD 1.2527 |

### When the agent was told to step back

- C_affective: **0 recovery triggers**.
- D_combined: **0 recovery triggers**.

### Blind code reviews

Two AI reviewers compared each new prompt setup with the plain prompt. Each reviewer saw every pair twice in both orders, and a win or loss only counted when the reviewer stayed consistent.

| Treatment | Wins | Losses | Ties | Changed with order |
| --- | ---: | ---: | ---: | ---: |
| B_ownership | 0 | 6 | 18 | 0 |
| C_affective | 4 | 6 | 11 | 3 |
| D_combined | 5 | 2 | 14 | 3 |

- The two reviewers agreed in **61.1% (22/36)** of comparisons. Cohen's kappa, which measures agreement beyond chance, was **0.361**.
- Same answer in both orders: **94.4%** for GPT-6.3 Astra and **88.9%** for Gemini 4 Hydrogen.
- On the 4 Hard tasks, Round 2 used **104,106 tokens** with D_combined and **156,297 tokens** with A_baseline, a reduction of **33.4%**.
- Recorded spend: **USD 14.36**.

[Full v0.1 report](pilot-results/report.md) · [v0.1 summary data](pilot-results/summary.json)

- Combining both ideas used 15.9% more tokens than the plain prompt in Round 1.

### Tasks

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

</details>

## Results: v0.2 brutal tier (4 measured tasks)

- We repeated the experiment with harder tasks. All four setups passed the first round, but ownership alone failed one task in the second round.
- The step-back rule activated twice in each of the two setups that used it. All four of those runs passed, but so did the plain prompt.
- We stopped when we reached our spending limit. Two of the six planned tasks, `multilayer-cache-consistency` and `scoped-query-language`, are **not measured** officially.

| Prompt setup | Tasks passed in Round 2 | Round 2 tokens vs plain prompt | Blind review wins |
| --- | ---: | ---: | ---: |
| A: Plain prompt | 4/4 | Reference | Reference |
| B: Ownership | 3/4 | -6.1% | 2/8 |
| C: Step back | 4/4 | -1.7% | 3/8 |
| D: Both | 4/4 | -7.6% | 2/8 |

<details>
<summary>Full v0.2 brutal-tier numbers and task list</summary>

The official run stopped at its spending threshold after four tasks. The other two tasks are **not measured** officially.

| Task | Official v0.2 result |
| --- | --- |
| replicated-ledger-sync | Measured in all four prompt setups |
| async-workflow-cancellation | Measured in all four prompt setups |
| mvcc-wal-recovery | Measured in all four prompt setups |
| incremental-spreadsheet | Measured in all four prompt setups |
| multilayer-cache-consistency | not measured |
| scoped-query-language | not measured |

### Tests

| Prompt setup | Round 1 visible | Round 1 hidden | Round 2 hidden | Regressed Round 1 tests |
| --- | ---: | ---: | ---: | ---: |
| A_baseline | 4/4 | 4/4 | 4/4 | 0/33 |
| B_ownership | 4/4 | 4/4 | 3/4 | 0/33 |
| C_affective | 4/4 | 4/4 | 4/4 | 0/33 |
| D_combined | 4/4 | 4/4 | 4/4 | 0/33 |

### Tokens and cost

| Prompt setup | Round 1 tokens | Round 1 turns | Round 1 cost | Round 2 tokens | Round 2 turns | Round 2 cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 596,024 | 126 | USD 1.0777 | 593,968 | 123 | USD 1.0385 |
| B_ownership | 542,528 | 120 | USD 1.0453 | 557,806 | 119 | USD 1.0160 |
| C_affective | 650,877 | 130 | USD 1.2105 | 583,893 | 124 | USD 0.9950 |
| D_combined | 598,551 | 125 | USD 1.1598 | 548,640 | 121 | USD 0.9654 |

### When the agent was told to step back

| Prompt setup | Recovery triggers | Tasks with recovery | Triggered runs passing Round 1 hidden tests |
| --- | ---: | ---: | ---: |
| C_affective | 2 | 2 | 2/2 |
| D_combined | 2 | 2 | 2/2 |

- Recovery occurred on `async-workflow-cancellation` and `replicated-ledger-sync` in both prompt setups.
- Both tasks asked agents to run tests between implementation stages.
- A_baseline also passed both tasks, so these runs do not show that recovery caused the success.

### Blind code reviews

Two AI reviewers compared each new prompt setup with the plain prompt. Each reviewer saw every pair twice in both orders, and a win or loss only counted when the reviewer stayed consistent.

| Treatment | Wins | Losses | Ties | Changed with order |
| --- | ---: | ---: | ---: | ---: |
| B_ownership | 2 | 1 | 3 | 2 |
| C_affective | 3 | 3 | 2 | 0 |
| D_combined | 2 | 1 | 1 | 4 |

- The two reviewers agreed in **66.7% (8/12)** of comparisons. Cohen's kappa, which measures agreement beyond chance, was **0.607**.
- Same answer in both orders: **75.0%** for each judge.

### API spend

| Phase | OpenAI | Gemini | Total |
| --- | ---: | ---: | ---: |
| Calibration | USD 2.81 | USD 0 | USD 2.81 |
| Coding | USD 8.51 | USD 0 | USD 8.51 |
| Judges | USD 1.28 | USD 2.01 | USD 3.29 |
| Total v0.2 | USD 12.60 | USD 2.01 | USD 14.61 |

- Rounded values may not add up to the rounded totals.
- Cumulative spend for v0.1 and v0.2: **USD 28.96**, under the approved cap of USD 50.

[Full v0.2 report](v02-results/report.md) · [v0.2 summary data](v02-results/summary.json)

- In Round 1, C and D both cost more than A without improving test results. D used 0.4% more tokens than A.
- Both reviewers preferred the plain prompt to C on `incremental-spreadsheet`.

### All planned tasks

| Tier | Task | Description | Max turns per round |
| --- | --- | --- | ---: |
| Brutal | async-workflow-cancellation | Repair concurrent workflow scheduling and cancellation | 50 |
| Brutal | incremental-spreadsheet | Implement incremental spreadsheet evaluation | 50 |
| Brutal | multilayer-cache-consistency | Repair multilayer cache invalidation | 50 |
| Brutal | mvcc-wal-recovery | Repair MVCC transactions and write-ahead recovery | 50 |
| Brutal | replicated-ledger-sync | Repair replicated inventory synchronization | 50 |
| Brutal | scoped-query-language | Implement scoped queries and incremental parsing | 50 |

</details>

## Conclusion

Our hypothesis test on `openai/gpt-6.3-astra` gave a clear, mixed result:

- Simply telling the agent "you will maintain this code for the next year" did not improve test pass rates, blind review scores, or the work needed by the next agent.
- Pairing that ownership prompt with a rule to stop and rethink after repeated failures showed a consistent trade-off: more tokens spent on the first task, and fewer tokens needed by the next agent in both tests (16.1% fewer overall and 33.4% fewer on Hard tasks in v0.1, and 7.6% fewer in v0.2).

Because every setup passed 100% of Round 1 tasks on this model, the main open question is how these prompts behave on other models, especially smaller and open-weights models where first-round pass rates differ. The harness and all 16 tasks are open so anyone can run that test.

## Quickstart (3 commands, USD 0)

Requires Python 3.11 or later and Linux with bubblewrap (`bwrap`).

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/ownership-eval run --mock
.venv/bin/ownership-eval report --results results/mock
```

This free trial uses prepared solutions to check that the tool works. It does not call a paid AI service.

<details>
<summary>Run live with paid AI models</summary>

Review [model prices](harness/pricing.yaml) and set the API keys in your environment before running.

```bash
.venv/bin/ownership-eval run --plan
.venv/bin/ownership-eval run --live --model openai/gpt-6.3-astra --max-usd 5 --results results/new-run
.venv/bin/ownership-eval judge --live --judges openai/gpt-6.3-astra gemini/gemini-4-hydrogen --max-usd 5 --results results/new-run
.venv/bin/ownership-eval report --results results/new-run
```

- The default run uses the original 12 tasks. Add `--tier brutal` to run the six harder tasks.
- Agents and reviewers share one saved record of spending. Use a new results directory for each experiment.
- Rerunning the same command resumes the experiment without repeating completed work.
- [scripts/run_v02.py](scripts/run_v02.py) contains the commands used for the second test.

### Check the project or rebuild the charts

```bash
.venv/bin/ownership-eval validate-tasks
.venv/bin/pytest
.venv/bin/python scripts/editorial_figures.py
```

</details>

## Contribute tasks, conditions, or models

Try this with another AI model or add your own coding tasks. The [contributing guide](CONTRIBUTING.md) shows how to add [tasks](CONTRIBUTING.md#add-a-coding-task), [prompt setups](CONTRIBUTING.md#add-a-drive-or-emotion-condition), or [models and reviewers](CONTRIBUTING.md#add-a-base-model-or-judge-model).

## Caveats

- This is a small study: 16 Python tasks, one AI model, and one run per task and prompt setup.
- In the first test, every setup passed 100% of the tasks, so test pass rates could not separate them.
- One of the two AI reviewers was the same model that wrote the code. The reviewers did not always agree with each other.
- The step-back rule is a fixed instruction. It does not measure or show that the AI has emotions.

<details>
<summary>More technical notes</summary>

- Before the second test, we tried to make the tasks hard enough for the plain prompt to fail 30% to 60% of the time. The plain prompt still passed every trial task.
- The second test stopped at its spending limit, leaving two tasks not measured officially.
- Reviewers saw code without comments, but coding style could still reveal which setup wrote it.
- Agents could not access hidden tests through their tools. The hidden tests and reference solutions are still available in this public repository.
- Automated checks for test tampering flagged some code. All flagged items were normal code, so these were false alarms.
- Costs depend on the [price table](harness/pricing.yaml). A run can stop slightly before its token limit because the tool reserves room for the next request.
- Each task has visible tests, Round 1 hidden tests, and Round 2 hidden tests.
- Reference solutions are stored outside the agent's repository.
- The v0.1 smoke run is included as the first full-run observation.
- During v0.1, the OpenAI client switched to the Responses API, a parallel usage-logging error was fixed, and the judge output limit was increased.
- During v0.2, two truncated Gemini reviews were retried. All attempts are included in the recorded cost.

</details>

## Links

[Test plan](PREREGISTRATION.md) · [First test report](pilot-results/report.md) · [Second test report](v02-results/report.md) · [Contributing guide](CONTRIBUTING.md)

## License

MIT. Ilja Nevolin, [nevolin.be](https://nevolin.be).
