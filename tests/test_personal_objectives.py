
"""Tests for the personal ambition catalogue and role safeguards."""

import unittest

from lockin.personal_objectives import (
    AMBITIONS,
    all_variation_ids,
    catalogue,
    get_variation,
    objective_definitions,
    validate_assignment,
)


class PersonalObjectiveTests(unittest.TestCase):
    def test_catalogue_has_seven_ambitions_and_twenty_one_variations(self):
        self.assertEqual(len(AMBITIONS), 7)
        self.assertEqual(len(all_variation_ids()), 21)

        for ambition in AMBITIONS.values():
            self.assertEqual(len(ambition["variations"]), 3)

    def test_every_variation_has_two_distinct_criteria(self):
        for ambition_id, ambition in AMBITIONS.items():
            for variation_id in ambition["variations"]:
                variation = get_variation(ambition_id, variation_id)
                criteria = variation["criteria"]

                self.assertEqual(len(criteria), 2)
                self.assertEqual(len(set(criteria)), 2)
                self.assertTrue(all(
                    isinstance(value, str) and value.strip()
                    for value in criteria.values()
                ))

    def test_catalogue_returns_a_defensive_copy(self):
        copied = catalogue()
        copied["protect"]["name"] = "Changed"
        self.assertEqual(AMBITIONS["protect"]["name"], "Protect")

    def test_unknown_ambition_is_rejected(self):
        with self.assertRaises(ValueError):
            get_variation("unknown", "unknown_1")

    def test_variation_must_belong_to_selected_ambition(self):
        with self.assertRaises(ValueError):
            get_variation("protect", "expose_1")

    def test_objective_definitions_match_ledger_format(self):
        definitions = objective_definitions("protect", "protect_1")

        self.assertEqual(
            definitions,
            {
                "personal": {
                    "protect_1": ("milestone_1", "milestone_2")
                }
            },
        )

    def test_killer_cannot_receive_conceal(self):
        with self.assertRaises(ValueError):
            validate_assignment("killer", "conceal", "conceal_1")

    def test_killer_influence_requires_separation(self):
        result = validate_assignment(
            "killer", "influence", "influence_1"
        )
        self.assertIn("non-murder", result)

    def test_insider_and_investigator_separation(self):
        for role in ("insider", "investigator"):
            for ambition in ("expose", "obtain"):
                result = validate_assignment(
                    role, ambition, f"{ambition}_1"
                )
                self.assertIsNotNone(result)
                self.assertIn("role information", result)

    def test_kitty_thief_separation(self):
        for ambition in ("obtain", "conceal"):
            result = validate_assignment(
                "kitty_thief", ambition, f"{ambition}_1"
            )
            self.assertIn("stolen item", result)

    def test_fraud_partner_separation(self):
        for ambition in ("obtain", "secure_an_alliance", "conceal"):
            result = validate_assignment(
                "fraud_partner",
                ambition,
                {
                    "obtain": "obtain_1",
                    "secure_an_alliance": "alliance_1",
                    "conceal": "conceal_1",
                }[ambition],
            )
            self.assertIn("shared scheme", result)

    def test_double_dealer_separation(self):
        for ambition, variation in (
            ("influence", "influence_1"),
            ("secure_an_alliance", "alliance_1"),
        ):
            result = validate_assignment(
                "double_dealer", ambition, variation
            )
            self.assertIn("conflicting promises", result)

    def test_agitator_separation(self):
        for ambition, variation in (
            ("influence", "influence_1"),
            ("settle_a_score", "score_1"),
        ):
            result = validate_assignment(
                "agitator", ambition, variation
            )
            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("Must"))

    def test_other_roles_have_no_invented_restrictions(self):
        unrestricted_roles = (
            "blackmailer",
            "protector",
            "witness",
            "rumourmonger",
            "frame_artist",
            "lookout",
            "confidant",
            "mediator",
        )

        for role in unrestricted_roles:
            for ambition_id, ambition in AMBITIONS.items():
                variation_id = next(iter(ambition["variations"]))
                self.assertIsNone(
                    validate_assignment(
                        role, ambition_id, variation_id
                    ),
                    f"Unexpected restriction: {role} / {ambition_id}",
                )

    def test_unknown_role_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_assignment("unknown", "protect", "protect_1")


class AmbitionOptionsTests(unittest.TestCase):

    def test_killer_never_gets_conceal(self):
        from lockin.personal_objectives import ambition_options
        ids = {o["ambition_id"] for o in ambition_options("killer")}
        self.assertNotIn("conceal", ids)
        self.assertTrue(ids)

    def test_separation_rules_are_carried(self):
        from lockin.personal_objectives import ambition_options
        rules = [o["separation_rule"] for o in ambition_options("insider")
                 if o["ambition_id"] == "expose"]
        self.assertTrue(rules and all(rules))

    def test_every_live_role_has_options(self):
        # The live draw still uses roles such as keyholder and lock_specialist;
        # building a game must not fail for them.
        from lockin.personal_objectives import ambition_options, all_variation_ids
        for role in ("keyholder", "lock_specialist", "router", "skimmer",
                     "record_keeper", "chaos_agent", "misinformed"):
            self.assertEqual(len(ambition_options(role)), len(all_variation_ids()))


if __name__ == "__main__":
    unittest.main()
