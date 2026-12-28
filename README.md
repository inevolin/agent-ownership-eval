# Can You Prompt an AI Agent to Care About Maintainability?

Can telling a frontier coding agent to act one way or another actually improve maintainability, or do extra rules hurt?

![Frontier prompt results for grok-4.7 and gpt-6.3-astra](figures/hero_ownership_eval.png)

- Ask for the smallest change that solves the task if you want fewer Round 2 tokens.
- Do not add a broad defensive-coding rule if you want smaller changes. It raised the over-engineering score and Round 2 tokens.
- Do not expect ownership, step-back, combined, or emphatic rules to raise the Round 2 pass rate on grok-4.7.
- Treat small samples as exploratory. One task cannot support a statistical claim.

## Who built this

Ilja Nevolin built this evaluation to test prompt advice in a neutral way. The question is simple: do extra instructions help a coding agent write code that is easier to change later, or do they only add cost?

An AI coding agent is a language model that can read files, edit code, and run tests. Maintainable code is code that another agent can change later without breaking what already worked.

## TL;DR

v0.3 tested seven prompt setups on frontier models. A cell is one task, one prompt setup, and one trial, with Round 1 and Round 2.

- **grok-4.7:** 63 cells, all 7 setups on 9 tasks. Every setup passed Round 2 on all 9 tasks.
- **DO, F minimal diff:** The next agent used **24.8% fewer** Round 2 tokens than with the plain prompt. The 95% interval is **-45.2% to -7.2%**. Wilcoxon p = **0.004**. Round 2 pass rate stayed **100%**. Round 2 regressions: **0**.
- **DON'T, E defensive:** Round 2 over-engineering score was **3.19**, against **1.50** for the plain prompt. The difference is **+1.694**, 95% interval **+1.084 to +2.280**, p = **0.004**. Round 1 over-engineering was **4.92** against **1.56**. Round 1 tokens were **83.2%** higher. Round 2 tokens were **28.1%** higher. The Round 2 pass rate did not improve.
- **INCONCLUSIVE:** B ownership, C step back, D both, and G emphatic rules. None raised the Round 2 pass rate. G had the only Round 2 regression on grok-4.7: **1** cell.
- **gpt-6.3-astra:** 64 cells, 16 tasks, setups A to D. Round 2 pass rates were **100%**, **93.8%**, **100%**, and **100%**. Ownership did not raise the pass rate. The paired tests against the plain prompt were INCONCLUSIVE on the 12 study tasks.
- **Cost:** v0.3 xAI spend was **USD 14.77542690**, under the **USD 15.00** cap. Earlier v0.1 and v0.2 spend was **USD 28.96**.

## DOs and DON'Ts for frontier prompters

These signals compare each setup with the plain prompt on the same tasks. DO means Round 2 tokens were significantly lower with no pass-rate loss, or the Round 2 pass rate was significantly higher. DON'T means the Round 2 pass rate was significantly lower, or Round 2 tokens were significantly higher with no pass-rate gain. Otherwise the signal is INCONCLUSIVE. Fewer than 5 pairs is always INCONCLUSIVE.

### grok-4.7, 9 tasks, 63 cells

| Prompt setup | Signal | Round 1 pass | Round 2 pass | Round 2 regressions | Round 2 tokens vs plain prompt | 95% CI | Wilcoxon p | Round 2 OES |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| A plain prompt | Reference | 88.9% | 100.0% | 0 | Reference | Reference | Reference | 1.50 |
| B ownership | INCONCLUSIVE | 100.0% | 100.0% | 0 | -4.8% | -28.1% to +42.4% | 0.734 | 1.71 |
| C step back | INCONCLUSIVE | 100.0% | 100.0% | 0 | +1.3% | -13.6% to +14.6% | 1.000 | 1.73 |
| D both | INCONCLUSIVE | 100.0% | 100.0% | 0 | -8.8% | -18.2% to +8.5% | 0.426 | 1.51 |
| E defensive | DON'T | 88.9% | 100.0% | 0 | +28.1% | +0.7% to +97.8% | 0.129 | 3.19 |
| F minimal diff | DO | 88.9% | 100.0% | 0 | -24.8% | -45.2% to -7.2% | 0.004 | 1.66 |
| G emphatic all caps | INCONCLUSIVE | 88.9% | 100.0% | 1 | -19.4% | -49.6% to +11.7% | 0.426 | 1.59 |

