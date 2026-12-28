# v0.3 multi-model scaling study: preliminary results

Status: preliminary. OpenAI Day 1 used the free pools, with daily stops of 1,500,000 tokens (mini/nano pool) and 150,000 tokens (standard pool). Grok phases used xAI under a USD 15.00 cap.

grok-4.7 completed 63 of 84 cells: all 7 arms on 9 tasks. The last 3 brutal tasks were not started, so Phase 2 could run before the cap. grok-4.20-0309-non-reasoning completed 5 of 42 cells, all on double-entry-ledger arms A to E. Arm F on that task stopped with spend_limit and is excluded. The USD 15.00 cap stopped Phase 2.

OES (Over-Engineering Score) = lines changed by the agent divided by lines changed by the task reference solution. 1.0 means the same size as the reference.

## Token usage by UTC day

| UTC day | Pool | Tokens used | Hard stop |
| --- | --- | ---: | ---: |
| 2026-12-27 | mini_nano | 1,451,944 | 1,500,000 |
| 2026-12-27 | standard | 125,838 | 150,000 |

## Provider usage-policy flags

These runs were rejected by OpenAI with HTTP 400 (prompt flagged as potentially violating usage policy). They are excluded from the tables and are not retried:

- `gpt-5.4/double-entry-ledger/1/A_baseline/round2`

## Results by model and arm

### openai/gpt-5.4-nano

| Arm | n | Round 1 pass | Round 2 pass | Round 2 regressions | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 1 | 0.0% | 100.0% | 0 | 134,135 | 67,676 | 2.41 | 5.63 |
| B_ownership | 1 | 100.0% | 0.0% | 0 | 20,611 | 39,479 | 2.14 | 4.00 |
| C_affective | 1 | 100.0% | 0.0% | 0 | 52,008 | 29,768 | 2.68 | 5.26 |
| D_combined | 1 | 100.0% | 0.0% | 0 | 41,333 | 81,054 | 2.16 | 2.15 |
| E_defensive | 1 | 100.0% | 0.0% | 0 | 31,372 | 35,297 | 3.65 | 4.96 |
| F_minimal_diff | 1 | 100.0% | 100.0% | 0 | 28,969 | 96,110 | 2.06 | 5.15 |

Paired comparison with A_baseline (task-clustered bootstrap 95% CI):

| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |
| B_ownership | 1 | -100.0% (CI not measured) | 1.000 | -41.7% (CI not measured) | 1.000 | -1.630 (CI not measured) | 1.000 | INCONCLUSIVE |
| C_affective | 1 | -100.0% (CI not measured) | 1.000 | -56.0% (CI not measured) | 1.000 | -0.370 (CI not measured) | 1.000 | INCONCLUSIVE |
| D_combined | 1 | -100.0% (CI not measured) | 1.000 | +19.8% (CI not measured) | 1.000 | -3.481 (CI not measured) | 1.000 | INCONCLUSIVE |
| E_defensive | 1 | -100.0% (CI not measured) | 1.000 | -47.8% (CI not measured) | 1.000 | -0.667 (CI not measured) | 1.000 | INCONCLUSIVE |
| F_minimal_diff | 1 | +0.0% (CI not measured) | 1.000 | +42.0% (CI not measured) | 1.000 | -0.481 (CI not measured) | 1.000 | INCONCLUSIVE |

### openai/gpt-5.4-mini

| Arm | n | Round 1 pass | Round 2 pass | Round 2 regressions | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 2 | 50.0% | 0.0% | 0 | 21,072 | 33,877 | 1.49 | 1.56 |
| B_ownership | 2 | 50.0% | 0.0% | 0 | 21,068 | 31,886 | 1.61 | 1.10 |
| C_affective | 2 | 50.0% | 50.0% | 0 | 21,100 | 28,661 | 1.43 | 1.13 |
| D_combined | 2 | 100.0% | 0.0% | 0 | 40,290 | 24,000 | 1.60 | 0.97 |
| E_defensive | 2 | 100.0% | 50.0% | 1 | 21,501 | 43,087 | 2.02 | 2.13 |
| F_minimal_diff | 1 | 100.0% | 100.0% | 0 | 51,454 | 20,747 | 1.21 | 2.04 |
| G_emphatic_allcaps | 1 | 100.0% | 0.0% | 0 | 31,734 | 21,858 | 1.37 | 1.22 |

