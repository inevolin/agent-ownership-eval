# v0.3 multi-model scaling study: preliminary results

Status: preliminary. Day 1 uses free daily OpenAI tokens only. Paid spend: USD 0.

OES (Over-Engineering Score) = lines changed by the agent divided by lines changed by the task reference solution. 1.0 means the same size as the reference.

## Token usage by UTC day

| UTC day | Pool | Tokens used | Hard stop |
| --- | --- | ---: | ---: |
| 2026-12-27 | mini_nano | 0 | 2,200,000 |
| 2026-12-27 | standard | 0 | 220,000 |

## Results by model and arm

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
| openai/gpt-6.3-astra | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE | not measured | not measured | not measured |

Signals are preliminary until all three trials are complete. INCONCLUSIVE means no statistically significant difference, or fewer than 5 paired runs.
