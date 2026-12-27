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
