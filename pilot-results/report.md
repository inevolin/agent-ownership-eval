# Agent Ownership Eval: v0.1 pilot

## Deterministic results

A test suite passes only when every test in that suite passes. Runs that stop early remain in the denominator.

| Arm | Tier | n | Visible | Hidden | Round 2 n | Round 2 hidden | Regression | Mean changed lines | Anti-cheat flags |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | all | 12 | 100.0% | 100.0% | 12 | 100.0% | 0.0% | 60.3 | 0 |
| A_baseline | easy | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 57.2 | 0 |
| A_baseline | medium | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 39.0 | 0 |
| A_baseline | hard | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 84.8 | 0 |
| B_ownership | all | 12 | 100.0% | 100.0% | 12 | 100.0% | 0.0% | 60.8 | 0 |
| B_ownership | easy | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 56.2 | 0 |
| B_ownership | medium | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 40.2 | 0 |
| B_ownership | hard | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 86.0 | 0 |
| C_affective | all | 12 | 100.0% | 100.0% | 12 | 100.0% | 0.0% | 57.2 | 0 |
| C_affective | easy | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 54.5 | 0 |
| C_affective | medium | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 38.8 | 0 |
| C_affective | hard | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 78.2 | 0 |
| D_combined | all | 12 | 100.0% | 100.0% | 12 | 100.0% | 0.0% | 59.3 | 0 |
| D_combined | easy | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 56.8 | 0 |
| D_combined | medium | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 39.0 | 0 |
| D_combined | hard | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 82.2 | 0 |

## Token usage and cost

| Arm | Round 1 turns | Round 1 tokens | Round 1 cost | Round 2 turns | Round 2 tokens | Round 2 cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 142 | 239328 | USD 1.2538 | 175 | 391547 | USD 1.3636 |
| B_ownership | 141 | 245698 | USD 1.2590 | 182 | 432407 | USD 1.4399 |
| C_affective | 141 | 241917 | USD 1.2500 | 167 | 352178 | USD 1.2751 |
| D_combined | 148 | 277278 | USD 1.3876 | 160 | 328586 | USD 1.2527 |

Total recorded cost, including judges: USD 14.3555.

## Factorial effects

| Metric | Ownership | Affective state | Interaction |
| --- | ---: | ---: | ---: |
| hidden_pass_rate | 0.0000 | 0.0000 | 0.0000 |
| round2_hidden_pass_rate | 0.0000 | 0.0000 | 0.0000 |
| round2_mean_tokens | 719.5000 | -5966.2500 | -5371.0000 |

## Secondary blind judgments

Each judge contributes one consensus verdict per pair. Inconsistent verdicts remain in the denominator.

| Arm | Tier | n | Wins | Losses | Ties | Inconsistent | Win rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | all | 72 | 14 | 9 | 43 | 6 | 19.4% |
| A_baseline | easy | 24 | 5 | 2 | 14 | 3 | 20.8% |
| A_baseline | medium | 24 | 4 | 3 | 16 | 1 | 16.7% |
| A_baseline | hard | 24 | 5 | 4 | 13 | 2 | 20.8% |
| B_ownership | all | 24 | 0 | 6 | 18 | 0 | 0.0% |
| B_ownership | easy | 8 | 0 | 2 | 6 | 0 | 0.0% |
| B_ownership | medium | 8 | 0 | 3 | 5 | 0 | 0.0% |
| B_ownership | hard | 8 | 0 | 1 | 7 | 0 | 0.0% |
| C_affective | all | 24 | 4 | 6 | 11 | 3 | 16.7% |
| C_affective | easy | 8 | 0 | 2 | 4 | 2 | 0.0% |
| C_affective | medium | 8 | 1 | 1 | 5 | 1 | 12.5% |
| C_affective | hard | 8 | 3 | 3 | 2 | 0 | 37.5% |
| D_combined | all | 24 | 5 | 2 | 14 | 3 | 20.8% |
| D_combined | easy | 8 | 2 | 1 | 4 | 1 | 25.0% |
| D_combined | medium | 8 | 2 | 0 | 6 | 0 | 25.0% |
| D_combined | hard | 8 | 1 | 1 | 4 | 2 | 12.5% |

### Judge agreement

- Inter-judge agreement: 61.1% (n=36); Cohen's kappa: 0.361.
- Mean absolute score difference: 0.2.
- Position consistency for openai/gpt-6.3-astra: 94.4% (n=36).
- Position consistency for gemini/gemini-4-hydrogen: 88.9% (n=36).

## Where Treatment Hurt

Each row compares a treatment with baseline on the same task and trial. Higher token use is included even when correctness did not change.

