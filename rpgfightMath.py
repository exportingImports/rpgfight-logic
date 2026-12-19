"""File-backed demo runner for the portable fight engine.

Runs one fight from ``fight_input.json`` and prints/overwrites a concise
``fight_summary.json`` report. Batch helpers remain available to the harness.
"""

import json
from pathlib import Path

import player_stat_generator
from fight_engine import (
    FightConfig,
    load_player_metrics,
    simulate_fight,
    summarize_fight,
)

# CONFIGURE HERE: use FightConfig fields in fight_engine.py to tune combat rules.
FIGHT_CONFIG = FightConfig()
PLAYER_COUNT = FIGHT_CONFIG.player_count

# CONFIGURE HERE: select the precomputed roster file for the next standalone fight.
FIGHT_INPUT_FILE = Path(__file__).with_name("fight_input.json")
# CONFIGURE HERE: choose where the latest concise fight result is overwritten.
FIGHT_SUMMARY_FILE = Path(__file__).with_name("fight_summary.json")


def simulate_run(capture_logs=False, player_count=PLAYER_COUNT):
    """Run a demo batch fight using stats generated into the demo metrics file."""
    player_stat_generator.write_player_stats(player_count)
    player_metrics = load_player_metrics(
        player_stat_generator.PLAYER_METRICS_FILE
    )
    return simulate_fight(
        player_metrics,
        config=FIGHT_CONFIG,
        capture_logs=capture_logs,
    )


def run_batch(player_count, run_count):
    if not 1 <= player_count <= 1031:
        raise ValueError("player_count must be between 1 and 1031.")
    if run_count < 1:
        raise ValueError("run_count must be at least 1.")

    boss_wins = 0
    all_players_survived_count = 0
    total_players_defeated = 0
    total_second_attacks = 0
    total_player_potions_used = 0
    total_boss_potions_used = 0
    total_turns = 0
    total_highest_player_pwr = 0
    total_lowest_player_pwr = 0

    for _ in range(run_count):
        result = simulate_run(capture_logs=False, player_count=player_count)
        player_pwrs = list(result["initial_player_pwr"].values())
        boss_wins += result["boss_won"]
        all_players_survived_count += result["all_players_survived"]
        total_players_defeated += len(result["defeated_players"])
        total_second_attacks += result["second_attack_count"]
        total_player_potions_used += result["player_potions_used"]
        total_boss_potions_used += result["boss_potions_used"]
        total_turns += result["turns_taken"]
        total_highest_player_pwr += max(player_pwrs)
        total_lowest_player_pwr += min(player_pwrs)

    return {
        "player_count": player_count,
        "run_count": run_count,
        "average_highest_player_pwr": total_highest_player_pwr / run_count,
        "average_lowest_player_pwr": total_lowest_player_pwr / run_count,
        "average_turns": total_turns / run_count,
        "player_potions_used": total_player_potions_used,
        "boss_potions_used": total_boss_potions_used,
        "boss_wins": boss_wins,
        "player_wins": run_count - boss_wins,
        "all_players_survived": all_players_survived_count,
        "average_players_defeated": total_players_defeated / run_count,
        "total_second_attacks": total_second_attacks,
    }


def main():
    player_metrics = load_player_metrics(FIGHT_INPUT_FILE)
    result = simulate_fight(
        player_metrics,
        config=FIGHT_CONFIG,
        capture_logs=False,
    )
    summary = summarize_fight(result)

    # OUTPUT-SPECIFIC: overwrite the reusable file with this run's concise result.
    with FIGHT_SUMMARY_FILE.open("w", encoding="utf-8") as file:
        json.dump(summary, file, indent=4)
        file.write("\n")

    # OUTPUT-SPECIFIC: print the same four-field JSON object to the terminal.
    print(json.dumps(summary, indent=4))


if __name__ == "__main__":
    main()
