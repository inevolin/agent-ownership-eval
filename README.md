# AI Coding Agent Prompts: Tested DOs and DON'Ts

Can extra rules in your prompt make an AI coding agent write cleaner code for the next developer, or do those extra rules just get in the way?

![AI coding agent prompts: tested DOs and DON'Ts](figures/hero_prompt_dos_and_donts.png)

## The short answer

We tested seven popular prompt styles on modern AI coding models (127 runs total across `grok-4.7` and `gpt-6.3-astra`).

- **What helped:** Telling the AI to make only the smallest change needed (and skip unrequested extras) made the next AI spend **about 25% less work** adding a new feature later, while passing 100% of tests.
- **What hurt:** Telling the AI to write extra defensive checks and safety code made its changes **3 times bigger** than needed and increased follow-up work by **28%**, with zero improvement in test scores.
- **What made no clear difference:** Telling the AI to "own the codebase", "pause and rethink when stuck", or follow strict ALL-CAPS rules did not beat a plain prompt.

## How the test works

![How the two-step maintainability test works](figures/how_the_test_works.png)

1. **Step 1 (Write the code):** An AI coding agent solves a real programming task using one of seven prompt styles, from a plain prompt to strict rules.
2. **Step 2 (Change the code later):** We hand the finished code to a brand-new AI with a plain prompt and ask it to add a new feature.
3. **What we measure:** If the first AI wrote messy or bloated code, the second AI has to read more, spend more tokens (AI work), or accidentally break old tests.

## DOs and DON'Ts for prompting modern coding models

Based on 63 paired runs on `grok-4.7` across 9 coding tasks (backed by 64 earlier runs on `gpt-6.3-astra`):

| Prompt style | What we told the AI | What happened in Step 2 | Verdict |
| --- | --- | --- | --- |
| **Minimal change** | Make only the smallest change needed. Do not add unrequested tests, docs, error handling, or refactoring. | Next AI used **24.8% fewer tokens**. All tests passed, zero old tests broken. | **DO** |
| **Defensive coding** | Add extra validation, edge-case checks, and safety code. | Initial code was **3x bigger** than needed. Next AI used **28.1% more tokens**. No better test score. | **DON'T** |
| **Plain prompt** | Just solve the task (no extra advice). | Clean starting point. All Step 2 tests passed. | **Baseline** |
| **Ownership** | Act like a long-term owner of this codebase. | No pass-rate gain over the plain prompt. | **No clear gain** |
| **Step back when stuck** | Pause and rethink your plan if tests fail. | No pass-rate gain over the plain prompt. | **No clear gain** |
| **Ownership + Step back** | Combine both rules above. | No pass-rate gain over the plain prompt. | **No clear gain** |
| **ALL-CAPS rules** | Follow strict `CRITICAL`, `ALWAYS`, and `NEVER` rules. | No pass-rate gain, and caused the only broken old test on `grok-4.7`. | **No clear gain** |

## Why this fits recent research

Our results line up with several late-2026 findings on AI coding agents:

- [Amazon (Dec 2026)](https://arxiv.org/abs/2612.04613) found that coding agents often write far more code than needed, and a short prompt banning unrequested extras cut bloat by 40%. Our test adds Step 2 and shows that restraint also saves about 25% of the work for the next developer or agent.
- [Anthropic (Dec 2026)](https://www.infoq.com/news/2026/12/anthropic-agent-harnesses/) cut over 80% of Claude Code's system prompt for newer models with no drop in coding quality, and warned that ALL-CAPS rules can cause modern models to overreact.
- [ETH Zurich (Sep 2026)](https://arxiv.org/html/2602.11988) and [NC State (Nov 2026)](https://mindmux.ai/blog/agents-md-is-not-a-decision-log) found that long or outdated repo instruction files often add cost without improving task success.

## Honest limits

- **One run per task:** Each prompt style ran once per task on `grok-4.7` (9 tasks) and `gpt-6.3-astra` (16 tasks, 4 styles). Treat this as strong early evidence, not a final law.
- **Small exploratory checks:** We also ran tiny checks on older or smaller models (`grok-4.20`, `gpt-5.4-nano`, `gpt-5.4-mini`), but those sample sizes are too small for conclusions.
- **Total API cost:** About USD 44 across all runs (USD 14.78 on xAI for v0.3 plus USD 28.96 for earlier runs).

## A living benchmark for every new model

With each new model release, we plan to re-run this same simple test suite. That way developers know what to keep, add, or delete from their prompts and `.md` context files (`AGENTS.md`, `CLAUDE.md`, and others).

## Bottom line

Modern AI coding models already know how to write working code. Piling on extra advice like "be defensive", "own the codebase", or shouting in ALL CAPS did not improve results and often made the code harder to change later. The one rule that clearly helped was telling the AI what **not** to add.

## Full data and how to run it

All exact statistical tables (p-values, confidence intervals, over-engineering scores, and raw logs) live in the reports below:

- [Full v0.3 statistical report](v03-results/report.md)
- [Earlier v0.2 report](v02-results/report.md) and [v0.1 pilot report](pilot-results/report.md)
- [Experiment plan (Preregistration)](PREREGISTRATION.md)
- [Contributing guide](CONTRIBUTING.md)

To run the benchmark yourself:

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT. Built by Ilja Nevolin ([nevolin.be](https://nevolin.be)).
