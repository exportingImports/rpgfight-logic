"""Batch simulation helpers for the random-data demo and test harness."""

import player_stat_generator
from fight_engine import load_player_metrics, simulate_fight
from fight_settings import FIGHT_CONFIG

PLAYER_COUNT = FIGHT_CONFIG.player_count


def simulate_run(capture_logs=False, player_count=PLAYER_COUNT):
    """Run one demo fight using stats generated into the demo metrics file."""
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