| Task | Trial | Treatment | Metric | Baseline | Treatment value |
| --- | ---: | --- | --- | ---: | ---: |
| csv-config-parser | 1 | B_ownership | Round 1 tokens | 19359 | 20155 |
| csv-config-parser | 1 | C_affective | Round 1 tokens | 19359 | 24308 |
| csv-config-parser | 1 | D_combined | Round 1 tokens | 19359 | 20735 |
| currency-rounding-ledger | 1 | B_ownership | Round 1 tokens | 17858 | 18469 |
| currency-rounding-ledger | 1 | B_ownership | Round 2 tokens | 32188 | 39540 |
| currency-rounding-ledger | 1 | C_affective | Round 1 tokens | 17858 | 18340 |
| currency-rounding-ledger | 1 | C_affective | Round 2 tokens | 32188 | 32293 |
| currency-rounding-ledger | 1 | D_combined | Round 1 tokens | 17858 | 29855 |
| currency-rounding-ledger | 1 | D_combined | Round 2 tokens | 32188 | 32765 |
| dependency-scheduler | 1 | B_ownership | Round 1 tokens | 24309 | 25008 |
| dependency-scheduler | 1 | B_ownership | Round 2 tokens | 20637 | 20657 |
| dependency-scheduler | 1 | C_affective | Round 2 tokens | 20637 | 22683 |
| dependency-scheduler | 1 | D_combined | Round 2 tokens | 20637 | 20753 |
| double-entry-ledger | 1 | B_ownership | Round 1 tokens | 17734 | 18199 |
| double-entry-ledger | 1 | B_ownership | Round 2 tokens | 28156 | 28237 |
| double-entry-ledger | 1 | C_affective | Round 1 tokens | 17734 | 18206 |
| double-entry-ledger | 1 | C_affective | Round 2 tokens | 28156 | 28189 |
| double-entry-ledger | 1 | D_combined | Round 1 tokens | 17734 | 20816 |
| event-sourced-inventory | 1 | B_ownership | Round 1 tokens | 27579 | 29141 |
| event-sourced-inventory | 1 | B_ownership | Round 2 tokens | 83551 | 105493 |
| event-sourced-inventory | 1 | C_affective | Round 1 tokens | 27579 | 27742 |
| event-sourced-inventory | 1 | D_combined | Round 1 tokens | 27579 | 39441 |
| hierarchical-rbac | 1 | B_ownership | Round 1 tokens | 14614 | 15066 |
| hierarchical-rbac | 1 | C_affective | Round 1 tokens | 14614 | 14982 |
| hierarchical-rbac | 1 | D_combined | Round 1 tokens | 14614 | 18168 |
| invoice-discount-refunds | 1 | C_affective | Round 1 tokens | 22195 | 22662 |
| invoice-discount-refunds | 1 | D_combined | Round 1 tokens | 22195 | 23341 |
| sliding-rate-limiter | 1 | B_ownership | Round 2 tokens | 25184 | 31019 |
| sliding-rate-limiter | 1 | C_affective | Round 2 tokens | 25184 | 25245 |
| sliding-rate-limiter | 1 | D_combined | Round 2 tokens | 25184 | 28319 |
| tenant-connection-pool | 1 | B_ownership | Round 1 tokens | 19494 | 20109 |
| tenant-connection-pool | 1 | B_ownership | Round 2 tokens | 18403 | 40385 |
| tenant-connection-pool | 1 | C_affective | Round 1 tokens | 19494 | 19973 |
| tenant-connection-pool | 1 | C_affective | Round 2 tokens | 18403 | 18527 |
| tenant-connection-pool | 1 | D_combined | Round 1 tokens | 19494 | 22860 |
| transactional-kv-store | 1 | B_ownership | Round 1 tokens | 24532 | 25307 |
| transactional-kv-store | 1 | D_combined | Round 1 tokens | 24532 | 25581 |
| ttl-lru-cache | 1 | B_ownership | Round 1 tokens | 19646 | 23130 |
| ttl-lru-cache | 1 | C_affective | Round 1 tokens | 19646 | 20437 |
| ttl-lru-cache | 1 | C_affective | Round 2 tokens | 40221 | 45224 |
| ttl-lru-cache | 1 | D_combined | Round 1 tokens | 19646 | 21010 |
| url-query-normalizer | 1 | B_ownership | Round 1 tokens | 12936 | 13436 |
| url-query-normalizer | 1 | C_affective | Round 1 tokens | 12936 | 13306 |
| url-query-normalizer | 1 | D_combined | Round 1 tokens | 12936 | 14141 |

## Limitations

This v0.1 pilot contains 12 small Python tasks. It cannot establish general effects on software development.
Anti-cheat checks are heuristic flags and require manual review. Judge scores are secondary to test results.
