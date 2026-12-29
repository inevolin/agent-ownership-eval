# AI Coding Agent Prompts: Tested DOs and DON'Ts

Do the extra rules you add to your prompt make an AI coding agent better or worse?

![AI coding agent prompts: tested DOs and DON'Ts](figures/hero_prompt_dos_and_donts.png)

## What we test

We give an AI coding agent a normal prompt, such as "Fix this bug".

Then we run the same task with one extra instruction, for example "Please don't make mistakes."

We compare the two results to see if things get better, get worse, or stay the same.

## Results

The table below is based on grok-4.7 solving 9 coding tasks. Some long instructions are shortened here. The [prompt files](conditions/) contain the full text.

| If you add this to your prompt | Example line | Result |
| --- | --- | --- |
| Make only the smallest change needed | "Make the minimal change needed to solve the problem. Do not add tests, documentation, ..." | **Helped**: the next AI needed about 25% less work |
| Add extra checks and safety code | "Validate all inputs, guard every edge case defensively, and add clear docstrings ..." | **Hurt**: code changes were about 3 times bigger, and the next AI needed 28% more work |
| Act like the owner of the code | "You maintain this codebase for the next year and live with every shortcut you ship." | **No difference** |
| Stop and rethink when stuck | "Stop repeating the current approach. Re-read the requirements ..." (sent only when stuck) | **No difference** |
| Act like the owner and rethink when stuck | "You maintain this codebase for the next year ..." plus "Stop repeating the current approach. ..." | **No difference** |
| Use strict rules in ALL CAPS | "CRITICAL: You MUST follow these rules. ALWAYS ... NEVER ..." | **No difference**: this was also the only style that broke an old test |
| Ask the AI to avoid mistakes | "Please don't make mistakes." | **Not tested yet** |
| Say please | "Please solve this task." | **Not tested yet** |
| Say thank you | "Thank you!" | **Not tested yet** |
| Ask the AI to think step by step | "Take a deep breath and think step by step." | **Not tested yet** |
| Ask the AI to check its work | "Double-check your work before you finish." | **Not tested yet** |

## How we measure better or worse

![How the two-step test works](figures/how_the_test_works.png)

- **Tests:** Does the code work, both at first and after a fresh AI adds a new feature?
- **Follow-up work:** How much text does that fresh AI read and write to add the new feature? More text means more work and more cost.
- **Code size:** How many lines of code did the first AI change?

## How sure are we

- We ran each instruction once per task: 9 tasks on grok-4.7, plus 16 tasks on gpt-6.3-astra for 4 of the prompt styles.
- We mark a result **Helped** or **Hurt** only when a statistical test shows that the difference is unlikely to be due to chance. **No difference** means we did not find a clear difference, not that the instruction can never matter.
- We will fill in the **Not tested yet** rows after we run those tests.

## A living benchmark

We plan to run this test again whenever a new AI model comes out. This will show you what to keep or delete from your prompts and instruction files such as AGENTS.md and CLAUDE.md.

## Full data and how to run it

- Reports: [latest results](v03-results/report.md), [earlier results](v02-results/report.md), [first trial](pilot-results/report.md)
- [Experiment plan](PREREGISTRATION.md), [related research](docs/background.md), [how to contribute](CONTRIBUTING.md)

To install the project and run its local tests without calling any AI model:

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT. Built by Ilja Nevolin ([nevolin.be](https://nevolin.be)).
