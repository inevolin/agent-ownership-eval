# v0.4 simple single-line prompt study (grok-4.7)

Five single-line prompt additions tested on `xai/grok-4.7` (reasoning_effort=low, 1 trial per task) across the same 9 coding tasks as v0.3, paired against the 9 existing v0.3 `A_baseline` runs.

Completed cells: 43 of 45.

The v0.4 test has stopped. Incomplete arms stopped after provider errors and have no verdict.

OES (Over-Engineering Score) = lines changed by the agent divided by lines changed by the task reference solution. 1.0 means the same size as the reference.

## Results by arm (xai/grok-4.7)

| Arm | n | Round 1 pass | Round 2 pass | Round 2 regressions | Round 1 tokens | Round 2 tokens | Round 1 OES | Round 2 OES |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A_baseline | 9 | 88.9% | 100.0% | 0 | 81,045 | 113,033 | 1.56 | 1.50 |
| H_dont_make_mistakes | 9 | 88.9% | 100.0% | 0 | 87,951 | 105,427 | 1.61 | 1.72 |
| I_please | 9 | 66.7% | 88.9% | 0 | 98,829 | 90,766 | 1.56 | 1.75 |
| J_thank_you | 9 | 77.8% | 100.0% | 0 | 87,800 | 88,326 | 1.83 | 1.53 |
| K_step_by_step | 8 | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete |
| L_double_check | 8 | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete |

## Paired comparison with A_baseline (task-clustered bootstrap 95% CI)

| Arm | Pairs | Round 2 pass delta | McNemar p | Round 2 token delta | Wilcoxon p | Round 2 OES delta | OES Wilcoxon p | Signal |
| --- | ---: | --- | ---: | --- | ---: | --- | ---: | --- |
| H_dont_make_mistakes | 9 | +0.0% [+0.0%, +0.0%] | 1.000 | -6.7% [-19.7%, +12.8%] | 0.359 | +0.220 [-0.082, +0.587] | 0.426 | INCONCLUSIVE |
| I_please | 9 | -11.1% [-33.3%, +0.0%] | 1.000 | -19.7% [-40.3%, +4.6%] | 0.203 | +0.255 [-0.060, +0.611] | 0.250 | INCONCLUSIVE |
| J_thank_you | 9 | +0.0% [+0.0%, +0.0%] | 1.000 | -21.9% [-44.8%, +5.8%] | 0.301 | +0.025 [-0.120, +0.158] | 0.641 | INCONCLUSIVE |
| K_step_by_step | 8 | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete |
| L_double_check | 8 | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete | Incomplete |

An arm gets a result only after all 9 tasks are paired with the baseline. If fewer tasks finished, it is marked Incomplete and gets no verdict.

Classification uses the same rule as v0.3 (`harness/stats.py:classify`): DO if Round 2 pass rate is significantly higher or Round 2 tokens are significantly lower with no pass-rate loss; DON'T if Round 2 pass rate is significantly lower or Round 2 tokens are significantly higher with no pass-rate gain; otherwise INCONCLUSIVE (and always INCONCLUSIVE when pairs < 5).

## Grok spend

Total v0.4 xAI spend: USD 12.0717 of the USD 15.00 cap (exact from cost_in_usd_ticks: USD 10.3297 across 1225 calls; bounded estimates for dropped connections: USD 1.7420 across 24 calls; remaining cap: USD 2.9283). Existing v0.3 A_baseline cells were reused and added USD 0 here.

This is the final v0.4 total. It includes failed attempts and unfinished runs.

## Missing cells

- replicated-ledger-sync / K_step_by_step
- replicated-ledger-sync / L_double_check
