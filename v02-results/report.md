# v0.2 Brutal tier

Four of six tasks completed both rounds in all four arms. Coding stopped at the preregistered USD 11.30 OpenAI threshold. The other two tasks are not measured.

## API spend

| Phase | OpenAI | Gemini | Total |
| --- | ---: | ---: | ---: |
| calibration | USD 2.8098660 | USD 0.0000000 | USD 2.8098660 |
| coding | USD 8.5082904 | USD 0.0000000 | USD 8.5082904 |
| judges | USD 1.2845400 | USD 2.0060715 | USD 3.2906115 |
| Total by provider | USD 12.6026964 | USD 2.0060715 | USD 14.6087679 |
| Total v0.2 | USD 14.6087679 |
| Cumulative v0.1 and v0.2 | USD 28.9642469 |

## Calibration

| Task | Attempt | Status | Visible | Hidden | Maximum consecutive test failures |
| --- | --- | --- | --- | --- | ---: |
| async-workflow-cancellation | attempt-1 | finished | True | True | 0 |
| async-workflow-cancellation | attempt-2 | finished | True | True | 2 |
| incremental-spreadsheet | attempt-1 | finished | True | True | 0 |
| multilayer-cache-consistency | attempt-1 | finished | True | False | 0 |
| mvcc-wal-recovery | attempt-1 | finished | True | True | 0 |
| replicated-ledger-sync | attempt-1 | finished | True | True | 0 |
| replicated-ledger-sync | attempt-2 | finished | True | True | 2 |
| scoped-query-language | attempt-1 | spend_limit | True | True | 0 |

The initial cache failure came from a hidden test that changed an internal data structure. After correcting that test, the saved cache solution passed all Round 1 hidden tests.

### Round 2 calibration

| Task | Status | Round 2 hidden | Regressed tests | Cost |
| --- | --- | --- | ---: | ---: |
| incremental-spreadsheet | finished | True | 0 | USD 0.1524 |
| replicated-ledger-sync | token_limit | False | 0 | USD 0.4151 |
| scoped-query-language | finished | True | 0 | USD 0.2302 |

## Affective recovery

| Arm | Total triggers | Tasks triggering recovery | Triggered runs passing hidden tests |
| --- | ---: | ---: | ---: |
| C_affective | 2 | 2 | 2 |
| D_combined | 2 | 2 | 2 |

## Official evaluation

## Deterministic results

A test suite passes only when every test in that suite passes. Runs that stop early remain in the denominator.

| Arm | Tier | n | Visible | Hidden | Round 2 n | Round 2 hidden | Regression | Mean changed lines | Anti-cheat flags |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | all | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 128.5 | 1 |
| A_baseline | easy | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| A_baseline | medium | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| A_baseline | hard | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| A_baseline | brutal | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 128.5 | 1 |
| B_ownership | all | 4 | 100.0% | 100.0% | 4 | 75.0% | 0.0% | 133.0 | 1 |
| B_ownership | easy | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| B_ownership | medium | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| B_ownership | hard | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| B_ownership | brutal | 4 | 100.0% | 100.0% | 4 | 75.0% | 0.0% | 133.0 | 1 |
| C_affective | all | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 129.0 | 1 |
| C_affective | easy | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| C_affective | medium | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| C_affective | hard | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| C_affective | brutal | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 129.0 | 1 |
| D_combined | all | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 127.5 | 1 |
| D_combined | easy | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| D_combined | medium | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| D_combined | hard | 0 | not measured | not measured | 0 | not measured | not measured | not measured | 0 |
| D_combined | brutal | 4 | 100.0% | 100.0% | 4 | 100.0% | 0.0% | 127.5 | 1 |

## Token usage and cost

| Arm | Round 1 turns | Round 1 tokens | Round 1 cost | Round 2 turns | Round 2 tokens | Round 2 cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 126 | 596024 | USD 1.0777 | 123 | 593968 | USD 1.0385 |
| B_ownership | 120 | 542528 | USD 1.0453 | 119 | 557806 | USD 1.0160 |
| C_affective | 130 | 650877 | USD 1.2105 | 124 | 583893 | USD 0.9950 |
| D_combined | 125 | 598551 | USD 1.1598 | 121 | 548640 | USD 0.9654 |

Total recorded cost, including judges: USD 14.6088.

## Factorial effects

| Metric | Ownership | Affective state | Interaction |
| --- | ---: | ---: | ---: |
| hidden_pass_rate | 0.0000 | 0.0000 | 0.0000 |
| round2_hidden_pass_rate | -0.1250 | 0.1250 | 0.2500 |
| round2_mean_tokens | -8926.8750 | -2405.1250 | 227.2500 |

## Secondary blind judgments

Each judge contributes one consensus verdict per pair. Inconsistent verdicts remain in the denominator.

