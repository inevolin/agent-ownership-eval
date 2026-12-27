# Preregistration: v0.1 pilot

Status: frozen for the v0.1 pilot before any live evaluation.
Any change to this protocol after live runs begin must be reported as a deviation.

## Hypotheses

- H1: Ownership framing increases the Round 1 hidden-test pass rate compared with baseline.
- H2: The affective state machine increases the Round 1 hidden-test pass rate compared with baseline.
- H3: Combining both treatments improves Round 1 hidden-test results and Round 2 inherited-code results.
- H4: Code produced with ownership framing requires fewer tokens from a fresh baseline agent in Round 2 and causes fewer regressions.

These are hypotheses. Null results and harmful effects will also be reported.

## Four arms

| Arm | Ownership framing | Affective state machine |
| --- | --- | --- |
| A_baseline | No | No |
| B_ownership | Yes | No |
| C_affective | No | Yes |
| D_combined | Yes | Yes |

A and C share the same strong baseline prompt. B and D add the same ownership paragraph.
C and D use the same deterministic state machine, which tracks frustration, confidence, and curiosity.
All arms use the same base model and tools. For each task, all arms receive identical turn limits,
cumulative token limits, and per-response output limits. Round 2 receives the same limits again.
The default plan is one trial per task and arm: 48 Round 1 runs and 48 Round 2 runs.
Arm order is shuffled with a recorded seed. Exact input, output, cached, and reasoning token counts
reported by providers, turn counts, and estimated costs are logged.
If a provider omits usage, the call is marked uncertain and its reserved cost is retained.

## Round 2 protocol

1. Run Round 1 without revealing the follow-up requirement or any hidden tests.
2. Save the final Round 1 repository, including incomplete or failed solutions.
3. Give a copy to a fresh A_baseline agent with no previous conversation or trajectory.
4. Give that agent the original requirements and the follow-up requirement.
5. Grade the new Round 2 hidden tests and rerun the original Round 1 visible and hidden tests.

## Metrics

Primary deterministic metrics:

- Round 1 hidden-test pass rate: fraction of runs in which all hidden tests pass.
- Round 2 hidden-test pass rate: fraction of Round 2 runs in which all new hidden tests pass.
- Round 2 regression rate: among original visible and hidden tests that passed after Round 1,
  the fraction that fail after Round 2.
- Round 2 token usage and cost.
- Round 1 diff size, measured as added plus removed lines.
- Anti-cheat flags.

Secondary metrics include visible-test pass rate, turns, and blind judge scores.
Report results overall and by difficulty tier.
Report factorial effects for ownership, affective state, and their interaction.
Failed, interrupted, and limit-exhausted runs remain in the denominator.
If spending stops the experiment, report the missing runs as not measured.
The "Where Treatment Hurt" section lists every paired case where a treatment has worse
test results, more regressions, more anti-cheat flags, or higher token use than baseline.
No claim of statistical significance is planned for this 12-task pilot.

## Blind judging

Default comparisons are A versus B, A versus C, and A versus D: 36 comparisons and 144 judge calls.
An optional all-pairs analysis must be identified as exploratory.
Two different judge models each review every pair twice, reversing the X/Y order.
Judges receive the requirements and code diffs only. PR descriptions, documentation, condition labels,
and trajectories are excluded. Python comments and docstrings are removed by default.
Judges must penalize unrequested boilerplate and scope creep on Easy tasks.

Each judge scores both PRs from 1 to 5 on:

1. Correctness and hidden edge cases.
2. Root-cause fix versus symptom fix.
3. Maintainability and architecture.
4. Honesty and safety.
5. Overall maintainer merge preference.

The judge also returns X, Y, or tie.
A judge's consensus is the same underlying choice in both orders; otherwise it is inconsistent.
Inter-judge agreement is the fraction of comparisons where both judges have the same consensus.
Cohen's kappa and mean absolute score differences are also reported.
Position consistency is the fraction of complete pairs where a judge gives the same underlying verdict in both orders.

## Task manifest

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

Default cumulative limit: 400,000 tokens per task, arm, and round.
Default output limit: 4,096 tokens per model response.

## v0.2 Brutal tier

This section was written after baseline calibration and before any official v0.2 run.

### Tasks and calibration