Paired comparison with A_baseline (task-clustered bootstrap 95% CI):

| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |
| B_ownership | 2 | +0.0% [+0.0%, +0.0%] | 1.000 | -5.9% [-34.8%, +24.0%] | 1.000 | -0.465 [-0.593, -0.337] | 0.500 | INCONCLUSIVE |
| C_affective | 2 | +50.0% [+0.0%, +100.0%] | 1.000 | -15.4% [-20.7%, -9.9%] | 0.500 | -0.428 [-0.519, -0.337] | 0.500 | INCONCLUSIVE |
| D_combined | 2 | +0.0% [+0.0%, +0.0%] | 1.000 | -29.2% [-35.2%, -22.9%] | 0.500 | -0.594 [-0.630, -0.558] | 0.500 | INCONCLUSIVE |
| E_defensive | 2 | +50.0% [+0.0%, +100.0%] | 1.000 | +27.2% [-32.3%, +88.7%] | 1.000 | +0.568 [+0.556, +0.581] | 0.500 | INCONCLUSIVE |
| F_minimal_diff | 1 | +100.0% (CI not measured) | 1.000 | -39.8% (CI not measured) | 1.000 | +0.296 (CI not measured) | 1.000 | INCONCLUSIVE |
| G_emphatic_allcaps | 1 | +0.0% (CI not measured) | 1.000 | -36.5% (CI not measured) | 1.000 | -0.519 (CI not measured) | 1.000 | INCONCLUSIVE |

### openai/gpt-5.4

| Arm | n | Round 1 pass | Round 2 pass | Round 2 regressions | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B_ownership | 1 | 100.0% | 100.0% | 0 | 44,656 | 27,411 | 1.62 | 2.15 |

Paired comparison with A_baseline (task-clustered bootstrap 95% CI):

| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |

### xai/grok-4.20-0309-non-reasoning

| Arm | n | Round 1 pass | Round 2 pass | Round 2 regressions | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 1 | 100.0% | 100.0% | 0 | 251,532 | 301,655 | 1.46 | 2.11 |
| B_ownership | 1 | 100.0% | 100.0% | 0 | 94,618 | 190,012 | 1.35 | 1.67 |
| C_affective | 1 | 100.0% | 100.0% | 0 | 154,570 | 228,509 | 1.27 | 1.78 |
| D_combined | 1 | 100.0% | 0.0% | 0 | 170,172 | 128,483 | 1.25 | 6.89 |
| E_defensive | 1 | 100.0% | 100.0% | 0 | 133,455 | 135,697 | 1.65 | 1.74 |

Paired comparison with A_baseline (task-clustered bootstrap 95% CI):

| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |
| B_ownership | 1 | +0.0% (CI not measured) | 1.000 | -37.0% (CI not measured) | 1.000 | -0.444 (CI not measured) | 1.000 | INCONCLUSIVE |
| C_affective | 1 | +0.0% (CI not measured) | 1.000 | -24.2% (CI not measured) | 1.000 | -0.333 (CI not measured) | 1.000 | INCONCLUSIVE |
| D_combined | 1 | -100.0% (CI not measured) | 1.000 | -57.4% (CI not measured) | 1.000 | +4.778 (CI not measured) | 1.000 | INCONCLUSIVE |
| E_defensive | 1 | +0.0% (CI not measured) | 1.000 | -55.0% (CI not measured) | 1.000 | -0.370 (CI not measured) | 1.000 | INCONCLUSIVE |

### xai/grok-4.7

