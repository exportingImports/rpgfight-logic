"""Focused tests for boss second-attack target selection."""

import copy
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fight_engine import FightConfig, load_player_metrics, simulate_fight
import fight_runner


class ScriptedRandom:
    def __init__(self, first_target_index, tied_target_index=1):
        self._initiative_rolls = iter((20, 10, 9, 8))
        self._first_target_index = first_target_index
        self._tied_target_index = tied_target_index
        self._first_target_selected = False

    def random(self):
        return 0

    def randint(self, start, stop):
        if (start, stop) == (1, 20):
            return next(self._initiative_rolls)
        if (start, stop) == (1, 3) and not self._first_target_selected:
            self._first_target_selected = True
            return self._first_target_index
        if stop > 20:
            return stop
        return min(self._tied_target_index, stop)

    def uniform(self, start, stop):
        return stop


def build_config(boss_initiative_attack_multiplier):
    return FightConfig(
        player_count=3,
        critical_hit_chance=0,
        boss_health_scaling_exponent=0.01,
        boss_initiative_attack_multiplier=boss_initiative_attack_multiplier,
        boss_retaliation_multiplier=0,
        boss_second_attack_chance=1,
        boss_potion_chance=0,
    )


def make_player(pwr, potions=0, luck=0):
    return {
        "ATK": 10000,
        "DEF": 10000,
        "PWR": pwr,
        "potions": potions,
        "LUCK": luck,
    }


def get_attack_event(result, attack_name):
    return next(
        event
        for _, event in result["combat_log"]
        if f"{attack_name} dealt" in event
    )


