"""File-backed single-fight runner for the portable fight engine.

Runs one fight from ``fight_input.json``, prints/overwrites a concise
``fight_summary.json`` report, and optionally writes ``fight_log.txt``.
Batch helpers are in ``fight_batch.py``.
"""

import json
from pathlib import Path

from fight_engine import (
    load_player_metrics,
    simulate_fight,
    summarize_fight,
)
from fight_settings import FIGHT_CONFIG

# CONFIGURE HERE: select the precomputed roster file for the next standalone fight.
FIGHT_INPUT_FILE = Path(__file__).with_name("fight_input.json")
# CONFIGURE HERE: choose where the latest concise fight result is overwritten.
FIGHT_SUMMARY_FILE = Path(__file__).with_name("fight_summary.json")
# CONFIGURE HERE: choose whether verbose combat events are captured and saved.
CAPTURE_LOGS = True
# CONFIGURE HERE: choose where the latest verbose combat log is overwritten.
FIGHT_LOG_FILE = Path(__file__).with_name("fight_log.txt")


def main():
    player_metrics = load_player_metrics(FIGHT_INPUT_FILE)
    result = simulate_fight(
        player_metrics,
        config=FIGHT_CONFIG,
        capture_logs=CAPTURE_LOGS,
    )
    summary = summarize_fight(result)

    # OUTPUT-SPECIFIC: overwrite the reusable file with this run's concise result.
    with FIGHT_SUMMARY_FILE.open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)
        file.write("\n")

    # LOGGING-SPECIFIC: persist verbose events only when capture is enabled.
    if CAPTURE_LOGS:
        with FIGHT_LOG_FILE.open("w", encoding="utf-8") as file:
            for entity_name, event in result["combat_log"]:
                file.write(f"[{entity_name}] {event}\n")

    # OUTPUT-SPECIFIC: print the same four-field JSON object to the terminal.
    print(json.dumps(summary, indent=4))


if __name__ == "__main__":
    main()
