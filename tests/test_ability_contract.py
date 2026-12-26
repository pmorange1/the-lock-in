
"""Tests for the new ability data contract."""

import unittest

from lockin.ability_contract import (
    AbilityContractError,
    validate_ability,
    validate_catalogue,
)


def sample_ability():
    return {
        "key": "witness_disclosure",
        "role_key": "witness",
        "name": "Witness Disclosure",
        "description": "Choose how to share a genuine observation.",
        "limit": 1,
        "input": {"type": "choice", "required": True},
        "availability": "Available during the active game.",
        "effect": "Records the selected disclosure.",
        "visibility": "private",
        "counterplay": "Other guests may challenge the interpretation.",
        "objective_support": "Supports sharing one established eyewitness detail.",
        "does_not_auto_score": True,
    }


class AbilityContractTests(unittest.TestCase):

    def test_valid_ability_is_accepted(self):
        result = validate_ability(sample_ability())
        self.assertEqual(result["role_key"], "witness")

    def test_validation_returns_a_copy(self):
        ability = sample_ability()
        result = validate_ability(ability)
        result["name"] = "Changed"
        self.assertEqual(ability["name"], "Witness Disclosure")

    def test_missing_field_is_rejected(self):
        ability = sample_ability()
        del ability["objective_support"]

        with self.assertRaises(AbilityContractError):
            validate_ability(ability)

    def test_extra_field_is_rejected(self):
        ability = sample_ability()
        ability["legacy_pin"] = True

        with self.assertRaises(AbilityContractError):
            validate_ability(ability)

    def test_unknown_role_is_rejected(self):
        ability = sample_ability()
        ability["role_key"] = "router"

        with self.assertRaises(AbilityContractError):
            validate_ability(ability)

    def test_empty_objective_support_is_rejected(self):
        ability = sample_ability()
        ability["objective_support"] = " "

        with self.assertRaises(AbilityContractError):
            validate_ability(ability)

    def test_invalid_limit_is_rejected(self):
        for limit in (0, -1, "once", True):
            ability = sample_ability()
            ability["limit"] = limit

            with self.subTest(limit=limit):
                with self.assertRaises(AbilityContractError):
                    validate_ability(ability)

    def test_unlimited_ability_is_allowed(self):
        ability = sample_ability()
        ability["limit"] = None

        validate_ability(ability)

    def test_input_must_be_a_dictionary(self):
        ability = sample_ability()
        ability["input"] = "free text"

        with self.assertRaises(AbilityContractError):
            validate_ability(ability)

    def test_unknown_visibility_is_rejected(self):
        ability = sample_ability()
        ability["visibility"] = "everyone_and_archivist"

        with self.assertRaises(AbilityContractError):
            validate_ability(ability)

    def test_all_supported_visibilities_are_accepted(self):
        for visibility in ("private", "target", "house", "public"):
            ability = sample_ability()
            ability["visibility"] = visibility

            with self.subTest(visibility=visibility):
                validate_ability(ability)

    def test_ability_use_cannot_automatically_score(self):
        ability = sample_ability()
        ability["does_not_auto_score"] = False

        with self.assertRaises(AbilityContractError):
            validate_ability(ability)

    def test_catalogue_requires_a_non_empty_list(self):
        for catalogue in ([], {}, None):
            with self.subTest(catalogue=catalogue):
                with self.assertRaises(AbilityContractError):
                    validate_catalogue(catalogue)

    def test_catalogue_rejects_duplicate_keys(self):
        ability = sample_ability()

        with self.assertRaises(AbilityContractError):
            validate_catalogue([ability, ability])

    def test_catalogue_accepts_distinct_abilities(self):
        first = sample_ability()
        second = sample_ability()
        second["key"] = "witness_second_disclosure"

        result = validate_catalogue([first, second])
        self.assertEqual(len(result), 2)


if __name__ == "__main__":
    unittest.main()
