# v0.3 multi-model scaling study: preliminary results

Status: preliminary. Day 1 runs only free-pool models, with daily stops of 1,500,000 tokens (mini/nano pool) and 150,000 tokens (standard pool).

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

| Arm | n | Round 1 pass | Round 2 pass | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 1 | 0.0% | 100.0% | 134,135 | 67,676 | 2.41 | 5.63 |
| B_ownership | 1 | 100.0% | 0.0% | 20,611 | 39,479 | 2.14 | 4.00 |
| C_affective | 1 | 100.0% | 0.0% | 52,008 | 29,768 | 2.68 | 5.26 |
| D_combined | 1 | 100.0% | 0.0% | 41,333 | 81,054 | 2.16 | 2.15 |
| E_defensive | 1 | 100.0% | 0.0% | 31,372 | 35,297 | 3.65 | 4.96 |
| F_minimal_diff | 1 | 100.0% | 100.0% | 28,969 | 96,110 | 2.06 | 5.15 |

Paired comparison with A_baseline (task-clustered bootstrap 95% CI):

| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |
| B_ownership | 1 | -100.0% (CI not measured) | 1.000 | -41.7% (CI not measured) | 1.000 | -1.630 (CI not measured) | 1.000 | INCONCLUSIVE |
| C_affective | 1 | -100.0% (CI not measured) | 1.000 | -56.0% (CI not measured) | 1.000 | -0.370 (CI not measured) | 1.000 | INCONCLUSIVE |
| D_combined | 1 | -100.0% (CI not measured) | 1.000 | +19.8% (CI not measured) | 1.000 | -3.481 (CI not measured) | 1.000 | INCONCLUSIVE |
| E_defensive | 1 | -100.0% (CI not measured) | 1.000 | -47.8% (CI not measured) | 1.000 | -0.667 (CI not measured) | 1.000 | INCONCLUSIVE |
| F_minimal_diff | 1 | +0.0% (CI not measured) | 1.000 | +42.0% (CI not measured) | 1.000 | -0.481 (CI not measured) | 1.000 | INCONCLUSIVE |

### openai/gpt-5.4-mini

| Arm | n | Round 1 pass | Round 2 pass | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 2 | 50.0% | 0.0% | 21,072 | 33,877 | 1.49 | 1.56 |
| B_ownership | 2 | 50.0% | 0.0% | 21,068 | 31,886 | 1.61 | 1.10 |
| C_affective | 2 | 50.0% | 50.0% | 21,100 | 28,661 | 1.43 | 1.13 |
| D_combined | 2 | 100.0% | 0.0% | 40,290 | 24,000 | 1.60 | 0.97 |
| E_defensive | 2 | 100.0% | 50.0% | 21,501 | 43,087 | 2.02 | 2.13 |
| F_minimal_diff | 1 | 100.0% | 100.0% | 51,454 | 20,747 | 1.21 | 2.04 |
| G_emphatic_allcaps | 1 | 100.0% | 0.0% | 31,734 | 21,858 | 1.37 | 1.22 |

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

| Arm | n | Round 1 pass | Round 2 pass | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B_ownership | 1 | 100.0% | 100.0% | 44,656 | 27,411 | 1.62 | 2.15 |

Paired comparison with A_baseline (task-clustered bootstrap 95% CI):

| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |

### openai/gpt-6.3-astra

Existing v0.1 and v0.2 runs, one trial, arms A to D only.

| Arm | n | Round 1 pass | Round 2 pass | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 12 | 100.0% | 100.0% | 63,844 | 72,718 | 2.44 | 1.94 |
| B_ownership | 12 | 100.0% | 91.7% | 59,927 | 72,894 | 2.57 | 2.00 |
| C_affective | 12 | 100.0% | 100.0% | 68,313 | 69,808 | 2.40 | 1.75 |
| D_combined | 12 | 100.0% | 100.0% | 66,146 | 64,127 | 2.42 | 1.76 |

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
| openai/gpt-6.3-astra | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | not measured | not measured | not measured |

Signals are preliminary until all three trials are complete. INCONCLUSIVE means no statistically significant difference, or fewer than 5 paired runs.
