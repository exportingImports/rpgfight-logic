"""Generate random player metrics for the batch demo.

Writes a sample roster to ``player_metrics.json`` for batch simulations;
integrated projects should provide their existing roster directly to
:func:`fight_engine.simulate_fight`. Generated potion counts are assigned
upstream, and demo LUCK remains static.
"""

import json
import random
from pathlib import Path

# CONFIGURE HERE: adjust the range used by the demo roster generator.
PLAYER_STAT_RANGE = range(50, 711)
# CONFIGURE HERE: set generated PWR relative to each player's ATK and DEF.
PLAYER_PWR_MULTIPLIER = 9
# CONFIGURE HERE: this upstream demo source assigns each player's potion count.
PLAYER_POTION_CHANCE = 0.5
PLAYER_POTION_COUNT_RANGE = range(1, 4)
# CONFIGURE HERE: keep the generated demo LUCK value stable across runs (0-50% by 0.5%).
PLAYER_LUCK = 0.0
# CONFIGURE HERE: choose where the demo generator writes its output.
PLAYER_METRICS_FILE = Path(__file__).with_name("player_metrics.json")


def write_player_stats(player_count):
    if not 1 <= player_count <= len(PLAYER_STAT_RANGE):
        raise ValueError(
            f"player_count must be between 1 and {len(PLAYER_STAT_RANGE)}."
        )

    player_values = random.sample(PLAYER_STAT_RANGE, player_count)
    player_metrics = {
        f"player_{number}": {
            "ATK": value,
            "DEF": value,
            "PWR": PLAYER_PWR_MULTIPLIER * value,
            "potions": (
                random.randint(
                    PLAYER_POTION_COUNT_RANGE.start,
                    PLAYER_POTION_COUNT_RANGE.stop - 1,
                )
                if random.random() < PLAYER_POTION_CHANCE
                else 0
            ),
            "LUCK": PLAYER_LUCK,
        }
        for number, value in enumerate(player_values, start=1)
    }

    with PLAYER_METRICS_FILE.open("w", encoding="utf-8") as file:
        json.dump(player_metrics, file, indent=4)