| Arm | n | Round 1 pass | Round 2 pass | Round 2 regressions | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 9 | 88.9% | 100.0% | 0 | 81,045 | 113,033 | 1.56 | 1.50 |
| B_ownership | 9 | 100.0% | 100.0% | 0 | 112,194 | 107,650 | 1.72 | 1.71 |
| C_affective | 9 | 100.0% | 100.0% | 0 | 96,328 | 114,499 | 1.70 | 1.73 |
| D_combined | 9 | 100.0% | 100.0% | 0 | 100,120 | 103,043 | 1.65 | 1.51 |
| E_defensive | 9 | 88.9% | 100.0% | 0 | 148,448 | 144,759 | 4.92 | 3.19 |
| F_minimal_diff | 9 | 88.9% | 100.0% | 0 | 79,276 | 84,964 | 1.41 | 1.66 |
| G_emphatic_allcaps | 9 | 88.9% | 100.0% | 1 | 99,205 | 91,125 | 1.55 | 1.59 |

Paired comparison with A_baseline (task-clustered bootstrap 95% CI):

| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |
| B_ownership | 9 | +0.0% [+0.0%, +0.0%] | 1.000 | -4.8% [-28.1%, +42.4%] | 0.734 | +0.209 [+0.012, +0.494] | 0.129 | INCONCLUSIVE |
| C_affective | 9 | +0.0% [+0.0%, +0.0%] | 1.000 | +1.3% [-13.6%, +14.6%] | 1.000 | +0.227 [-0.118, +0.614] | 0.570 | INCONCLUSIVE |
| D_combined | 9 | +0.0% [+0.0%, +0.0%] | 1.000 | -8.8% [-18.2%, +8.5%] | 0.426 | +0.013 [-0.146, +0.160] | 0.866 | INCONCLUSIVE |
| E_defensive | 9 | +0.0% [+0.0%, +0.0%] | 1.000 | +28.1% [+0.7%, +97.8%] | 0.129 | +1.694 [+1.084, +2.280] | 0.004 | DON'T |
| F_minimal_diff | 9 | +0.0% [+0.0%, +0.0%] | 1.000 | -24.8% [-45.2%, -7.2%] | 0.004 | +0.158 [-0.203, +0.513] | 0.496 | DO |
| G_emphatic_allcaps | 9 | +0.0% [+0.0%, +0.0%] | 1.000 | -19.4% [-49.6%, +11.7%] | 0.426 | +0.092 [-0.239, +0.476] | 0.945 | INCONCLUSIVE |

### openai/gpt-6.3-astra

Existing v0.1 and v0.2 runs, one trial, arms A to D only.

| Arm | n | Round 1 pass | Round 2 pass | Round 2 regressions | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 12 | 100.0% | 100.0% | 0 | 63,844 | 72,718 | 2.44 | 1.94 |
| B_ownership | 12 | 100.0% | 91.7% | 0 | 59,927 | 72,894 | 2.57 | 2.00 |
| C_affective | 12 | 100.0% | 100.0% | 0 | 68,313 | 69,808 | 2.40 | 1.75 |
| D_combined | 12 | 100.0% | 100.0% | 0 | 66,146 | 64,127 | 2.42 | 1.76 |

Paired comparison with A_baseline (task-clustered bootstrap 95% CI):

| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |
| B_ownership | 12 | -8.3% [-25.0%, +0.0%] | 1.000 | +0.2% [-8.1%, +15.1%] | 0.519 | +0.060 [-0.093, +0.244] | 0.520 | INCONCLUSIVE |
| C_affective | 12 | +0.0% [+0.0%, +0.0%] | 1.000 | -4.0% [-12.1%, +2.9%] | 0.791 | -0.183 [-0.452, -0.003] | 0.195 | INCONCLUSIVE |
| D_combined | 12 | +0.0% [+0.0%, +0.0%] | 1.000 | -11.8% [-25.1%, +3.0%] | 0.151 | -0.179 [-0.479, +0.049] | 0.250 | INCONCLUSIVE |

## DOs and DON'Ts (preliminary)

