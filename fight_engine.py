"""Portable combat rules and tuning settings for RPG fights.

Pass player names and their ATK/DEF/PWR, upstream-assigned potion counts, and
static LUCK metrics to :func:`simulate_fight`. This module owns fight
calculations and outcomes; it does not generate player data.
"""

import json
import random
from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from statistics import median

__all__ = [
    "FightConfig",
    "load_player_metrics",
    "simulate_fight",
    "summarize_fight",
]


@dataclass(frozen=True)
class FightConfig:
    """Combat-balance settings; configure these values when creating a fight."""

    # Configure the reference roster size and the player's bonus attack damage.
    player_count: int = 6
    atk_multiplier: float = 0.3
    # Configure critical-hit frequency and damage.
    critical_hit_chance: float = 0.01
    critical_damage_multiplier: float = 15
    # Configure how boss health scales with the number of players.
    boss_health_scaling_exponent: float = 0.95
    # Configure boss damage on its initiative attack and player retaliation.
    boss_initiative_attack_multiplier: float = 1.4
    boss_retaliation_multiplier: float = 1
    # Configure the second-attack chance at the reference roster size.
    boss_second_attack_chance: float = 6 * 0.185
    # Configure the boss's potion chance; player potion counts come from input.
    boss_potion_chance: float = 0.5
    # Configure healing strength and whether potions may revive defeated players.
    potion_heal_fraction: float = 0.15
    potions_can_revive_players: bool = True

    def __post_init__(self):
        if self.player_count < 1:
            raise ValueError("player_count must be at least 1.")
        if not 0 <= self.critical_hit_chance <= 1:
            raise ValueError("critical_hit_chance must be between 0 and 1.")
        if self.critical_damage_multiplier <= 0:
            raise ValueError("critical_damage_multiplier must be greater than 0.")
        if not 0 < self.boss_health_scaling_exponent <= 1:
            raise ValueError(
                "boss_health_scaling_exponent must be greater than 0 and at most 1."
            )
        if self.boss_initiative_attack_multiplier < 0:
            raise ValueError("boss_initiative_attack_multiplier cannot be negative.")
        if self.boss_retaliation_multiplier < 0:
            raise ValueError("boss_retaliation_multiplier cannot be negative.")
        if not 0 <= self.boss_potion_chance <= 1:
            raise ValueError("boss_potion_chance must be between 0 and 1.")


def _validate_player_metrics(player_metrics):
    if not isinstance(player_metrics, Mapping) or not player_metrics:
        raise ValueError("player_metrics must be a non-empty mapping.")

    required_metrics = {"ATK", "DEF", "PWR", "potions", "LUCK"}
    for player_name, metrics in player_metrics.items():
        if not isinstance(player_name, str) or not player_name.strip():
            raise ValueError("Player metric keys must be non-empty names.")
        if not isinstance(metrics, Mapping):
            raise ValueError(
                f"Metrics for player {player_name!r} must be a mapping."
            )

        missing_metrics = required_metrics - metrics.keys()
        if missing_metrics:
            missing = ", ".join(sorted(missing_metrics))
            raise ValueError(
                f"Player {player_name!r} is missing required metrics: {missing}."
            )

        potion_count = metrics["potions"]
        if (
            isinstance(potion_count, bool)
            or not isinstance(potion_count, int)
            or potion_count < 0
        ):
            raise ValueError(
                f"Player {player_name!r} potions must be a non-negative integer."
            )

        luck = metrics["LUCK"]
        if (
            isinstance(luck, bool)
            or not isinstance(luck, (int, float))
            or not 0 <= luck <= 50
            or not isfinite(luck)
            or (luck * 2) % 1 != 0
        ):
            raise ValueError(
                f"Player {player_name!r} LUCK must be between 0 and 50 "
                "in increments of 0.5."
            )


