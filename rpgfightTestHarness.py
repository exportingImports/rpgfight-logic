"""Batch-test the fight simulator across configured roster sizes.

Collects win rates and combat statistics, then prints a comparison table.
"""

import player_stat_generator
import rpgfightMath as simulator

# CONFIGURE HERE: select the roster sizes included in this comparison.
PLAYER_COUNTS_TO_TEST = range(1, 7)
# CONFIGURE HERE: set how many simulations to run for each player count.
RUNS_PER_PLAYER_COUNT = 1000


def format_win_rate(summary, count_name):
    wins = summary[count_name]
    return f"{wins} ({wins / summary['run_count']:.1%})"


def format_table_row(row, column_widths):
    print(
        "| "
        + " | ".join(
            cell.ljust(column_widths[index])
            for index, cell in enumerate(row)
        )
        + " |"
    )


def format_full_roster_second_attack_chance(player_count):
    if player_count <= 2:
        return "100% (guaranteed)"

    base_chance = (
        simulator.FIGHT_CONFIG.boss_second_attack_chance
        * player_count
        / simulator.FIGHT_CONFIG.player_count
    )
    return f"{max(0.0, min(1.0, base_chance)):.1%}"


def print_comparison_table(summaries):
    headers = ["Result"] + [
        f"{summary['player_count']} player"
        f"{'s' if summary['player_count'] != 1 else ''}"
        for summary in summaries
    ]
    rows = [
        ["Players per run"] + [str(summary["player_count"]) for summary in summaries],
        ["Average highest starting player PWR per group"]
        + [f"{summary['average_highest_player_pwr']:.2f}" for summary in summaries],
        ["Average lowest starting player PWR per group"]
        + [f"{summary['average_lowest_player_pwr']:.2f}" for summary in summaries],
        ["Average turns per run"]
        + [f"{summary['average_turns']:.2f}" for summary in summaries],
        ["Player potions used"]
        + [str(summary["player_potions_used"]) for summary in summaries],
        ["BOSS potions used"]
        + [str(summary["boss_potions_used"]) for summary in summaries],
        ["BOSS wins"]
        + [format_win_rate(summary, "boss_wins") for summary in summaries],
        ["Player wins"]
        + [format_win_rate(summary, "player_wins") for summary in summaries],
        ["All players survived"]
        + [format_win_rate(summary, "all_players_survived") for summary in summaries],
        ["Average players defeated per run"]
        + [f"{summary['average_players_defeated']:.2f}" for summary in summaries],
        ["Total BOSS second attacks"]
        + [str(summary["total_second_attacks"]) for summary in summaries],
    ]

    configuration_rows = [
        ["Runs per player count"]
        + [f"{RUNS_PER_PLAYER_COUNT:,}" for _ in summaries],
        ["Reference player count setting"]
        + [str(simulator.FIGHT_CONFIG.player_count) for _ in summaries],
        ["Player stat range"]
        + [
            f"{player_stat_generator.PLAYER_STAT_RANGE.start}-"
            f"{player_stat_generator.PLAYER_STAT_RANGE.stop - 1}"
            for _ in summaries
        ],
        ["Player PWR multiplier"]
        + [f"{player_stat_generator.PLAYER_PWR_MULTIPLIER:g}x" for _ in summaries],
        ["ATK damage bonus multiplier"]
        + [f"{simulator.FIGHT_CONFIG.atk_multiplier:g}" for _ in summaries],
        ["Critical hit chance"]
        + [f"{simulator.FIGHT_CONFIG.critical_hit_chance:.1%}" for _ in summaries],
        ["Critical damage multiplier"]
        + [
            f"{simulator.FIGHT_CONFIG.critical_damage_multiplier:g}x"
            for _ in summaries
        ],
        ["Boss health scaling exponent"]
        + [
            f"{simulator.FIGHT_CONFIG.boss_health_scaling_exponent:g}"
            for _ in summaries
        ],
        ["Boss initiative attack multiplier"]
        + [
            f"{simulator.FIGHT_CONFIG.boss_initiative_attack_multiplier:g}"
            for _ in summaries
        ],
        ["Boss retaliation multiplier"]
        + [
            f"{simulator.FIGHT_CONFIG.boss_retaliation_multiplier:g}"
            for _ in summaries
        ],
        ["Configured boss second-attack chance"]
        + [
            f"{simulator.FIGHT_CONFIG.boss_second_attack_chance:.1%}"
            for _ in summaries
        ],
        ["Effective second-attack chance at full roster"]
        + [
            format_full_roster_second_attack_chance(summary["player_count"])
            for summary in summaries
        ],
        ["Demo player potion chance"]
        + [f"{player_stat_generator.PLAYER_POTION_CHANCE:.1%}" for _ in summaries],
        ["Demo player potion count range"]
        + [
            f"{player_stat_generator.PLAYER_POTION_COUNT_RANGE.start}-"
            f"{player_stat_generator.PLAYER_POTION_COUNT_RANGE.stop - 1}"
            for _ in summaries
        ],
        ["Demo player LUCK"]
        + [
            f"{player_stat_generator.PLAYER_LUCK:g}% (static)"
            for _ in summaries
        ],
        ["Allowed LUCK values"]
        + ["0%-50% in 0.5% increments" for _ in summaries],
        ["Boss potion chance"]
        + [f"{simulator.FIGHT_CONFIG.boss_potion_chance:.1%}" for _ in summaries],
        ["Potion healing fraction"]
        + [f"{simulator.FIGHT_CONFIG.potion_heal_fraction:.1%}" for _ in summaries],
        ["Potions can revive players"]
        + [
            "Yes" if simulator.FIGHT_CONFIG.potions_can_revive_players else "No"
            for _ in summaries
        ],
    ]
    column_widths = [
        max(
            len(row[column_index])
            for row in [headers] + rows + configuration_rows
        )
        for column_index in range(len(headers))
    ]
    horizontal_border = "+-" + "-+-".join(
        "-" * column_width for column_width in column_widths
    ) + "-+"

    print(f"Results from {RUNS_PER_PLAYER_COUNT:,} runs per player count:")
    print(horizontal_border)
    format_table_row(headers, column_widths)
    print(horizontal_border)
    for row in rows:
        format_table_row(row, column_widths)
    print(horizontal_border)
    format_table_row(["Configuration"] + [""] * len(summaries), column_widths)
    print(horizontal_border)
    for row in configuration_rows:
        format_table_row(row, column_widths)
    print(horizontal_border)


def main():
    if RUNS_PER_PLAYER_COUNT < 1:
        raise ValueError("RUNS_PER_PLAYER_COUNT must be at least 1.")

    summaries = []
    for player_count in PLAYER_COUNTS_TO_TEST:
        print(
            f"Running {RUNS_PER_PLAYER_COUNT:,} simulations "
            f"with {player_count} player(s)...",
            flush=True,
        )
        summaries.append(
            simulator.run_batch(player_count, RUNS_PER_PLAYER_COUNT)
        )
    print_comparison_table(summaries)


if __name__ == "__main__":
    main()
