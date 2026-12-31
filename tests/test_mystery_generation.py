
import random
import unittest

from lockin.mystery_generation import (
    FOUNDATION_TEMPLATES,
    generate_mystery,
    validate_mystery,
)


class MysteryGenerationTests(unittest.TestCase):

    def setUp(self):
        self.guests = ["a", "b", "c", "d", "e"]
        self.allocation = {
            "a": "killer",
            "b": "witness",
            "c": "investigator",
            "d": "protector",
            "e": "mediator",
        }

    def build(self, seed=1, foundation=None):
        return generate_mystery(
            self.guests,
            self.allocation,
            random.Random(seed),
            foundation_key=foundation,
        )

    def test_all_five_foundations_exist(self):
        self.assertEqual(len(FOUNDATION_TEMPLATES), 5)

    def test_three_mysteries_exist_per_foundation(self):
        for templates in FOUNDATION_TEMPLATES.values():
            self.assertEqual(len(templates), 3)

    def test_generation_passes_validation(self):
        mystery = self.build()
        self.assertEqual(validate_mystery(mystery), [])

    def test_exactly_one_killer_is_recorded(self):
        mystery = self.build()
        self.assertEqual(
            list(mystery["guest_roles"].values()).count("killer"),
            1,
        )
        self.assertEqual(
            mystery["truth"]["killer_id"],
            "a",
        )

    def test_true_motive_is_offered_in_ballot(self):
        mystery = self.build()
        offered = {
            item["key"] for item in mystery["motive_options"]
        }
        self.assertIn(mystery["truth"]["motive"], offered)
        self.assertGreaterEqual(len(offered), 3)

    def test_every_guest_receives_knowledge(self):
        mystery = self.build()
        self.assertEqual(
            set(mystery["role_knowledge"]),
            set(self.guests),
        )

    def test_misinformed_condition_is_not_given_to_killer(self):
        mystery = self.build()
        misinformed = mystery["hidden_conditions"][
            "misinformed_guest_id"
        ]
        self.assertNotEqual(
            mystery["guest_roles"][misinformed],
            "killer",
        )

    def test_misinformed_guest_receives_false_information(self):
        mystery = self.build()
        misinformed = mystery["hidden_conditions"][
            "misinformed_guest_id"
        ]
        facts = mystery["role_knowledge"][misinformed]["facts"]
        self.assertTrue(
            any(
                fact["truth_status"] == "false_but_plausible"
                for fact in facts
            )
        )

    def test_generation_is_reproducible_with_same_seed(self):
        first = self.build(seed=42)
        second = self.build(seed=42)
        self.assertEqual(first, second)

    def test_each_scenario_can_be_generated(self):
        for foundation in FOUNDATION_TEMPLATES:
            with self.subTest(foundation=foundation):
                mystery = self.build(foundation=foundation)
                self.assertEqual(
                    mystery["foundation"]["key"],
                    foundation,
                )
                self.assertEqual(validate_mystery(mystery), [])

    def test_too_few_guests_are_rejected(self):
        with self.assertRaises(ValueError):
            generate_mystery(
                ["a", "b", "c", "d"],
                {
                    "a": "killer",
                    "b": "witness",
                    "c": "investigator",
                    "d": "protector",
                },
                random.Random(1),
            )

    def test_missing_killer_is_rejected(self):
        allocation = dict(self.allocation)
        allocation["a"] = "witness"

        with self.assertRaises(ValueError):
            generate_mystery(
                self.guests,
                allocation,
                random.Random(1),
            )

    def test_unknown_foundation_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build(foundation="unknown_scenario")


if __name__ == "__main__":
    unittest.main()
