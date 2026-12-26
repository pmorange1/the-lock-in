import unittest

from lockin.ability_catalogue import (
    ABILITIES,
    ability_for_role,
    catalogue,
)
from lockin.ability_contract import validate_catalogue
from lockin.roles import ROLES


class AbilityCatalogueTests(unittest.TestCase):

    def test_catalogue_contains_exactly_one_ability_per_role(self):
        abilities = catalogue()

        self.assertEqual(len(abilities), len(ROLES))

        role_keys = [item["role_key"] for item in abilities]

        self.assertEqual(set(role_keys), set(ROLES))
        self.assertEqual(len(role_keys), len(set(role_keys)))

    def test_all_abilities_pass_contract_validation(self):
        self.assertEqual(
            len(validate_catalogue(ABILITIES)),
            len(ROLES),
        )

    def test_every_role_has_a_matching_ability(self):
        for role_key in ROLES:
            with self.subTest(role=role_key):
                ability = ability_for_role(role_key)
                self.assertEqual(ability["role_key"], role_key)

    def test_unknown_role_is_rejected(self):
        with self.assertRaises(ValueError):
            ability_for_role("unknown_role")

    def test_catalogue_returns_defensive_copy(self):
        first = catalogue()
        first[0]["name"] = "Changed"

        second = catalogue()

        self.assertNotEqual(second[0]["name"], "Changed")

    def test_abilities_never_auto_score(self):
        for ability in catalogue():
            with self.subTest(ability=ability["key"]):
                self.assertIs(ability["does_not_auto_score"], True)


if __name__ == "__main__":
    unittest.main()
