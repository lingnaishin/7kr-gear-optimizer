import unittest

from app.optimizer import _set_bonus, optimize
from app.catalog import load_sets


def piece(pid, slot, set_id, lines):
    return {
        "id": pid,
        "slot": slot,
        "set_id": set_id,
        "attack_type": "",
        "lines": [{"stat": stat, "value": value, "unit": "%"} for stat, value in lines.items()],
        "thumb": "",
    }


class OptimizerTests(unittest.TestCase):
    def test_four_piece_replaces_two_piece(self):
        bonus = _set_bonus({"assassin": 4}, load_sets())
        self.assertEqual(bonus["crit_rate"], 30)
        self.assertEqual(bonus["ignore_def"], 15)
        self.assertNotIn("atk_pct", bonus)

    def test_three_pieces_only_grant_the_two_piece_bonus(self):
        bonus = _set_bonus({"vanguard": 3}, load_sets())
        self.assertEqual(bonus["all_atk_pct"], 20)
        self.assertNotIn("effect_hit", bonus)

    def test_two_pairs_both_apply(self):
        bonus = _set_bonus({"assassin": 2, "guardian": 2}, load_sets())
        self.assertEqual(bonus["crit_rate"], 15)
        self.assertEqual(bonus["def_pct"], 20)

    def test_higher_priority_minimum_is_not_traded_away(self):
        pieces = [
            piece("close", "weapon", "", {"crit_rate": 90}),
            piece("rich", "weapon", "", {"crit_rate": 40, "atk_pct": 80}),
            piece("met", "weapon", "", {"crit_rate": 100, "atk_pct": 5}),
        ]
        result = optimize(
            pieces,
            [
                {"stat": "crit_rate", "minimum": 100, "mode": "minimum"},
                {"stat": "atk_pct", "minimum": 0, "mode": "maximize"},
            ],
            weapon_slots=1,
            armor_slots=0,
        )
        self.assertEqual(result["loadouts"][0]["pieces"][0]["id"], "met")

    def test_as_high_as_possible_adds_the_stats(self):
        pieces = [
            piece("top_heavy", "weapon", "", {"weakness_chance": 40, "crit_damage": 6}),
            piece("added", "weapon", "", {"weakness_chance": 30, "crit_damage": 36}),
        ]
        result = optimize(
            pieces,
            [
                {"stat": "weakness_chance", "minimum": 0, "mode": "maximize"},
                {"stat": "crit_damage", "minimum": 0, "mode": "maximize"},
            ],
            weapon_slots=1,
            armor_slots=0,
        )
        self.assertEqual(result["loadouts"][0]["pieces"][0]["id"], "added")
        self.assertEqual(result["loadouts"][0]["targets"][0]["value"], 30)
        self.assertEqual(result["loadouts"][0]["targets"][1]["value"], 36)

    def test_the_same_set_twice_requires_its_four_piece_effect(self):
        pieces = [
            piece("a1", "weapon", "avenger", {"crit_rate": 40}),
            piece("a2", "weapon", "avenger", {"crit_rate": 30}),
            piece("a3", "armor", "avenger", {"crit_rate": 20}),
            piece("a4", "armor", "avenger", {"crit_rate": 10}),
            piece("g1", "armor", "guardian", {"crit_rate": 50}),
        ]
        result = optimize(
            pieces,
            [{"stat": "crit_rate", "minimum": 0, "mode": "maximize"}],
            weapon_slots=2,
            armor_slots=2,
            set_ids=["avenger", "avenger"],
        )
        chosen = {item["id"] for item in result["loadouts"][0]["pieces"]}
        self.assertEqual(chosen, {"a1", "a2", "a3", "a4"})
        self.assertEqual(result["loadouts"][0]["sets"][0]["tier"], 4)

    def test_two_combinations_keep_the_pieces_apart(self):
        pieces = [
            piece("w1", "weapon", "avenger", {"crit_rate": 50}),
            piece("w2", "weapon", "avenger", {"crit_rate": 40}),
            piece("a1", "armor", "avenger", {"crit_rate": 30}),
            piece("a2", "armor", "avenger", {"crit_rate": 20}),
            piece("a3", "armor", "avenger", {"crit_rate": 19}),
            piece("gw1", "weapon", "guardian", {"crit_rate": 10}),
            piece("gw2", "weapon", "guardian", {"crit_rate": 9}),
            piece("ga1", "armor", "guardian", {"crit_rate": 8}),
            piece("ga2", "armor", "guardian", {"crit_rate": 7}),
        ]
        single = optimize(
            pieces,
            [{"stat": "crit_rate", "minimum": 0, "mode": "maximize"}],
            weapon_slots=2,
            armor_slots=2,
        )
        shared = {item["id"] for item in single["loadouts"][1]["pieces"]}
        self.assertTrue(shared & {"w1", "w2", "a1", "a2"})
        result = optimize(
            pieces,
            [{"stat": "crit_rate", "minimum": 0, "mode": "maximize"}],
            weapon_slots=2,
            armor_slots=2,
            two_combinations=True,
        )
        first = {item["id"] for item in result["loadouts"][0]["pieces"]}
        second = {item["id"] for item in result["loadouts"][1]["pieces"]}
        self.assertEqual(first, {"w1", "w2", "a1", "a2"})
        self.assertEqual(second, {"gw1", "gw2", "a3", "ga1"})
        self.assertTrue(first.isdisjoint(second))
        self.assertTrue(result["two_combinations"])

    def test_two_different_sets_require_both_two_piece_effects(self):
        pieces = [
            piece("a1", "weapon", "avenger", {"crit_rate": 10}),
            piece("a2", "weapon", "avenger", {"crit_rate": 10}),
            piece("g1", "armor", "guardian", {"crit_rate": 10}),
            piece("g2", "armor", "guardian", {"crit_rate": 10}),
            piece("v1", "armor", "vanguard", {"crit_rate": 80}),
        ]
        result = optimize(
            pieces,
            [{"stat": "crit_rate", "minimum": 0, "mode": "maximize"}],
            weapon_slots=2,
            armor_slots=2,
            set_ids=["avenger", "guardian"],
        )
        names = {item["set_id"] for item in result["loadouts"][0]["sets"]}
        self.assertEqual(names, {"avenger", "guardian"})

    def test_closer_miss_beats_a_bigger_lower_stat(self):
        pieces = [
            piece("closer", "weapon", "", {"crit_rate": 90}),
            piece("lure", "weapon", "", {"crit_rate": 10, "atk_pct": 500}),
        ]
        result = optimize(
            pieces,
            [
                {"stat": "crit_rate", "minimum": 100, "mode": "minimum"},
                {"stat": "atk_pct", "minimum": 0, "mode": "maximize"},
            ],
            weapon_slots=1,
            armor_slots=0,
        )
        self.assertEqual(result["loadouts"][0]["pieces"][0]["id"], "closer")
        self.assertFalse(result["loadouts"][0]["targets"][0]["met"])


if __name__ == "__main__":
    unittest.main()