| Model | B_ownership | C_affective | D_combined | E_defensive | F_minimal_diff | G_emphatic_allcaps |
| --- | --- | --- | --- | --- | --- | --- |
| openai/gpt-5.4-nano | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | not measured |
| openai/gpt-5.4-mini | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE |
| openai/gpt-5.4 | not measured | not measured | not measured | not measured | not measured | not measured |
| xai/grok-4.20-0309-non-reasoning | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | not measured | not measured |
| xai/grok-4.7 | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | DON'T | DO | INCONCLUSIVE |
| openai/gpt-6.3-astra | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | not measured | not measured | not measured |

Signals are preliminary until all three trials are complete. INCONCLUSIVE means no statistically significant difference, or fewer than 5 paired runs.

## Grok spend

Total v0.3 xAI spend: USD 14.7754 of the USD 15.00 cap. Successful calls use cost_in_usd_ticks. Dropped connections with unknown usage are charged a bounded estimate and are included in this total. Imported grok-4.7 cells were paid by the separate multimodel run and add USD 0 here.

## Generational contrast: grok-4.20-0309-non-reasoning vs grok-4.7

Matched on the first 6 tasks and the same arm. Delta = grok-4.20 minus grok-4.7.

| Arm | Pairs | grok-4.20 R1 pass | grok-4.7 R1 pass | grok-4.20 R2 pass | grok-4.7 R2 pass | R2 pass delta | R2 token delta | grok-4.20 R2 OES | grok-4.7 R2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |
| A_baseline | 1 | 100.0% | 100.0% | 100.0% | 100.0% | +0.0% (CI not measured) | +288.4% (CI not measured) | 2.11 | 1.37 |
| B_ownership | 1 | 100.0% | 100.0% | 100.0% | 100.0% | +0.0% (CI not measured) | +120.3% (CI not measured) | 1.67 | 1.56 |
| C_affective | 1 | 100.0% | 100.0% | 100.0% | 100.0% | +0.0% (CI not measured) | +180.9% (CI not measured) | 1.78 | 1.26 |
| D_combined | 1 | 100.0% | 100.0% | 0.0% | 100.0% | -100.0% (CI not measured) | +63.4% (CI not measured) | 6.89 | 1.63 |
| E_defensive | 1 | 100.0% | 100.0% | 100.0% | 100.0% | +0.0% (CI not measured) | -47.5% (CI not measured) | 1.74 | 4.56 |

## Side by side with gpt-6.3-astra

Astra has arms A to D only, one trial. The saved Astra set is 64 runs: 48 on the 12 study tasks, plus 16 on 4 earlier pilot tasks outside this study. The first table uses the 48 study-task runs. The second table matches Astra to the 9 tasks completed by grok-4.7.

### All 12 study tasks

| Arm | Astra n | grok-4.7 n | Astra R1 pass | grok-4.7 R1 pass | Astra R2 pass | grok-4.7 R2 pass | Astra R2 tokens | grok-4.7 R2 tokens | Astra R2 OES | grok-4.7 R2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 12 | 9 | 100.0% | 88.9% | 100.0% | 100.0% | 72,718 | 113,033 | 1.94 | 1.50 |
| B_ownership | 12 | 9 | 100.0% | 100.0% | 91.7% | 100.0% | 72,894 | 107,650 | 2.00 | 1.71 |
| C_affective | 12 | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 69,808 | 114,499 | 1.75 | 1.73 |
| D_combined | 12 | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 64,127 | 103,043 | 1.76 | 1.51 |

### Matched on the 9 completed grok-4.7 tasks

| Arm | Pairs | Astra R1 pass | grok-4.7 R1 pass | Astra R2 pass | grok-4.7 R2 pass | Astra R2 tokens | grok-4.7 R2 tokens | Astra R2 OES | grok-4.7 R2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 9 | 100.0% | 88.9% | 100.0% | 100.0% | 57,951 | 113,033 | 1.69 | 1.50 |
| B_ownership | 9 | 100.0% | 100.0% | 88.9% | 100.0% | 61,816 | 107,650 | 1.80 | 1.71 |
| C_affective | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 54,951 | 114,499 | 1.60 | 1.73 |
| D_combined | 9 | 100.0% | 100.0% | 100.0% | 100.0% | 44,322 | 103,043 | 1.46 | 1.51 |