OES is the Over-Engineering Score: lines changed by the agent divided by lines changed by the reference solution. 1.0 means the same size as the reference.

E is DON'T because the Round 2 token interval is entirely above zero, even though the Wilcoxon p-value is 0.129.

### gpt-6.3-astra, 16 tasks, 64 cells, setups A to D

| Prompt setup | Round 2 pass | Round 2 regressions |
| --- | ---: | ---: |
| A plain prompt | 16/16 (100.0%) | 0 |
| B ownership | 15/16 (93.8%) | 0 |
| C step back | 16/16 (100.0%) | 0 |
| D both | 16/16 (100.0%) | 0 |

On the 12 study tasks, the paired Round 2 pass change for B was **-8.3%**, 95% CI **-25.0% to +0.0%**, McNemar p = **1.000**. C and D had a Round 2 pass change of **+0.0%**. All three signals were INCONCLUSIVE.

## Background

Recent work asks whether extra instructions help coding agents, or whether they add cost and conflict with the code.

- Amazon researchers introduced the Over-Engineering Score in [Don't Over-Engineer It: AI Coding Agents Write Too Much Code, and a Short Prompt Reduces It](https://arxiv.org/abs/2612.04613) (arXiv:2612.04613, December 2026).
- Anthropic published [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/) on 8 December 2026. It argues that extra structure can stop helping as models get more capable.
- ETH Zurich studied repository instruction files in [Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?](https://arxiv.org/abs/2602.11988) (arXiv:2602.11988).
- NC State University studied stale instruction files in [When Instruction Files Go Stale: Documentation Debt and Hidden Cost in Coding Agents](https://arxiv.org/abs/2611.09802) (arXiv:2611.09802, November 2026).

## Limits and conclusion

On grok-4.7, the minimal-diff prompt is the only DO, and the defensive prompt is the only DON'T. The other four added prompts are INCONCLUSIVE. Pass rates in Round 2 were already 100% for every grok-4.7 setup, so the useful difference was cost and change size, not correctness.

These results are preliminary. Each cell is one trial.

- **grok-4.20-0309-non-reasoning** finished **5** cells on **1** task. That sample is exploratory and is not used for statistical claims.
- **OpenAI Day 1** finished **19** cells on **1 to 2** tasks: 6 nano, 12 mini, and 1 gpt-5.4. That sample is exploratory and is not used for statistical claims. The gpt-5.4 baseline Round 2 was rejected by a usage-policy flag and was not retried.
- **Three of 12 grok-4.7 tasks were not started** because of the USD 15.00 hard cap: `async-workflow-cancellation`, `mvcc-wal-recovery`, and `incremental-spreadsheet`.
- Token use and OES are indirect measures of maintainability. They do not show that a model cares about maintainability.
- The grok-4.20 contrast with grok-4.7 has only 1 matched task, so it is not a generational conclusion.

Full v0.3 numbers are in [v03-results/report.md](v03-results/report.md).

## Earlier results

The sections below keep the v0.1 and v0.2 results for gpt-6.3-astra.

## TL;DR for v0.1 and v0.2

- **Experiment:** We ran one coding model, `openai/gpt-6.3-astra`, on 16 Python tasks with four prompt setups. A fresh agent then had to add a feature to the resulting code.
- **Ownership alone:** It did not improve the results. In the first 12 tasks, blind reviewers, who were not told which prompt wrote the code, never preferred it to the plain prompt (**0/24** wins). The second agent also used **10.4% more tokens**, the units of text that AI services count for billing.
- **Step back alone:** It did not improve test results and used **9.2% more tokens** in the first round of the harder tasks.
- **Both together:** The second agent used fewer tokens than with the plain prompt: **16.1% fewer** in the first experiment (**33.4% fewer** on Hard tasks) and **7.6% fewer** in the second.
- **Scope:** All four setups passed the first round of every task. These results come from one coding model and one run per task and setup. The total recorded cost was **USD 28.96**.

[Research question](#research-question) · [How the test works](#how-the-test-works) · [Results](#results-v01-pilot-12-tasks) · [What we can conclude](#conclusion) · [Try it](#quickstart-3-commands-usd-0)

## Research question

Code is maintainable when another developer or agent can understand it and change it without introducing errors. A program can pass all of its current tests and still be difficult to extend.

We tested two instructions that might improve maintainability:

- **Ownership:** Tell the agent that it will maintain the code for the next year.
- **Step back:** When the agent repeatedly fails or gets stuck, tell it to pause and reconsider its approach.

A hypothesis is a prediction that an experiment can test. We predicted that each instruction, and especially both together, would lead to more correct code, and that ownership would reduce the work needed by the next agent. We recorded these predictions in a [preregistration](PREREGISTRATION.md), a test plan written before the experiment began.

## How the test works

![Two-round experiment with four prompt setups](figures/protocol_round2.png)

A prompt is the instruction given to the model. We compared four prompt setups, called "arms" in the charts and data:

| Prompt setup | Ownership instruction | Step-back rule |
| --- | --- | --- |
| A: Plain prompt (`A_baseline`) | No | No |
| B: Ownership (`B_ownership`) | Yes | No |
| C: Step back (`C_affective`) | No | Yes |
| D: Both (`D_combined`) | Yes | Yes |

The plain prompt asks the agent to write correct, clear code. The step-back rule is triggered automatically, for example after two failed test runs in a row. It is a fixed control rule and does not measure emotions.

**In v0.1 and v0.2, one coding model wrote the code:** `openai/gpt-6.3-astra`. It wrote the code in both rounds and under all four setups, with the same tools and limits. Two models, `openai/gpt-6.3-astra` and `gemini/gemini-4-hydrogen`, served as reviewers. Gemini did not write any of the evaluated code.

1. **Round 1:** The agent solves the initial task.
2. **Round 2:** A fresh agent receives the resulting code and a new feature request. It always uses the plain prompt and does not see the first agent's conversation.
3. **Automated tests:** We first check tests that the agent could not see. We also check for regressions, meaning tests that passed after Round 1 but fail after the changes in Round 2.
4. **Work and cost:** We count the tokens the model reads and writes. Fewer tokens in Round 2 suggest that the second agent needed less work.
5. **Blind review:** Two AI reviewers compare each setup's Round 1 code with the code from the plain prompt, without seeing the prompt labels or comments.

Each reviewer saw every pair twice, reversing the order. A win or loss counted only if the reviewer chose the same code both times; otherwise the result was recorded as inconsistent. Ties were also allowed.

The first experiment (v0.1) used 12 tasks. The second (v0.2) used harder tasks spread across several files, called the brutal tier. Each setup ran once per task.

## Results: v0.1 pilot (12 tasks)

- All four setups passed all 12 tasks in both rounds.
- Combining ownership with the step-back rule gave the largest reduction in Round 2 tokens.
- On the 4 Hard tasks, that combination used **33.4% fewer tokens** in Round 2. The step-back rule itself never activated in this first experiment.

| Prompt setup | Tasks passed in Round 2 | Round 2 tokens vs plain prompt | Blind review wins |
| --- | ---: | ---: | ---: |
| A: Plain prompt | 12/12 | Reference | Reference |
| B: Ownership | 12/12 | +10.4% | 0/24 |
| C: Step back | 12/12 | -10.1% | 4/24 |
| D: Both | 12/12 | -16.1% | 5/24 |

Inter-judge agreement is the share of comparisons in which the two reviewers gave the same answer. They agreed in **61.1% (22/36)** of comparisons. Cohen's kappa adjusts this agreement for the agreement expected by chance alone, with 1 meaning perfect agreement and 0 meaning agreement at the level of chance; here it was **0.361**.

<details>
<summary>Full v0.1 numbers (tokens, costs, and judge breakdown)</summary>

### Tests

Visible tests are tests the agent can run itself. Hidden tests are additional checks that the agent cannot see.

| Prompt setup | Round 1 visible | Round 1 hidden | Round 2 hidden | Regressed Round 1 tests |
| --- | ---: | ---: | ---: | ---: |
| A_baseline | 12/12 | 12/12 | 12/12 | 0/133 |
| B_ownership | 12/12 | 12/12 | 12/12 | 0/133 |
| C_affective | 12/12 | 12/12 | 12/12 | 0/133 |
| D_combined | 12/12 | 12/12 | 12/12 | 0/133 |

### Tokens and cost

A turn is one step in which the agent responds or uses a tool.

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

| Prompt setup | Wins | Losses | Ties | Changed with order |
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

- All four setups passed Round 1 on the four completed tasks. In Round 2, only the code from the ownership setup led to a failed task.
- The step-back rule activated twice in each of the two setups that used it. All four of those runs passed, but so did the plain prompt.
- We stopped when we reached our spending limit. Two of the six planned tasks, `multilayer-cache-consistency` and `scoped-query-language`, are **not measured** officially.

| Prompt setup | Tasks passed in Round 2 | Round 2 tokens vs plain prompt | Blind review wins |
| --- | ---: | ---: | ---: |
| A: Plain prompt | 4/4 | Reference | Reference |
| B: Ownership | 3/4 | -6.1% | 2/8 |
| C: Step back | 4/4 | -1.7% | 3/8 |
| D: Both | 4/4 | -7.6% | 2/8 |

The two reviewers agreed in **66.7% (8/12)** of comparisons, with a Cohen's kappa of **0.607**. Half of the combined setup's reviews (**4/8**) changed when the order of the two code versions was reversed.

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

A recovery trigger is a moment when the harness told the agent to stop and rethink its approach.

| Prompt setup | Recovery triggers | Tasks with recovery | Triggered runs passing Round 1 hidden tests |
| --- | ---: | ---: | ---: |
| C_affective | 2 | 2 | 2/2 |
| D_combined | 2 | 2 | 2/2 |

- Recovery occurred on `async-workflow-cancellation` and `replicated-ledger-sync` in both prompt setups.
- Both tasks asked agents to run tests between implementation stages.
- A_baseline also passed both tasks, so these runs do not show that recovery caused the success.

### Blind code reviews

Two AI reviewers compared each new prompt setup with the plain prompt. Each reviewer saw every pair twice in both orders, and a win or loss only counted when the reviewer stayed consistent.

| Prompt setup | Wins | Losses | Ties | Changed with order |
| --- | ---: | ---: | ---: | ---: |
| B_ownership | 2 | 1 | 3 | 2 |
| C_affective | 3 | 3 | 2 | 0 |
| D_combined | 2 | 1 | 1 | 4 |

- The two reviewers agreed in **66.7% (8/12)** of comparisons. Cohen's kappa, which measures agreement beyond chance, was **0.607**.
- Same answer in both orders: **75.0%** for each reviewer.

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

## Observed trade-offs and downsides

- **Ownership alone, v0.1:** **0 wins, 6 losses, and 18 ties** out of 24 blind reviews. The second agent used **10.4% more tokens** than with the plain prompt.
- **Ownership alone, v0.2:** The only failure in the official runs across all 16 tasks. The second agent reached its token limit on `replicated-ledger-sync` and left a `NameError`, a Python error caused by using a name that does not exist.
- **Step back alone, v0.2:** **9.2% more tokens** in Round 1 than the plain prompt. Reviewers preferred the plain prompt in **3 of 8** reviews.
- **Both together, v0.1:** **15.9% more tokens** in Round 1 than the plain prompt, followed by fewer tokens in Round 2.
- **Regressions:** No previously passing test failed after Round 2 in any setup: **0/133** per setup in v0.1 and **0/33** per setup in v0.2.

## Conclusion

### What we observed

With `openai/gpt-6.3-astra`, none of the alternative prompts improved Round 1 test results. Ownership alone did not make the follow-up task easier in the first experiment. In the second experiment, all three alternative prompts used fewer Round 2 tokens than the plain prompt.

In both experiments, the second agent used fewer tokens on code from the combined setup than on code from the plain prompt. The step-back rule never activated in v0.1, so the v0.1 difference for the combined setup cannot be attributed to that rule activating.

### What we cannot yet conclude

- We cannot conclude that these prompts have the same effects on other coding models, or on human developers who maintain the code.
- We cannot conclude that the combined prompt reliably improves maintainability. Token use is only an indirect measure, and the reviewers often disagreed.
- We cannot determine from a single failure whether the ownership prompt generally makes code less reliable.
- The experiment measures the code an agent produces. It does not measure whether the model cares about maintainability.

### Next step

We plan to replicate the experiment with additional coding models. Replication means repeating the same test to see whether the results hold under new conditions. v0.3 later ran grok-4.7 and a partial grok-4.20 set. See the limits above.

## Quickstart (3 commands, USD 0)

Requires Python 3.11 or later and Linux with bubblewrap (`bwrap`), a tool that runs code in an isolated environment.

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/ownership-eval run --mock
.venv/bin/ownership-eval report --results results/mock
```

This free trial uses prepared solutions to check that the tool works. It does not call a paid AI service.

<details>
<summary>Run live with paid AI models</summary>

Review [model prices](harness/pricing.yaml) before running. An API key is a secret value that lets the tool use a paid AI service; set it as an environment variable.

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

You can add coding tasks, propose another prompt, or connect another model. The [contributing guide](CONTRIBUTING.md) explains how to add [tasks](CONTRIBUTING.md#add-a-coding-task), [prompt setups](CONTRIBUTING.md#add-a-drive-or-emotion-condition), or [models and reviewers](CONTRIBUTING.md#add-a-base-model-or-judge-model).

## Caveats

- **Earlier scope:** v0.1 and v0.2 used only `openai/gpt-6.3-astra` as the coding model. v0.3 adds grok-4.7.
- **Small sample:** We measured 16 Python tasks with one run per task and prompt setup. We did not test whether the differences are statistically significant, meaning unlikely to be explained by random variation.
- **Limited separation between setups:** In v0.1, every setup passed 100% of the tasks, so test pass rates could not distinguish between them.
- **Incomplete second experiment:** Two of the six planned brutal tasks are **not measured** officially because of the spending limit.
- **Calibration failures:** The statement about one failure refers to official runs. During preliminary calibration, the plain prompt also failed Round 2 on one task.
- **Reviewer bias:** One reviewer, `openai/gpt-6.3-astra`, was the same model that wrote the code.

<details>
<summary>More technical notes</summary>

- Calibration is a set of preliminary runs used to adjust the tasks. Before the second experiment, we tried to make the tasks hard enough for the plain prompt to fail 30% to 60% of the time in Round 1. After correcting one faulty cache test, the plain prompt passed Round 1 on every calibration task.
- During Round 2 calibration, the plain prompt also reached its token limit and failed on `replicated-ledger-sync`. The ownership failure described above was the only failure in the official runs.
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

[Preregistration](PREREGISTRATION.md) · [v0.1 report](pilot-results/report.md) · [v0.2 report](v02-results/report.md) · [v0.3 report](v03-results/report.md) · [Contributing guide](CONTRIBUTING.md)

## License

MIT. Ilja Nevolin, [nevolin.be](https://nevolin.be).
