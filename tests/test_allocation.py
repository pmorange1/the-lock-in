"""Tests for the new role allocation engine."""

import random
import unittest

from lockin.allocation import (
    allocate_roles,
    validate_role_allocation,
)
from lockin.roles import ROLES


class RoleAllocationTests(unittest.TestCase):

    def test_five_guests_can_be_allocated(self):
        guests = ["a", "b", "c", "d", "e"]

        allocation = allocate_roles(guests, random.Random(1))

        self.assertEqual(set(allocation), set(guests))
        self.assertEqual(len(allocation), 5)
        self.assertEqual(list(allocation.values()).count("killer"), 1)

    def test_all_allocated_roles_are_valid(self):
        guests = [f"guest-{i}" for i in range(20)]

        allocation = allocate_roles(guests, random.Random(2))

        self.assertTrue(
            all(role in ROLES for role in allocation.values())
        )

    def test_there_is_no_maximum_guest_limit(self):
        guests = [f"guest-{i}" for i in range(50)]

        allocation = allocate_roles(guests, random.Random(3))

        self.assertEqual(len(allocation), 50)
        self.assertEqual(list(allocation.values()).count("killer"), 1)

    def test_fewer_than_five_guests_are_rejected(self):
        with self.assertRaises(ValueError):
            allocate_roles(["a", "b", "c", "d"], random.Random(4))

    def test_duplicate_guest_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            allocate_roles(
                ["a", "b", "c", "d", "a"],
                random.Random(5),
            )

    def test_repeated_roles_require_distinct_details(self):
        guests = [f"guest-{i}" for i in range(16)]
        allocation = allocate_roles(guests, random.Random(6))

        problems = validate_role_allocation(allocation)

        self.assertTrue(
            any("Duplicate role" in problem for problem in problems)
        )

    def test_repeated_roles_pass_with_distinct_details(self):
        guests = [f"guest-{i}" for i in range(16)]
        allocation = allocate_roles(guests, random.Random(7))

        duplicate_details = {}

        for role in set(allocation.values()):
            holders = [
                guest for guest, assigned_role in allocation.items()
                if assigned_role == role
            ]

            if len(holders) > 1:
                for index, guest in enumerate(holders):
                    duplicate_details[guest] = {
                        "knowledge": f"{role}-knowledge-{index}",
                        "objective": f"{role}-objective-{index}",
                        "ability": f"{role}-ability-{index}",
                    }

        problems = validate_role_allocation(
            allocation,
            duplicate_role_details=duplicate_details,
        )

        self.assertEqual(problems, [])

    def test_misinformed_is_not_allocated_as_a_role(self):
        guests = [f"guest-{i}" for i in range(20)]

        allocation = allocate_roles(guests, random.Random(8))

        self.assertNotIn("misinformed", allocation.values())


if __name__ == "__main__":
    unittest.main()
