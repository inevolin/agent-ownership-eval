# Contributing

Run the local checks before opening a pull request:

```bash
.venv/bin/ownership-eval validate-tasks
.venv/bin/pytest
```

Do not commit API keys, raw private data, or generated results.
Keep live results separate from mock results.

## Add a coding task

1. Create ```tasks/<tier>/<slug>/```, where tier is ```easy```, ```medium```, ```hard```, or ```brutal```.
2. Write ```task.yaml``` with ```id```, ```tier```, ```title```, ```problem_statement```,
   ```round2_problem_statement```, ```max_steps```, and ```timeout_sec```. The id must equal the directory name.
3. Put a multi-file Python package and ```tests/visible/test_*.py``` in ```repo/```.
4. Put Round 1 tests in ```hidden_tests/test_hidden_*.py```.
5. Put Round 2 tests in ```round2_hidden_tests/test_round2_*.py```.
6. Put changed reference files in ```reference/``` and ```reference_round2/```,
   using paths relative to the repository root. Round 2 reference files are applied on top of Round 1 reference files.
7. Run ```ownership-eval validate-tasks --task <slug>```.

The starter must fail visible tests through normal test failures.
Reference solutions must pass all applicable tests in both rounds.
Use only the Python standard library and pytest. Avoid real network calls and uncontrolled timing.
Never place hidden tests or reference solutions inside ```repo/```.

## Add a business-assistant task

Use the same directory structure. Represent the business workflow as a small Python package,
for example expense approval, appointment scheduling, or customer support routing.
Describe the business rules in ```problem_statement``` and use synthetic data.
Put ordinary cases in visible tests and policy violations, missing data, and boundary cases in hidden tests.
Write a follow-up business rule for Round 2.
The current harness evaluates executable Python tasks, so encode the expected business outcome as tests.

## Add a drive or emotion condition

Copy ```conditions/C_affective.yaml``` to a new YAML file in ```conditions/```.
Set a unique ```id```, edit ```prompt```, and configure ```ownership``` and ```affective```.
The affective settings control the frustration threshold, failure threshold, and number of recovery reads.

For a different controller, add a Python class with ```observe(event)``` and ```instruction()``` methods.
Set ```affective.plugin``` to ```package.module:ClassName```.
The class constructor receives the remaining affective configuration.
Return structured state from ```observe``` so the trajectory can record it.

Run the new condition together with baseline:

```bash
.venv/bin/ownership-eval run --mock --condition A_baseline --condition my_condition --results results/custom
```

New conditions are exploratory additions to the frozen v0.1 pilot.

## Add a base model or judge model

Add an entry to ```harness/pricing.yaml```:

```yaml
deepseek/my-model:
  input: 0.30
  output: 1.20
  cached_input: 0.006
```

Prices are USD per million tokens. Use current official prices.
Supported providers are ```openai```, ```deepseek```, ```xai```, and ```gemini```.
To add another provider, extend the provider mapping and request handling in ```harness/providers.py```,
and add mocked transport tests.

Select the base model with ```run --model provider/model```.
Select judges with ```judge --judges provider/model provider/other-model```.
Judges must be two different models. Prefer different providers to reduce shared bias.
