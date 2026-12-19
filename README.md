# RPG Fight Simulator

A small Python combat simulator with a reusable engine and a file-backed demo.
It uses only the Python standard library.

## Requirements

- Python 3.7 or newer.

## Run

From the project directory:

```text
python fight_runner.py
```

The runner reads the sample roster in `fight_input.json`, runs one fight,
prints a concise JSON result, and overwrites `fight_summary.json`.
Verbose combat events are enabled by default and written to `fight_log.txt`.
The log groups events under turn headings and wraps long lines for readability.
Set `CAPTURE_LOGS` in `fight_runner.py` to `False` to skip capturing and writing
the verbose log; the concise summary is still produced.

Run the batch comparison separately:

```text
python rpgfightTestHarness.py
```

The roster counts and runs per roster are configured at the top of
`rpgfightTestHarness.py`. Batch runs use the demo generator and create input in
`player_metrics.json`.

Run the focused tests with:

```text
python -m unittest -v
```

## Player input

The JSON root is an object keyed by unique character name. Each player must
provide:

- `ATK`, `DEF`, and `PWR`: numeric combat stats (`ATK` must be an integer).
- `potions`: a non-negative integer assigned upstream.
- `LUCK`: a static percentage from `0` to `50`, in increments of `0.5`.

`LUCK` is validated and carried through fight results but is not used by combat
rules yet. `fight_input.json` is a sample of this schema. For integration, call
`fight_engine.load_player_metrics(path)` or pass an in-memory mapping directly
to `fight_engine.simulate_fight(...)`.

## Project files

- `fight_engine.py`: reusable fight rules, settings, JSON input loader, and
  result summarizer.
- `fight_settings.py`: shared default combat configuration for demo runners.
- `fight_batch.py`: random-data demo runs and batch aggregation helpers.
- `fight_runner.py`: file-backed single-fight demo runner.
- `rpgfightTestHarness.py`: batch comparison/reporting script.
- `player_stat_generator.py`: batch-demo random stats and upstream potion
  assignment; its generated LUCK value is static.
- `test_fight_engine.py`: focused combat and input-validation tests.
- `fight_input.json`: shareable sample player input.
- `fight_summary.json`: generated single-fight output; overwritten each run.
- `fight_log.txt`: generated verbose combat log when `CAPTURE_LOGS` is enabled.
- `LICENSE`: MIT License.

`player_metrics.json` and `entity_metrics.json` are generated or legacy data,
not required source files. `.gitignore` excludes these along with Python caches
and virtual environments.

## Sharing this project

The GitHub repository is public. Keep player names, stats, and other data
intended to remain private out of uploaded files. The MIT License in `LICENSE`
allows broad reuse while requiring the copyright and license notices to be
preserved; verify that its copyright holder is correct before sharing.


