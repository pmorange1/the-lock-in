
"""Tests for the trusted gameplay event ledger."""

import unittest
from uuid import UUID

from lockin.game_events import (
    EVENT_TYPES,
    GameEventError,
    GameEventLedger,
)


GAME_ID = "11111111-1111-4111-8111-111111111111"


class GameEventLedgerTests(unittest.TestCase):
    def setUp(self):
        self.ledger = GameEventLedger(GAME_ID, ["ana", "ben"])

    def record(self, **overrides):
        values = {
            "actor_id": "ana",
            "event_type": "disclosure",
            "source_type": "consequence",
            "source_id": "disclosure-1",
            "metadata": {
                "subject_id": "fact-1",
                "scope": "partial",
            },
        }
        values.update(overrides)
        return self.ledger.record(**values)

    def test_records_a_game_bound_event(self):
        event = self.record()

        self.assertEqual(event["game_id"], GAME_ID)
        self.assertEqual(event["actor_id"], "ana")
        self.assertEqual(event["event_type"], "disclosure")
        self.assertIn(event["event_id"], self.ledger.events)
        UUID(event["event_id"])

    def test_event_has_server_generated_timestamp(self):
        event = self.record()

        self.assertTrue(event["occurred_at"].endswith("Z"))

    def test_rejects_invalid_game_id(self):
        with self.assertRaises(GameEventError):
            GameEventLedger("not-a-game-id", ["ana"])

    def test_requires_distinct_game_players(self):
        with self.assertRaises(GameEventError):
            GameEventLedger(GAME_ID, ["ana", "ana"])

    def test_rejects_unassigned_actor(self):
        with self.assertRaises(GameEventError):
            self.record(actor_id="stranger")

    def test_rejects_unknown_event_type(self):
        with self.assertRaises(GameEventError):
            self.record(event_type="made_up_event")

    def test_event_types_are_named_and_available(self):
        self.assertIn("evidence_discovery", EVENT_TYPES)
        self.assertIn("ability_used", EVENT_TYPES)
        self.assertIn("commitment_breached", EVENT_TYPES)

    def test_requires_source_reference(self):
        with self.assertRaises(GameEventError):
            self.record(source_id="")

    def test_source_record_cannot_be_registered_twice(self):
        self.record()

        with self.assertRaises(GameEventError):
            self.record(
                event_type="disclosure",
                source_type="consequence",
                source_id="disclosure-1",
            )

    def test_different_source_records_can_be_registered(self):
        first = self.record()
        second = self.record(source_id="disclosure-2")

        self.assertNotEqual(first["event_id"], second["event_id"])
        self.assertEqual(len(self.ledger.all_events()), 2)

    def test_rejects_private_message_content(self):
        with self.assertRaises(GameEventError):
            self.record(
                metadata={
                    "conversation_id": "conversation-1",
                    "message": "A private message",
                }
            )

    def test_rejects_nested_private_message_content(self):
        with self.assertRaises(GameEventError):
            self.record(
                metadata={
                    "interaction": {
                        "text": "Private conversation content",
                    }
                }
            )

    def test_metadata_must_be_json_compatible(self):
        with self.assertRaises(GameEventError):
            self.record(metadata={"invalid": object()})

    def test_metadata_is_copied_on_recording(self):
        metadata = {"subject_id": "fact-1"}
        event = self.record(metadata=metadata)

        metadata["subject_id"] = "changed"

        self.assertEqual(
            self.ledger.get(event["event_id"])["metadata"]["subject_id"],
            "fact-1",
        )

    def test_returned_event_cannot_change_stored_event(self):
        event = self.record()
        event["metadata"]["subject_id"] = "changed"

        stored = self.ledger.get(event["event_id"])
        self.assertEqual(stored["metadata"]["subject_id"], "fact-1")

    def test_player_only_receives_their_own_events(self):
        self.record()
        self.record(
            actor_id="ben",
            source_id="disclosure-2",
        )

        self.assertEqual(len(self.ledger.events_for("ana")), 1)
        self.assertEqual(len(self.ledger.events_for("ben")), 1)

    def test_unassigned_player_cannot_list_events(self):
        with self.assertRaises(GameEventError):
            self.ledger.events_for("stranger")

    def test_all_events_returns_a_defensive_copy(self):
        event = self.record()
        events = self.ledger.all_events()
        events[0]["metadata"]["subject_id"] = "changed"

        self.assertEqual(
            self.ledger.get(event["event_id"])["metadata"]["subject_id"],
            "fact-1",
        )

    def test_can_check_whether_source_was_registered(self):
        self.assertFalse(
            self.ledger.has_source("consequence", "disclosure-1")
        )

        self.record()

        self.assertTrue(
            self.ledger.has_source("consequence", "disclosure-1")
        )


    def test_events_property_cannot_modify_stored_history(self):
        event = self.record()

        exposed = self.ledger.events
        exposed.clear()

        self.assertIsNotNone(self.ledger.get(event["event_id"]))

    def test_events_property_cannot_modify_stored_event(self):
        event = self.record()

        exposed = self.ledger.events
        exposed[event["event_id"]]["metadata"]["subject_id"] = "changed"

        self.assertEqual(
            self.ledger.get(event["event_id"])["metadata"]["subject_id"],
            "fact-1",
        )



if __name__ == "__main__":
    unittest.main()