def load_player_metrics(file_path):
    """FILE-INPUT ADAPTER: load named player metrics from a JSON file.

    The JSON root must be an object whose keys are player names and whose
    values include ATK, DEF, PWR, upstream-assigned ``potions``, and ``LUCK``.
    File creation and cleanup remain the caller's responsibility.
    """
    with Path(file_path).open("r", encoding="utf-8") as file:
        player_metrics = json.load(file)

    _validate_player_metrics(player_metrics)
    return player_metrics


def simulate_fight(player_metrics, config=None, capture_logs=False, rng=None):
    """Simulate one fight and return its outcome and final combat metrics.

    ``player_metrics`` maps each unique player name to ``ATK``, ``DEF``, ``PWR``,
    non-negative integer ``potions``, and ``LUCK`` (0 through 50 in 0.5 steps).
    Names are preserved and LUCK is carried through but not used in combat yet.
    Supply a ``random.Random``-compatible object as ``rng`` to control randomness.
    Player input mappings are copied and are not modified.

    Set ``capture_logs`` to include human-readable events in ``combat_log``.
    Combat rules and result data are independent of any file or console I/O.
    """
    _validate_player_metrics(player_metrics)

    config = FightConfig() if config is None else config
    rng = random if rng is None else rng

    player_names = list(player_metrics)
    players = {name: dict(metrics) for name, metrics in player_metrics.items()}

    base_second_attack_chance = (
        config.boss_second_attack_chance
        * len(player_names)
        / config.player_count
    )

    # FIGHT LOGIC: derive the boss's shared stats from the supplied player roster.
    # Keep the generated boss key distinct even if a player happens to be named BOSS.
    boss_name = "BOSS"
    suffix = 2
    while boss_name in players:
        boss_name = f"BOSS #{suffix}"
        suffix += 1
    entity_metrics = {boss_name: {}}
    entity_metrics.update(players)
    entity_metrics[boss_name] = {
        metric: sum(player[metric] for player in players.values())
        for metric in ("ATK", "DEF", "PWR")
    }
    median_player_pwr = median(player["PWR"] for player in players.values())
    base_boss_pwr = (
        median_player_pwr
        * len(player_names) ** config.boss_health_scaling_exponent
        / 1.15
    )
    entity_metrics[boss_name]["PWR"] = 2 * base_boss_pwr
    effective_boss_atk = entity_metrics[boss_name]["ATK"] / len(player_names)
    effective_boss_def = entity_metrics[boss_name]["DEF"] / len(player_names)

    # FIGHT LOGIC: player potion counts are accepted from upstream input as-is.
    # The boss's potion count remains engine-controlled.
    entity_metrics[boss_name]["potions"] = (
        rng.randint(1, 5) if rng.random() < config.boss_potion_chance else 0
    )

    # FIGHT LOGIC: roll initiative before combat starts.
    for entity in entity_metrics.values():
        entity["initiative"] = rng.randint(1, 20)

    initiative_order = sorted(
        entity_metrics,
        key=lambda entity_name: entity_metrics[entity_name]["initiative"],
        reverse=True,
    )
    remaining_players = [
        entity_name for entity_name in initiative_order if entity_name in player_names
    ]
    initial_player_metrics = {
        player_name: dict(entity_metrics[player_name])
        for player_name in player_names
    }
    initial_player_pwr = {
        player_name: entity_metrics[player_name]["PWR"]
        for player_name in player_names
    }
    boss_metrics = entity_metrics[boss_name]
    initial_boss_pwr = boss_metrics["PWR"]

    # FIGHT LOGIC: initialize counters returned with the fight outcome.
    second_attack_count = 0
    potion_use_counts = {"players": 0, "boss": 0}
    # LOGGING-SPECIFIC: event text is optional and kept separate from fight results.
    combat_log = []

    # LOGGING-SPECIFIC: format entity details for human-readable combat events.
    def format_entity_stats(entity_name):
        stats = entity_metrics[entity_name]
        effective_boss_stats = ""
        if entity_name == boss_name:
            effective_boss_stats = (
                f", effective ATK={effective_boss_atk:.2f}, "
                f"effective DEF={effective_boss_def:.2f}"
            )
        return (
            f"{entity_name} stats "
            f"(ATK={stats['ATK']}, DEF={stats['DEF']}, PWR={stats['PWR']:.2f}, "
            f"potions={stats['potions']}{effective_boss_stats})"
        )

    # LOGGING-SPECIFIC: collect events only when requested by the caller.
    def record_event(entity_name, event):
        if capture_logs:
            combat_log.append((entity_name, event))

    # FIGHT LOGIC: calculate damage after defense using the existing combat formula.
    def damage_after_defense(raw_damage, attacker_atk, defender_def):
        return raw_damage * attacker_atk / (attacker_atk + defender_def)

    def roll_boss_attack():
        return rng.uniform(1, effective_boss_atk)

    # FIGHT LOGIC: resolve the boss's initiative attack against a living player.
    def boss_attack_player(turn_number, attack_name, prioritize_highest_pwr=False):
        if prioritize_highest_pwr:
            # FIGHT LOGIC: pick from survivors with the highest current PWR.
            highest_pwr = max(
                entity_metrics[name]["PWR"] for name in remaining_players
            )
            target_candidates = [
                name
                for name in remaining_players
                if entity_metrics[name]["PWR"] == highest_pwr
            ]
            if len(target_candidates) == 1:
                target_name = target_candidates[0]
            else:
                # Ties are random so initiative order does not bias targeting.
                target_index = rng.randint(1, len(target_candidates))
                target_name = target_candidates[target_index - 1]
        else:
            target_index = rng.randint(1, len(remaining_players))
            target_name = remaining_players[target_index - 1]
        target_metrics = entity_metrics[target_name]
        boss_attack_roll = roll_boss_attack()
        target_pwr_before = target_metrics["PWR"]
        damage_taken = damage_after_defense(
            boss_attack_roll,
            effective_boss_atk,
            target_metrics["DEF"],
        ) * config.boss_initiative_attack_multiplier
        target_metrics["PWR"] = max(0, target_metrics["PWR"] - damage_taken)
        damage_taken = target_pwr_before - target_metrics["PWR"]
        record_event(
            boss_name,
            f"Turn {turn_number}: {boss_name}'s {attack_name} dealt {damage_taken:.2f} PWR "
            f"damage to {target_name} (target PWR {target_pwr_before:.2f} -> "
            f"{target_metrics['PWR']:.2f}; boss ATK roll={boss_attack_roll:.2f}, "
            f"multiplier={config.boss_initiative_attack_multiplier:.2f}). "
            f"{format_entity_stats(boss_name)}; {format_entity_stats(target_name)}.",
        )
        if target_metrics["PWR"] <= 0:
            remaining_players.remove(target_name)
            record_event(
                target_name,
                f"Turn {turn_number}: {target_name} was taken out and removed from list2. "
                f"{format_entity_stats(target_name)}.",
            )

    # FIGHT LOGIC: heal the most-injured eligible player and restore initiative order.
    def use_player_potion(turn_number, potion_user):
        user_metrics = entity_metrics[potion_user]
        if user_metrics["potions"] == 0:
            return

        eligible_players = (
            player_names if config.potions_can_revive_players else remaining_players
        )
        injured_players = [
            player_name
            for player_name in eligible_players
            if entity_metrics[player_name]["PWR"] < initial_player_pwr[player_name]
        ]
        if not injured_players:
            return

        target_name = min(
            injured_players,
            key=lambda player_name: (
                entity_metrics[player_name]["PWR"] / initial_player_pwr[player_name]
            ),
        )
        target_metrics = entity_metrics[target_name]
        target_pwr_before = target_metrics["PWR"]
        target_metrics["PWR"] = min(
            initial_player_pwr[target_name],
            target_pwr_before
            + initial_player_pwr[target_name] * config.potion_heal_fraction,
        )
        user_metrics["potions"] -= 1
        potion_use_counts["players"] += 1

        if target_name not in remaining_players and target_metrics["PWR"] > 0:
            remaining_players.append(target_name)
            remaining_players.sort(key=initiative_order.index)
        amount_restored = target_metrics["PWR"] - target_pwr_before
        record_event(
            potion_user,
            f"Turn {turn_number}: {potion_user} used a potion on {target_name}, "
            f"restoring {amount_restored:.2f} PWR "
            f"({target_pwr_before:.2f} -> {target_metrics['PWR']:.2f}; "
            f"{user_metrics['potions']} potions remaining). "
            f"{format_entity_stats(potion_user)}; {format_entity_stats(target_name)}.",
        )

    # FIGHT LOGIC: allow the boss to spend a potion after its initiative attacks.
    def use_boss_potion(turn_number):
        if (
            boss_metrics["potions"] == 0
            or boss_metrics["PWR"] >= initial_boss_pwr
        ):
            return

        boss_pwr_before = boss_metrics["PWR"]
        boss_metrics["PWR"] = min(
            initial_boss_pwr,
            boss_pwr_before + initial_boss_pwr * config.potion_heal_fraction,
        )
        boss_metrics["potions"] -= 1
        potion_use_counts["boss"] += 1
        amount_restored = boss_metrics["PWR"] - boss_pwr_before
        record_event(
            boss_name,
            f"Turn {turn_number}: {boss_name} used a potion and restored "
            f"{amount_restored:.2f} PWR "
            f"({boss_pwr_before:.2f} -> {boss_metrics['PWR']:.2f}; "
            f"{boss_metrics['potions']} potions remaining). "
            f"{format_entity_stats(boss_name)}.",
        )

    # FIGHT LOGIC: advance initiative turns until either the boss or all players fall.
    turn_index = 0
    turn_number = 0
    while boss_metrics["PWR"] > 0 and remaining_players:
        entity_name = initiative_order[turn_index]
        turn_index = (turn_index + 1) % len(initiative_order)
        if entity_name != boss_name and entity_name not in remaining_players:
            continue

        turn_number += 1
        if entity_name == boss_name:
            boss_attack_player(turn_number, "first attack")
            if remaining_players:
                remaining_player_count = len(remaining_players)
                if remaining_player_count <= 2:
                    second_attack_chance = 1.0
                else:
                    second_attack_chance = max(
                        0.0,
                        min(
                            1.0,
                            base_second_attack_chance
                            * len(player_names)
                            / remaining_player_count,
                        ),
                    )
                if rng.random() < second_attack_chance:
                    second_attack_count += 1
                    record_event(
                        boss_name,
                        f"Turn {turn_number}: {boss_name} triggered a second attack "
                        f"({second_attack_chance:.1%} chance with "
                        f"{len(remaining_players)} players remaining).",
                    )
                    boss_attack_player(
                        turn_number,
                        "second attack",
                        prioritize_highest_pwr=True,
                    )
                else:
                    record_event(
                        boss_name,
                        f"Turn {turn_number}: {boss_name} did not trigger a second attack "
                        f"({second_attack_chance:.1%} chance with "
                        f"{len(remaining_players)} players remaining). "
                        f"{format_entity_stats(boss_name)}.",
                    )
            if remaining_players:
                use_boss_potion(turn_number)
            continue

        # FIGHT LOGIC: calculate a player's attack and apply critical-hit damage.
        current_player = entity_metrics[entity_name]
        player_attack_roll = rng.randint(1, current_player["ATK"])
        player_attack_bonus = current_player["ATK"] * config.atk_multiplier
        raw_player_attack = player_attack_roll + player_attack_bonus
        player_attack_after_defense = damage_after_defense(
            raw_player_attack,
            current_player["ATK"],
            effective_boss_def,
        )
        critical_hit = rng.random() < config.critical_hit_chance
        critical_multiplier = (
            config.critical_damage_multiplier if critical_hit else 1
        )
        total_player_attack = player_attack_after_defense * critical_multiplier
        boss_pwr_before = boss_metrics["PWR"]
        boss_metrics["PWR"] = max(0, boss_metrics["PWR"] - total_player_attack)
        damage_dealt = boss_pwr_before - boss_metrics["PWR"]
        critical_message = (
            f" CRITICAL HIT! x{config.critical_damage_multiplier:g}."
            if critical_hit
            else ""
        )
        record_event(
            entity_name,
            f"Turn {turn_number}: {entity_name} attack roll {player_attack_roll} + "
            f"ATK bonus {player_attack_bonus:.2f} produced {raw_player_attack:.2f} "
            f"raw damage, reduced by {boss_name} DEF to "
            f"{player_attack_after_defense:.2f}.{critical_message} "
            f"Dealt {damage_dealt:.2f} damage "
            f"to {boss_name} PWR (remaining: {boss_metrics['PWR']:.2f}; "
            f"player PWR: {current_player['PWR']:.2f}). "
            f"{format_entity_stats(entity_name)}; {format_entity_stats(boss_name)}.",
        )
        if boss_metrics["PWR"] <= 0:
            record_event(
                boss_name,
                f"Turn {turn_number}: {boss_name} was defeated; combat ended. "
                f"{format_entity_stats(boss_name)}.",
            )
            break

        use_player_potion(turn_number, entity_name)

        # FIGHT LOGIC: resolve the boss's retaliation after the player's action.
        boss_attack_roll = roll_boss_attack()
        player_pwr_before = current_player["PWR"]
        damage_taken = damage_after_defense(
            boss_attack_roll,
            effective_boss_atk,
            current_player["DEF"],
        ) * config.boss_retaliation_multiplier
        current_player["PWR"] = max(0, current_player["PWR"] - damage_taken)
        damage_taken = player_pwr_before - current_player["PWR"]
        record_event(
            boss_name,
            f"Turn {turn_number}: {boss_name}'s retaliation dealt {damage_taken:.2f} "
            f"PWR damage to {entity_name} (player PWR {player_pwr_before:.2f} -> "
            f"{current_player['PWR']:.2f}; boss ATK roll={boss_attack_roll:.2f}, "
            f"multiplier={config.boss_retaliation_multiplier:.2f}). "
            f"{format_entity_stats(boss_name)}; {format_entity_stats(entity_name)}.",
        )
        if current_player["PWR"] <= 0:
            remaining_players.remove(entity_name)
            record_event(
                entity_name,
                f"Turn {turn_number}: {entity_name} was taken out and removed from list2. "
                f"{format_entity_stats(entity_name)}.",
            )

    # FIGHT LOGIC: summarize the terminal state without printing or persisting it.
    defeated_players = [name for name in player_names if name not in remaining_players]
    return {
        "entity_metrics": entity_metrics,
        "boss_name": boss_name,
        "player_names": player_names,
        "initial_player_metrics": initial_player_metrics,
        "initial_player_pwr": initial_player_pwr,
        "initiative_order": initiative_order,
        "remaining_players": remaining_players,
        "defeated_players": defeated_players,
        "initial_boss_pwr": initial_boss_pwr,
        "boss_won": boss_metrics["PWR"] > 0 and not remaining_players,
        "all_players_survived": len(remaining_players) == len(player_names),
        "second_attack_count": second_attack_count,
        "player_potions_used": potion_use_counts["players"],
        "boss_potions_used": potion_use_counts["boss"],
        "turns_taken": turn_number,
        "combat_log": combat_log,
    }


def summarize_fight(result):
    """Return only the requested player lists and the boss's starting/final PWR."""
    boss_metrics = result["entity_metrics"][result["boss_name"]]
    return {
        "defeated_players": list(result["defeated_players"]),
        "remaining_players": list(result["remaining_players"]),
        "boss_starting_pwr": result["initial_boss_pwr"],
        "boss_ending_pwr": boss_metrics["PWR"],
    }
