
import unittest

from lockin.archivist_actions import (
    ACTION_CATALOGUE,
    ArchivistActionError,
    ArchivistActionLedger,
)


class ArchivistActionLedgerTests(unittest.TestCase):

    def setUp(self):
        self.ledger = ArchivistActionLedger("test-game")

    def start_day_one(self):
        return self.ledger.start_day(1)

    def test_initial_resources(self):
        state = self.start_day_one()

        self.assertEqual(state["routine_remaining"], 2)
        self.assertEqual(state["influence"], 3)

    def test_influence_replenishes_each_day(self):
        self.start_day_one()

        self.ledger.schedule("major_complication")
        self.assertEqual(self.ledger.influence, 1)

        self.ledger.start_day(2)
        self.assertEqual(self.ledger.influence, 2)

    def test_influence_never_exceeds_four(self):
        self.start_day_one()

        for day in range(2, 7):
            self.ledger.start_day(day)

        self.assertEqual(self.ledger.influence, 4)

    def test_routine_actions_reset_each_day(self):
        self.start_day_one()

        self.ledger.schedule("information_release")
        self.ledger.schedule("publish_evidence")

        self.assertEqual(self.ledger.routine_remaining, 0)

        self.ledger.start_day(2)

        self.assertEqual(self.ledger.routine_remaining, 2)

    def test_routine_actions_do_not_accumulate(self):
        self.start_day_one()
        self.ledger.start_day(2)

        self.assertEqual(self.ledger.routine_remaining, 2)

    def test_information_release_and_announcement_share_limit(self):
        self.start_day_one()

        self.ledger.schedule("information_release")
        self.ledger.schedule("information_announcement")

        with self.assertRaises(ArchivistActionError):
            self.ledger.schedule("information_release")

    def test_information_announcement_can_use_shared_limit_first(self):
        self.start_day_one()

        self.ledger.schedule("information_announcement")
        self.ledger.schedule("information_release")

        with self.assertRaises(ArchivistActionError):
            self.ledger.schedule("information_announcement")

    def test_insight_is_limited_to_once_per_day(self):
        self.start_day_one()

        self.ledger.schedule("insight")

        with self.assertRaises(ArchivistActionError):
            self.ledger.schedule("insight")

    def test_insight_limit_resets_next_day(self):
        self.start_day_one()
        self.ledger.schedule("insight")

        self.ledger.start_day(2)
        self.ledger.schedule("insight")

        self.assertEqual(self.ledger.influence, 2)

    def test_insufficient_routine_actions_do_not_change_state(self):
        self.start_day_one()

        self.ledger.schedule("information_release")
        self.ledger.schedule("publish_evidence")

        before = self.ledger.state()

        with self.assertRaises(ArchivistActionError):
            self.ledger.schedule("highlight_evidence")

        self.assertEqual(self.ledger.state(), before)

    def test_insufficient_influence_does_not_change_state(self):
        self.start_day_one()

        self.ledger.schedule("major_intervention")

        before = self.ledger.state()

        with self.assertRaises(ArchivistActionError):
            self.ledger.schedule("major_complication")

        self.assertEqual(self.ledger.state(), before)

    def test_completion_consumes_reserved_resources(self):
        self.start_day_one()

        reservation = self.ledger.schedule("information_release")
        result = self.ledger.complete(
            reservation["reservation_id"]
        )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(self.ledger.routine_remaining, 1)
        self.assertNotIn(
            reservation["reservation_id"],
            self.ledger.reservations,
        )

    def test_strategic_failure_does_not_refund_resources(self):
        self.start_day_one()

        reservation = self.ledger.schedule("special_challenge")

        result = self.ledger.strategic_failure(
            reservation["reservation_id"],
            "The opportunity was unsuccessful.",
        )

        self.assertEqual(result["status"], "strategic_failure")
        self.assertEqual(self.ledger.influence, 2)

    def test_cancellation_refunds_same_day_resources(self):
        self.start_day_one()

        reservation = self.ledger.schedule("special_challenge")
        self.assertEqual(self.ledger.influence, 2)

        self.ledger.cancel(reservation["reservation_id"])

        self.assertEqual(self.ledger.influence, 3)
        self.assertEqual(self.ledger.routine_remaining, 2)

    def test_old_day_cancellation_does_not_restore_routine_actions(self):
        self.start_day_one()

        reservation = self.ledger.schedule("information_release")

        self.ledger.start_day(2)
        self.assertEqual(self.ledger.routine_remaining, 2)

        self.ledger.cancel(reservation["reservation_id"])

        self.assertEqual(self.ledger.routine_remaining, 2)

    def test_old_day_cancellation_refunds_influence(self):
        self.start_day_one()

        reservation = self.ledger.schedule("major_complication")
        self.ledger.start_day(2)

        self.assertEqual(self.ledger.influence, 2)

        self.ledger.cancel(reservation["reservation_id"])

        self.assertEqual(self.ledger.influence, 4)

    def test_technical_failure_refunds_resources(self):
        self.start_day_one()

        reservation = self.ledger.schedule("special_challenge")

        result = self.ledger.technical_failure(
            reservation["reservation_id"],
            "Execution failed.",
        )

        self.assertEqual(result["status"], "technical_failure")
        self.assertEqual(self.ledger.influence, 3)

    def test_unknown_action_is_rejected(self):
        self.start_day_one()

        with self.assertRaises(ArchivistActionError):
            self.ledger.schedule("unknown_action")

    def test_invalid_game_day_is_rejected(self):
        with self.assertRaises(ArchivistActionError):
            self.ledger.start_day(0)

    def test_game_days_must_start_in_sequence(self):
        with self.assertRaises(ArchivistActionError):
            self.ledger.start_day(2)

    def test_blank_target_is_rejected(self):
        self.start_day_one()

        with self.assertRaises(ArchivistActionError):
            self.ledger.schedule(
                "publish_evidence",
                target=" ",
            )

    def test_completed_reservation_cannot_be_completed_again(self):
        self.start_day_one()

        reservation = self.ledger.schedule("information_release")
        reservation_id = reservation["reservation_id"]

        self.ledger.complete(reservation_id)

        with self.assertRaises(ArchivistActionError):
            self.ledger.complete(reservation_id)

    def test_catalogue_contains_expected_actions(self):
        expected = {
            "information_release",
            "accelerated_information_release",
            "publish_evidence",
            "highlight_evidence",
            "connect_evidence",
            "procedural_announcement",
            "information_announcement",
            "standard_challenge",
            "special_challenge",
            "major_complication",
            "major_intervention",
            "structured_interaction",
            "insight",
        }

        self.assertEqual(set(ACTION_CATALOGUE), expected)


if __name__ == "__main__":
    unittest.main()
