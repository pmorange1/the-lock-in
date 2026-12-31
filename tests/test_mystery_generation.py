import random
import unittest

from lockin.mystery_generation import (
    FOUNDATION_TEMPLATES,
    GENERATOR_VERSION,
    generate_mystery,
    validate_mystery,
)
from lockin.roles import ROLES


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

    def build(self, seed=1, foundation=None, guests=None, allocation=None):
        return generate_mystery(
            guests if guests is not None else self.guests,
            allocation if allocation is not None else self.allocation,
            random.Random(seed),
            foundation_key=foundation,
        )

    # Catalogue and foundation coverage

    def test_generator_version_is_two(self):
        self.assertEqual(GENERATOR_VERSION, 2)

    def test_all_five_foundations_exist(self):
        self.assertEqual(len(FOUNDATION_TEMPLATES), 5)

    def test_three_mysteries_exist_per_foundation(self):
        for templates in FOUNDATION_TEMPLATES.values():
            self.assertEqual(len(templates), 3)

    def test_every_foundation_and_template_can_generate(self):
        for foundation_key, templates in FOUNDATION_TEMPLATES.items():
            for template in templates:
                with self.subTest(
                    foundation=foundation_key,
                    mystery=template["key"],
                ):
                    seed = next(
                        seed
                        for seed in range(1000)
                        if random.Random(seed).choice(list(templates))
                        == template
                    )

                    mystery = self.build(
                        foundation=foundation_key,
                        seed=seed,
                    )

                    self.assertEqual(
                        mystery["foundation"]["key"],
                        foundation_key,
                    )
                    self.assertEqual(
                        mystery["foundation"]["mystery_key"],
                        template["key"],
                    )
                    self.assertEqual(validate_mystery(mystery), [])

    def test_all_fifteen_roles_have_knowledge_templates(self):
        for role in ROLES:
            allocation = {
                "a": "killer",
                "b": role if role != "killer" else "witness",
                "c": "investigator",
                "d": "protector",
                "e": "mediator",
            }

            if role == "killer":
                allocation["a"] = "killer"

            with self.subTest(role=role):
                mystery = self.build(allocation=allocation)
                guest_id = next(
                    guest
                    for guest, assigned_role in allocation.items()
                    if assigned_role == role
                )
                self.assertEqual(
                    mystery["role_knowledge"][guest_id]["category"],
                    role,
                )
                self.assertTrue(
                    mystery["role_knowledge"][guest_id]["facts"]
                )

    # Core mystery structure

    def test_generation_passes_validation(self):
        mystery = self.build()
        self.assertEqual(validate_mystery(mystery), [])

    def test_generator_includes_all_required_sections(self):
        mystery = self.build()

        required = {
            "generator_version",
            "foundation",
            "truth",
            "relationships",
            "role_knowledge",
            "role_profiles",
            "hidden_conditions",
            "motive_options",
            "evidence",
            "guest_roles",
        }

        self.assertTrue(required.issubset(mystery))

    def test_exactly_one_killer_is_recorded(self):
        mystery = self.build()

        self.assertEqual(
            list(mystery["guest_roles"].values()).count("killer"),
            1,
        )
        self.assertEqual(mystery["truth"]["killer_id"], "a")
        self.assertEqual(mystery["truth"]["responsibility"], "a")

    def test_every_guest_receives_knowledge(self):
        mystery = self.build()

        self.assertEqual(
            set(mystery["role_knowledge"]),
            set(self.guests),
        )

    def test_every_guest_receives_a_role_profile(self):
        mystery = self.build()

        self.assertEqual(
            set(mystery["role_profiles"]),
            set(self.guests),
        )

        for guest_id, profile in mystery["role_profiles"].items():
            with self.subTest(guest=guest_id):
                self.assertEqual(
                    profile["role_key"],
                    mystery["guest_roles"][guest_id],
                )
                self.assertTrue(profile["personal_objective"]["wording"])
                self.assertTrue(profile["ability_opportunity"]["ability_key"])

    def test_shared_role_holders_receive_distinct_objectives(self):
        allocation = {
            "a": "killer",
            "b": "witness",
            "c": "witness",
            "d": "protector",
            "e": "mediator",
        }

        mystery = self.build(allocation=allocation)

        first = mystery["role_profiles"]["b"]
        second = mystery["role_profiles"]["c"]

        self.assertNotEqual(
            first["personal_objective"]["variation_id"],
            second["personal_objective"]["variation_id"],
        )
        self.assertNotEqual(first["profile_id"], second["profile_id"])

    def test_profile_opportunity_uses_guest_knowledge_facts(self):
        mystery = self.build()

        for guest_id, profile in mystery["role_profiles"].items():
            known_ids = {
                fact["fact_id"]
                for fact in mystery["role_knowledge"][guest_id]["facts"]
            }

            supporting_ids = set(
                profile["ability_opportunity"]["supporting_fact_ids"]
            )

            with self.subTest(guest=guest_id):
                self.assertTrue(supporting_ids.issubset(known_ids))

    def test_every_guest_has_a_relationship_record(self):
        mystery = self.build()

        relationship_ids = [
            item["guest_id"]
            for item in mystery["relationships"]
        ]

        self.assertEqual(set(relationship_ids), set(self.guests))
        self.assertEqual(len(relationship_ids), len(set(relationship_ids)))

    def test_killer_receives_role_knowledge(self):
        mystery = self.build()

        killer_facts = mystery["role_knowledge"]["a"]["facts"]

        self.assertTrue(
            any(
                fact["fact_id"] == "killer_responsibility"
                for fact in killer_facts
            )
        )

    def test_true_motive_is_offered_in_ballot(self):
        mystery = self.build()

        offered = {
            item["key"]
            for item in mystery["motive_options"]
        }

        self.assertIn(mystery["truth"]["motive"], offered)
        self.assertGreaterEqual(len(offered), 3)

    def test_motive_options_are_unique(self):
        mystery = self.build()

        keys = [
            item["key"]
            for item in mystery["motive_options"]
        ]

        self.assertEqual(len(keys), len(set(keys)))

    # Misinformation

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

    def test_false_information_has_a_matching_counterfact(self):
        mystery = self.build()

        misinformation = mystery["truth"]["misinformation"]
        misinformed = misinformation["guest_id"]

        facts = mystery["role_knowledge"][misinformed]["facts"]

        false_fact = next(
            fact
            for fact in facts
            if fact["truth_status"] == "false_but_plausible"
        )

        counterfact_id = false_fact["counterfact_id"]

        self.assertEqual(
            counterfact_id,
            misinformation["counterfact_id"],
        )
        self.assertIn(
            counterfact_id,
            mystery["truth"]["established_facts"],
        )

    def test_misinformation_is_recorded_in_sealed_truth(self):
        mystery = self.build()

        misinformation = mystery["truth"]["misinformation"]

        self.assertIn("guest_id", misinformation)
        self.assertIn("false_claim_id", misinformation)
        self.assertIn("counterfact_id", misinformation)
        self.assertIn("counterfact", misinformation)

    # Evidence security

    def test_evidence_ids_are_unique(self):
        mystery = self.build()

        evidence_ids = [
            item["id"]
            for item in mystery["evidence"]
        ]

        self.assertEqual(
            len(evidence_ids),
            len(set(evidence_ids)),
        )

    def test_every_evidence_item_has_a_discovery_route(self):
        mystery = self.build()

        for item in mystery["evidence"]:
            with self.subTest(evidence=item["id"]):
                self.assertTrue(item["discovery_routes"])

    def test_sealed_evidence_has_only_final_solution_route(self):
        mystery = self.build()

        sealed = [
            item
            for item in mystery["evidence"]
            if item["truth_status"] == "solution_fact"
        ]

        self.assertTrue(sealed)

        for item in sealed:
            with self.subTest(evidence=item["id"]):
                self.assertEqual(
                    item["discovery_routes"],
                    ["final_solution"],
                )

    def test_ordinary_evidence_does_not_directly_reveal_killer(self):
        mystery = self.build()
        killer_id = mystery["truth"]["killer_id"]

        ordinary = [
            item
            for item in mystery["evidence"]
            if item["truth_status"] != "solution_fact"
        ]

        for item in ordinary:
            with self.subTest(evidence=item["id"]):
                self.assertNotIn(
                    f"guest {killer_id}",
                    item["content"],
                )

    # Reproducibility

    def test_generation_is_reproducible_with_same_seed(self):
        first = self.build(seed=42)
        second = self.build(seed=42)

        self.assertEqual(first, second)

    def test_different_seeds_can_generate_different_mysteries(self):
        first = self.build(seed=1)
        second = self.build(seed=2)

        self.assertNotEqual(first, second)

    # Input validation

    def test_too_few_guests_are_rejected(self):
        with self.assertRaises(ValueError):
            self.build(
                guests=["a", "b", "c", "d"],
                allocation={
                    "a": "killer",
                    "b": "witness",
                    "c": "investigator",
                    "d": "protector",
                },
            )

    def test_duplicate_guest_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            self.build(
                guests=["a", "b", "c", "d", "d"],
                allocation={
                    "a": "killer",
                    "b": "witness",
                    "c": "investigator",
                    "d": "protector",
                },
            )

    def test_blank_guest_id_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build(
                guests=["a", "b", "c", "d", " "],
                allocation={
                    "a": "killer",
                    "b": "witness",
                    "c": "investigator",
                    "d": "protector",
                    " ": "mediator",
                },
            )

    def test_allocation_missing_guest_is_rejected(self):
        allocation = dict(self.allocation)
        del allocation["e"]

        with self.assertRaises(ValueError):
            self.build(allocation=allocation)

    def test_allocation_with_extra_guest_is_rejected(self):
        allocation = dict(self.allocation)
        allocation["f"] = "witness"

        with self.assertRaises(ValueError):
            self.build(allocation=allocation)

    def test_unknown_role_is_rejected(self):
        allocation = dict(self.allocation)
        allocation["e"] = "unknown_role"

        with self.assertRaises(ValueError):
            self.build(allocation=allocation)

    def test_missing_killer_is_rejected(self):
        allocation = dict(self.allocation)
        allocation["a"] = "witness"

        with self.assertRaises(ValueError):
            self.build(allocation=allocation)

    def test_multiple_killers_are_rejected(self):
        allocation = dict(self.allocation)
        allocation["b"] = "killer"

        with self.assertRaises(ValueError):
            self.build(allocation=allocation)

    def test_unknown_foundation_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build(foundation="unknown_scenario")

    def test_non_random_generator_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_mystery(
                self.guests,
                self.allocation,
                rng=None,
            )

    # Validator behaviour

    def test_validator_rejects_missing_role_profile(self):
        mystery = self.build()
        del mystery["role_profiles"]["b"]

        self.assertTrue(validate_mystery(mystery))

    def test_validator_rejects_duplicate_profile_ids(self):
        mystery = self.build()
        mystery["role_profiles"]["b"]["profile_id"] = (
            mystery["role_profiles"]["a"]["profile_id"]
        )

        self.assertTrue(validate_mystery(mystery))

    def test_validator_rejects_wrong_profile_role(self):
        mystery = self.build()
        mystery["role_profiles"]["b"]["role_key"] = "killer"

        self.assertTrue(validate_mystery(mystery))

    def test_validator_rejects_duplicate_shared_role_objectives(self):
        allocation = {
            "a": "killer",
            "b": "witness",
            "c": "witness",
            "d": "protector",
            "e": "mediator",
        }

        mystery = self.build(allocation=allocation)

        mystery["role_profiles"]["c"]["personal_objective"] = (
            mystery["role_profiles"]["b"]["personal_objective"].copy()
        )

        self.assertTrue(validate_mystery(mystery))

    def test_validator_handles_malformed_role_profile(self):
        mystery = self.build()
        mystery["role_profiles"]["b"] = "invalid"

        self.assertTrue(validate_mystery(mystery))

    def test_validator_rejects_missing_required_fields(self):
        mystery = self.build()
        del mystery["evidence"]

        errors = validate_mystery(mystery)

        self.assertTrue(errors)

    def test_validator_rejects_unknown_allocated_role(self):
        mystery = self.build()
        mystery["guest_roles"]["e"] = "unknown_role"

        errors = validate_mystery(mystery)

        self.assertTrue(errors)

    def test_validator_rejects_missing_killer(self):
        mystery = self.build()
        mystery["guest_roles"]["a"] = "witness"

        errors = validate_mystery(mystery)

        self.assertTrue(errors)

    def test_validator_rejects_conflicting_responsibility(self):
        mystery = self.build()
        mystery["truth"]["responsibility"] = "b"

        errors = validate_mystery(mystery)

        self.assertTrue(errors)

    def test_validator_rejects_sealed_evidence_with_public_route(self):
        mystery = self.build()

        sealed = next(
            item
            for item in mystery["evidence"]
            if item["truth_status"] == "solution_fact"
        )

        sealed["discovery_routes"].append("house_release")

        errors = validate_mystery(mystery)

        self.assertTrue(errors)

    def test_validator_rejects_duplicate_evidence_ids(self):
        mystery = self.build()
        mystery["evidence"][1]["id"] = mystery["evidence"][0]["id"]

        errors = validate_mystery(mystery)

        self.assertTrue(errors)

    def test_validator_handles_unhashable_motive(self):
        mystery = self.build()
        mystery["truth"]["motive"] = ["invalid"]

        errors = validate_mystery(mystery)

        self.assertTrue(errors)

    def test_validator_handles_unhashable_fact_status(self):
        mystery = self.build()
        mystery["role_knowledge"]["b"]["facts"][0]["truth_status"] = [
            "invalid"
        ]

        errors = validate_mystery(mystery)

        self.assertTrue(errors)

    def test_validator_handles_unhashable_counterfact_id(self):
        mystery = self.build()
        false_fact = next(
            fact
            for fact in mystery["role_knowledge"][
                mystery["hidden_conditions"]["misinformed_guest_id"]
            ]["facts"]
            if fact["truth_status"] == "false_but_plausible"
        )
        false_fact["counterfact_id"] = ["invalid"]

        errors = validate_mystery(mystery)

        self.assertTrue(errors)

    def test_validator_rejects_invalid_relationship_structure(self):
        mystery = self.build()
        mystery["relationships"] = "invalid"

        errors = validate_mystery(mystery)

        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