class SecondAttackTargetTests(unittest.TestCase):
    def test_combat_log_is_grouped_by_turn_and_wrapped(self):
        long_detail = "A detailed combat event " * 12
        formatted_log = fight_runner._format_combat_log(
            [
                ("BOSS", f"Turn 1: {long_detail}"),
                ("Aster", "Turn 1: Aster attacked."),
                ("BOSS", "Turn 2: BOSS retaliated."),
            ]
        )

        self.assertTrue(formatted_log.startswith("COMBAT LOG\n"))
        self.assertIn("Turn 1\n------", formatted_log)
        self.assertIn("Turn 2\n------", formatted_log)
        self.assertIn("[BOSS] A detailed combat event", formatted_log)
        self.assertIn("[Aster] Aster attacked.", formatted_log)
        self.assertTrue(
            all(len(line) <= 100 for line in formatted_log.splitlines())
        )

    def test_second_attack_targets_highest_current_pwr_after_first_attack(self):
        roster = {
            "Aster": make_player(10000),
            "Bryn": make_player(8000),
            "Cato": make_player(6000),
        }

        result = simulate_fight(
            roster,
            config=build_config(boss_initiative_attack_multiplier=0.6),
            capture_logs=True,
            rng=ScriptedRandom(first_target_index=1),
        )

        first_attack = get_attack_event(result, "first attack")
        second_attack = get_attack_event(result, "second attack")
        self.assertIn("to Aster", first_attack)
        self.assertIn("10000.00 -> 7000.00", first_attack)
        self.assertIn("to Bryn", second_attack)

    def test_second_attack_randomly_breaks_highest_pwr_ties(self):
        roster = {
            "Aster": make_player(10000),
            "Bryn": make_player(10000),
            "Cato": make_player(6000),
        }

        result = simulate_fight(
            roster,
            config=build_config(boss_initiative_attack_multiplier=0),
            capture_logs=True,
            rng=ScriptedRandom(first_target_index=3, tied_target_index=2),
        )

        second_attack = get_attack_event(result, "second attack")
        self.assertIn("to Bryn", second_attack)

    def test_upstream_potions_and_static_luck_are_preserved(self):
        roster = {
            "Aster": make_player(10000, potions=4, luck=14.5),
            "Bryn": make_player(8000, potions=0, luck=50),
            "Cato": make_player(6000, potions=2, luck=0),
        }
        original_roster = copy.deepcopy(roster)

        result = simulate_fight(
            roster,
            config=build_config(boss_initiative_attack_multiplier=0),
            rng=ScriptedRandom(first_target_index=3),
        )

        for player_name, metrics in roster.items():
            self.assertEqual(
                result["initial_player_metrics"][player_name]["potions"],
                metrics["potions"],
            )
            self.assertEqual(
                result["entity_metrics"][player_name]["potions"],
                metrics["potions"],
            )
            self.assertEqual(
                result["entity_metrics"][player_name]["LUCK"],
                metrics["LUCK"],
            )
        self.assertEqual(roster, original_roster)

    def test_luck_rejects_values_outside_half_point_steps(self):
        for luck in (-0.5, 12.3, 50.5):
            with self.subTest(luck=luck):
                roster = {"Aster": make_player(100, luck=luck)}
                with self.assertRaisesRegex(ValueError, "LUCK"):
                    simulate_fight(roster)

    def test_potions_must_be_provided_as_nonnegative_integers(self):
        roster = {"Aster": make_player(100)}
        del roster["Aster"]["potions"]
        with self.assertRaisesRegex(ValueError, "potions"):
            simulate_fight(roster)

        for potion_count in (-1, 1.5):
            with self.subTest(potion_count=potion_count):
                roster = {"Aster": make_player(100, potions=potion_count)}
                with self.assertRaisesRegex(ValueError, "potions"):
                    simulate_fight(roster)

    def test_fight_input_file_has_upstream_fields(self):
        input_path = Path(__file__).with_name("fight_input.json")
        player_metrics = load_player_metrics(input_path)

        self.assertEqual(len(player_metrics), 6)
        required_fields = {"ATK", "DEF", "PWR", "potions", "LUCK"}
        has_required_fields = all(
            required_fields.issubset(metrics)
            for metrics in player_metrics.values()
        )
        self.assertTrue(has_required_fields)

    def test_runner_writes_verbose_log_only_when_enabled(self):
        input_path = Path(__file__).with_name("fight_input.json")
        with tempfile.TemporaryDirectory() as temp_dir:
            summary_path = Path(temp_dir) / "summary.json"
            log_path = Path(temp_dir) / "fight_log.txt"
            log_path.write_text("stale log\n", encoding="utf-8")
            with contextlib.ExitStack() as stack:
                stack.enter_context(
                    patch.object(fight_runner, "FIGHT_INPUT_FILE", input_path)
                )
                stack.enter_context(
                    patch.object(fight_runner, "FIGHT_SUMMARY_FILE", summary_path)
                )
                stack.enter_context(
                    patch.object(fight_runner, "FIGHT_LOG_FILE", log_path)
                )
                stack.enter_context(patch.object(fight_runner, "CAPTURE_LOGS", True))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                fight_runner.main()

            self.assertTrue(summary_path.is_file())
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(
                set(summary),
                {
                    "defeated_players",
                    "remaining_players",
                    "boss_starting_pwr",
                    "boss_ending_pwr",
                },
            )
            self.assertTrue(log_path.is_file())
            combat_log = log_path.read_text(encoding="utf-8")
            self.assertNotIn("stale log", combat_log)
            self.assertIn("COMBAT LOG", combat_log)
            self.assertRegex(combat_log, r"(?m)^Turn 1$")

            log_path.unlink()
            with contextlib.ExitStack() as stack:
                stack.enter_context(
                    patch.object(fight_runner, "FIGHT_INPUT_FILE", input_path)
                )
                stack.enter_context(
                    patch.object(fight_runner, "FIGHT_SUMMARY_FILE", summary_path)
                )
                stack.enter_context(
                    patch.object(fight_runner, "FIGHT_LOG_FILE", log_path)
                )
                stack.enter_context(patch.object(fight_runner, "CAPTURE_LOGS", False))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                fight_runner.main()

            self.assertFalse(log_path.exists())


if __name__ == "__main__":
    unittest.main()
