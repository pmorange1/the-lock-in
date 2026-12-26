
"""Tests for the achievement event ledger."""
import unittest

from lockin.achievements import AchievementError, AchievementLedger


DEFINITIONS = {
    "role": {"witness": ("detail_one", "detail_two")},
    "personal": {"protect": ("first_action", "second_action")},
}


class AchievementLedgerTests(unittest.TestCase):
    def setUp(self):
        self.archivist = "archivist-account"
        self.ledger = AchievementLedger(
            "game-1",
            ["ana", "ben"],
            self.archivist,
            DEFINITIONS,
        )

    def record(self, event_id, criterion="detail_one", source_id=None,
               category="role", objective_id="witness", player="ana"):
        return self.ledger.record(
            event_id=event_id,
            player_id=player,
            category=category,
            objective_id=objective_id,
            criterion_id=criterion,
            source_type="game_event",
            source_id=source_id or event_id,
            occurred_at="2026-12-26T12:00:00Z",
        )

    def test_new_event_is_pending_and_contains_metadata_only(self):
        event = self.record("event-1")
        self.assertEqual(event["status"], "pending")
        self.assertEqual(event["game_id"], "game-1")
        self.assertNotIn("content", event)
        self.assertNotIn("message", event)

    def test_only_verified_distinct_criteria_score(self):
        self.record("event-1", "detail_one")
        self.record("event-2", "detail_two")
        self.assertEqual(
            self.ledger.objective_points("ana", "role", "witness"), 0
        )

        self.ledger.verify("event-1", self.archivist)
        self.assertEqual(
            self.ledger.objective_points("ana", "role", "witness"), 1
        )

        self.ledger.verify("event-2", self.archivist)
        self.assertEqual(
            self.ledger.objective_points("ana", "role", "witness"), 2
        )

    def test_same_event_cannot_be_recorded_twice(self):
        self.record("event-1")
        with self.assertRaises(AchievementError):
            self.record("event-1")

    def test_same_source_cannot_be_reused_for_another_criterion(self):
        self.record("event-1", "detail_one", source_id="source-1")
        with self.assertRaises(AchievementError):
            self.record("event-2", "detail_two", source_id="source-1")

    def test_unverified_or_rejected_events_do_not_score(self):
        self.record("event-1")
        self.ledger.reject("event-1", self.archivist)
        self.assertEqual(
            self.ledger.objective_points("ana", "role", "witness"), 0
        )
        self.assertEqual(
            self.ledger.player_records("ana")[0]["status"], "rejected"
        )

    def test_guest_cannot_verify_or_reject_events(self):
        self.record("event-1")
        with self.assertRaises(AchievementError):
            self.ledger.verify("event-1", "ben")
        with self.assertRaises(AchievementError):
            self.ledger.reject("event-1", "ana")

    def test_unassigned_account_cannot_verify_or_reject(self):
        self.record("event-1")
        with self.assertRaises(AchievementError):
            self.ledger.verify("event-1", "another-account")
        with self.assertRaises(AchievementError):
            self.ledger.reject("event-1", "another-account")

    def test_archivist_cannot_also_be_a_guest(self):
        with self.assertRaises(AchievementError):
            AchievementLedger(
                "game-1",
                ["ana", "archivist-account"],
                self.archivist,
                DEFINITIONS,
            )

    def test_unknown_player_objective_or_criterion_is_rejected(self):
        with self.assertRaises(AchievementError):
            self.record("event-1", player="stranger")
        with self.assertRaises(AchievementError):
            self.record("event-2", criterion="not_defined")
        with self.assertRaises(AchievementError):
            self.record("event-3", category="mystery")

    def test_personal_objective_is_separate_from_role_objective(self):
        self.record(
            "event-1",
            criterion="first_action",
            category="personal",
            objective_id="protect",
        )
        self.ledger.verify("event-1", self.archivist)
        self.assertEqual(
            self.ledger.objective_points("ana", "personal", "protect"),
            1,
        )
        self.assertEqual(
            self.ledger.objective_points("ana", "role", "witness"),
            0,
        )

    def test_verified_event_cannot_be_verified_again(self):
        self.record("event-1")
        self.ledger.verify("event-1", self.archivist)
        with self.assertRaises(AchievementError):
            self.ledger.verify("event-1", self.archivist)


if __name__ == "__main__":
    unittest.main()