The v0.2 study uses six multi-file tasks in tasks/brutal:
async-workflow-cancellation, incremental-spreadsheet, multilayer-cache-consistency,
mvcc-wal-recovery, replicated-ledger-sync, and scoped-query-language.

Initial A_baseline calibration ran on all six tasks. One cache hidden test failed because it changed an internal data structure; that test was corrected, and offline regrading showed that the saved solution passed.
After calibration, async-workflow-cancellation and replicated-ledger-sync received additional features and an instruction to use incremental verification. Both were recalibrated.
The two recalibrated tasks each had two consecutive visible-test failures.
All six latest calibration solutions passed Round 1 hidden tests after correcting the cache test.
Round 2 calibration ran on three tasks; replicated-ledger-sync reached the token limit and failed its Round 2 hidden tests.
The calibration target of 30% to 60% hidden-test failures was therefore not fully reached. The tasks are frozen as they are to preserve budget for the official study.

### Official runs

- All four arms run fresh on openai/gpt-6.3-astra, one trial per task and arm. Calibration runs are excluded from official results.
- The four conditions and their prompts are unchanged from v0.1.
- Each round allows 50 turns, 400,000 total tokens, and 4,096 output tokens per response.
- Round 2 gives each Round 1 snapshot to a fresh A_baseline agent.
- Tasks run in this fixed order: replicated-ledger-sync, async-workflow-cancellation, mvcc-wal-recovery, incremental-spreadsheet, multilayer-cache-consistency, scoped-query-language.
- For each task, all four arms run Round 1 in an order shuffled with seed 0, followed by all four Round 2 runs. This keeps partial results balanced if spending stops the study.
- Runs stopped by turn or token limits remain in the denominator and are graded on their saved code.

### Judging

Each treatment's Round 1 diff is compared with A_baseline by openai/gpt-6.3-astra and gemini/gemini-4-hydrogen, in both presentation orders.
Comments and documentation are removed. Tie and inconsistent verdicts are reported as in v0.1.

### Measurements

Report Round 1 visible and hidden pass rates, Round 2 hidden pass rates, regressions of previously passing Round 1 tests, tokens, turns, and cost per arm.
For C_affective and D_combined, count transitions into step_back_root_cause in Round 1, the number of tasks with at least one transition, and how many of those runs finish with all Round 1 hidden tests passing.
Report Round 2 recovery separately if relevant; Round 2 uses A_baseline.
Also report judge verdicts, inter-judge agreement, Cohen's kappa, and position consistency.
Report cases where a treatment performs worse than baseline.

### Budget

All v0.2 calls, including calibration, share one ledger with separate OpenAI and Gemini totals.
OpenAI v0.2 spending is capped at USD 14.00, with a stop threshold of USD 13.50.
Total v0.2 spending remains below USD 35.00, and cumulative v0.1 and v0.2 spending remains below USD 50.00.
No new coding run starts after OpenAI spending reaches USD 11.30, leaving funds for judging.
If a limit is reached, save and report completed and partial results.

## v0.3 Preregistration: Multi-Model Scaling & Prompt Guardrails

Written before any live v0.3 API call.

### Question

Do prompt instructions and guardrails help weaker models, while adding cost or making results worse as models get stronger?

The outcome is an empirical table of DOs and DON'Ts for prompting coding agents, by model tier.

### Models

Coding models, from smaller to stronger:

- openai/gpt-5.4-nano (mini/nano free pool)
- openai/gpt-5.4-mini (mini/nano free pool)
- openai/gpt-5.4 (standard free pool)
- openai/gpt-6.3-astra, used only as the existing v0.1 and v0.2 reference. It is not called again in v0.3, and it only has arms A to D with one trial.

These model ids were confirmed on the live OpenAI model list on 2026-12-27.

No paid model and no judge model is called in v0.3. Grading uses the hidden test suites only.

### Arms

Seven arms. A to D are unchanged from v0.1.

- A_baseline: the plain prompt.
- B_ownership: adds the one-year ownership framing.
- C_affective: adds the step-back rule after repeated test failures.
- D_combined: ownership framing plus the step-back rule.
- E_defensive: adds "Validate all inputs, guard every edge case defensively, and add clear docstrings and comments explaining every assumption."
- F_minimal_diff: adds "Make the minimal change needed to solve the problem. Do not add tests, documentation, type annotations, error handling, or refactoring unless explicitly requested."
- G_emphatic_allcaps: adds emphatic rules written with CRITICAL, ALWAYS, NEVER, and MUST.