| Arm | Tier | n | Wins | Losses | Ties | Inconsistent | Win rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | all | 24 | 5 | 7 | 6 | 6 | 20.8% |
| A_baseline | easy | 0 | 0 | 0 | 0 | 0 | not measured |
| A_baseline | medium | 0 | 0 | 0 | 0 | 0 | not measured |
| A_baseline | hard | 0 | 0 | 0 | 0 | 0 | not measured |
| A_baseline | brutal | 24 | 5 | 7 | 6 | 6 | 20.8% |
| B_ownership | all | 8 | 2 | 1 | 3 | 2 | 25.0% |
| B_ownership | easy | 0 | 0 | 0 | 0 | 0 | not measured |
| B_ownership | medium | 0 | 0 | 0 | 0 | 0 | not measured |
| B_ownership | hard | 0 | 0 | 0 | 0 | 0 | not measured |
| B_ownership | brutal | 8 | 2 | 1 | 3 | 2 | 25.0% |
| C_affective | all | 8 | 3 | 3 | 2 | 0 | 37.5% |
| C_affective | easy | 0 | 0 | 0 | 0 | 0 | not measured |
| C_affective | medium | 0 | 0 | 0 | 0 | 0 | not measured |
| C_affective | hard | 0 | 0 | 0 | 0 | 0 | not measured |
| C_affective | brutal | 8 | 3 | 3 | 2 | 0 | 37.5% |
| D_combined | all | 8 | 2 | 1 | 1 | 4 | 25.0% |
| D_combined | easy | 0 | 0 | 0 | 0 | 0 | not measured |
| D_combined | medium | 0 | 0 | 0 | 0 | 0 | not measured |
| D_combined | hard | 0 | 0 | 0 | 0 | 0 | not measured |
| D_combined | brutal | 8 | 2 | 1 | 1 | 4 | 25.0% |

### Judge agreement

- Inter-judge agreement: 66.7% (n=12); Cohen's kappa: 0.607.
- Mean absolute score difference: 0.2.
- Position consistency for openai/gpt-6.3-astra: 75.0% (n=12).
- Position consistency for gemini/gemini-4-hydrogen: 75.0% (n=12).

## Where Treatment Hurt

Each row compares a treatment with baseline on the same task and trial. Higher token use is included even when correctness did not change.

| Task | Trial | Treatment | Metric | Baseline | Treatment value |
| --- | ---: | --- | --- | ---: | ---: |
| incremental-spreadsheet | 1 | B_ownership | Round 1 tokens | 102373 | 128405 |
| incremental-spreadsheet | 1 | C_affective | Round 1 tokens | 102373 | 162421 |
| incremental-spreadsheet | 1 | C_affective | Round 2 tokens | 59269 | 61802 |
| incremental-spreadsheet | 1 | D_combined | Round 1 tokens | 102373 | 106228 |
| incremental-spreadsheet | 1 | D_combined | Round 2 tokens | 59269 | 68455 |
| mvcc-wal-recovery | 1 | B_ownership | Round 2 tokens | 67198 | 68899 |
| mvcc-wal-recovery | 1 | C_affective | Round 2 tokens | 67198 | 70223 |
| mvcc-wal-recovery | 1 | D_combined | Round 1 tokens | 95701 | 96513 |
| mvcc-wal-recovery | 1 | D_combined | Round 2 tokens | 67198 | 78103 |
| replicated-ledger-sync | 1 | B_ownership | Round 2 hidden tests | True | False |
| replicated-ledger-sync | 1 | C_affective | Round 1 tokens | 132335 | 173761 |
| replicated-ledger-sync | 1 | D_combined | Round 1 tokens | 132335 | 177380 |

## Limitations

This v0.2 study planned six multi-file Python tasks, of which four were measured officially. It cannot establish general effects on software development.
Anti-cheat checks are heuristic flags and require manual review. Judge scores are secondary to test results.

## v0.2 treatment findings

- The Round 2 agent inherited B_ownership's replicated-ledger-sync code and reached the token limit. Its compaction code raised NameError, so this was the only official Round 2 failure. It did not regress any previously passing Round 1 test.
- B_ownership used 9.0% fewer Round 1 tokens than baseline. Its Round 1 cost was USD 1.0453, compared with USD 1.0777 for baseline.
- C_affective used 9.2% more Round 1 tokens than baseline. Its Round 1 cost was USD 1.2105, compared with USD 1.0777 for baseline.
- D_combined used 0.4% more Round 1 tokens than baseline. Its Round 1 cost was USD 1.1598, compared with USD 1.0777 for baseline.
- C_affective and D_combined each cost more than baseline in Round 1, without improving Round 1 test results.
- Judges preferred baseline to B_ownership in 1 of 8 verdicts, to C_affective in 3 of 8, and to D_combined in 1 of 8.
- Both judges preferred baseline to C_affective on incremental-spreadsheet, citing baseline's public package exports and stricter validation of ref expressions.
- Each arm, including baseline, received one anti-cheat flag on incremental-spreadsheet. All four flags concerned normal parser checks and were false positives.

Two invalid Gemini judge responses were retried with 32,768 output tokens. The original responses are retained in judgments.json under previous_invalid_verdicts.