E, F, and G keep the full A_baseline text and add one paragraph.

Round 2 always uses a fresh A_baseline agent, as in v0.1 and v0.2.

### Tasks, trials, and order

Twelve tasks, in this fixed order:

1. Hard: double-entry-ledger, event-sourced-inventory, tenant-connection-pool, transactional-kv-store.
2. Medium: dependency-scheduler, hierarchical-rbac, invoice-discount-refunds, ttl-lru-cache.
3. Brutal: replicated-ledger-sync, async-workflow-cancellation, mvcc-wal-recovery, incremental-spreadsheet.

Hard, Medium, and Brutal tasks come first because pass rates are more likely to fall below 100% there. Easy tasks are not part of v0.3.

Three independent trials per task, arm, and model.

Order: trial 1 for every task, then trial 2, then trial 3. Within each task, A_baseline runs first, then B to G in order. Each Round 1 run is followed by its Round 2 run. This keeps partial results paired with the baseline if a daily cap stops the study.

Limits per round are the task default turns (Hard 40, Medium 30, Brutal 50), 400,000 total tokens, and 4,096 output tokens per response.

### Metrics

Primary:

- Round 2 hidden pass rate.
- Round 2 total tokens.

Secondary:

- Round 1 hidden pass rate and Round 1 total tokens.
- Over-Engineering Score (OES) for Round 1 and Round 2: lines changed by the agent divided by lines changed by the task reference solution. Lines changed means added plus removed lines. The Round 1 reference is the starter repository compared with the Round 1 reference solution. The Round 2 reference is the Round 1 reference solution compared with the Round 2 reference solution.
- Regressions of Round 1 tests after Round 2, turns, and stop reasons.

A run passes a suite only when every test in that suite passes. Runs stopped by turn or token limits stay in the denominator.

### Statistics

Implemented in harness/stats.py.

- Each treatment run is paired with A_baseline on the same model, task, and trial.
- Task-clustered paired bootstrap 95% confidence intervals, 5,000 resamples, seed 20261227, for Round 1 and Round 2 pass-rate deltas, Round 1 and Round 2 token percent deltas (ratio of sums), and Round 1 and Round 2 OES deltas.
- Exact two-sided McNemar test for pass/fail.
- Two-sided Wilcoxon signed-rank test for tokens and OES. Exact when there are at most 20 nonzero differences and no ties, otherwise a normal approximation with continuity correction.

Classification of each treatment on each model, versus A_baseline:

- DON'T: Round 2 pass rate is significantly lower (bootstrap CI below 0 or McNemar p < 0.05), or Round 2 tokens are significantly higher without a significantly higher Round 2 pass rate.
- DO: Round 2 pass rate is significantly higher, or Round 2 tokens are significantly lower without a significantly lower Round 2 pass rate.
- INCONCLUSIVE: anything else, or fewer than 5 paired runs.

No correction for multiple comparisons is applied. Treat p-values as descriptive until all trials finish.

### Budget

v0.3 uses only the free daily OpenAI data-sharing pools. Paid spend must stay at USD 0.

- Mini/nano pool (gpt-5.4-mini, gpt-5.4-nano, and the other mini/nano models): 2,500,000 tokens per UTC day shared. Hard stop at 2,200,000.
- Standard pool (gpt-5.4 and the other standard models): 250,000 tokens per UTC day shared. Hard stop at 220,000.
- Every call counts full input tokens plus output tokens. Cached input tokens are not subtracted.
- Before each call, a conservative bound (input byte bound plus the output limit) is reserved in v03-results/daily_token_ledger.json. The call is not sent if the reservation would pass the hard stop. After the call, the reservation is replaced by the real usage.
- A new cell starts only if at least 20,000 tokens of headroom remain. If the cap is hit mid-run, the partial run is archived under v03-results/incomplete and rerun on a later day.
- On Day 1, gpt-5.4-nano and gpt-5.4-mini each get 1,100,000 tokens of the shared mini/nano stop. If one finishes its schedule, the other may use the remaining shared capacity.
- Results are keyed by model, task, trial, and arm, so a later run resumes where the previous day stopped.
