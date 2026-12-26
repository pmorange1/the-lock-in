
"""Tests for the trusted gameplay event adapter service."""

import unittest
from unittest.mock import Mock

from lockin.gameplay_events import (
    GameplayEventService,
    GameplayEventServiceError,
    GameplayEventSource,
)


GAME_ID = "11111111-1111-4111-8111-111111111111"


def valid_source(**overrides):
    values = {
        "game_id": GAME_ID,
        "source_type": "consequence",
        "source_id": "disclosure-1",
        "actor_id": "ana",
        "event_type": "disclosure",
        "metadata": {"subject_id": "fact-1"},
    }
    values.update(overrides)
    return GameplayEventSource(**values)


class GameplayEventServiceTests(unittest.TestCase):

    def setUp(self):
        self.recorder = Mock(return_value={"event_id": "event-1"})
        self.adapter = Mock(return_value=valid_source())

        self.service = GameplayEventService(
            adapters={"consequence": self.adapter},
            record_event=self.recorder,
        )

    def test_valid_source_is_resolved_and_recorded(self):
        result = self.service.record_source_event(
            GAME_ID,
            "consequence",
            "disclosure-1",
        )

        self.adapter.assert_called_once_with(
            GAME_ID,
            "disclosure-1",
        )

        self.recorder.assert_called_once_with(
            game_id=GAME_ID,
            actor_id="ana",
            event_type="disclosure",
            source_type="consequence",
            source_id="disclosure-1",
            metadata={"subject_id": "fact-1"},
        )

        self.assertEqual(result, {"event_id": "event-1"})

    def test_unregistered_source_type_is_rejected(self):
        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "unknown",
                "source-1",
            )

        self.adapter.assert_not_called()
        self.recorder.assert_not_called()

    def test_missing_source_record_is_rejected(self):
        self.adapter.return_value = None

        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "consequence",
                "disclosure-1",
            )

        self.recorder.assert_not_called()

    def test_invalid_adapter_result_is_rejected(self):
        self.adapter.return_value = {
            "actor_id": "ana",
            "event_type": "disclosure",
        }

        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "consequence",
                "disclosure-1",
            )

        self.recorder.assert_not_called()

    def test_source_from_another_game_is_rejected(self):
        self.adapter.return_value = valid_source(
            game_id="22222222-2222-4222-8222-222222222222"
        )

        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "consequence",
                "disclosure-1",
            )

        self.recorder.assert_not_called()

    def test_source_type_mismatch_is_rejected(self):
        self.adapter.return_value = valid_source(
            source_type="perk"
        )

        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "consequence",
                "disclosure-1",
            )

        self.recorder.assert_not_called()

    def test_source_id_mismatch_is_rejected(self):
        self.adapter.return_value = valid_source(
            source_id="different-source"
        )

        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "consequence",
                "disclosure-1",
            )

        self.recorder.assert_not_called()

    def test_missing_actor_is_rejected(self):
        self.adapter.return_value = valid_source(actor_id=" ")

        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "consequence",
                "disclosure-1",
            )

        self.recorder.assert_not_called()

    def test_missing_event_type_is_rejected(self):
        self.adapter.return_value = valid_source(event_type="")

        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "consequence",
                "disclosure-1",
            )

        self.recorder.assert_not_called()

    def test_missing_game_id_is_rejected(self):
        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                "",
                "consequence",
                "disclosure-1",
            )

        self.adapter.assert_not_called()
        self.recorder.assert_not_called()

    def test_missing_source_type_is_rejected(self):
        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "",
                "disclosure-1",
            )

        self.adapter.assert_not_called()
        self.recorder.assert_not_called()

    def test_missing_source_id_is_rejected(self):
        with self.assertRaises(GameplayEventServiceError):
            self.service.record_source_event(
                GAME_ID,
                "consequence",
                "",
            )

        self.adapter.assert_not_called()
        self.recorder.assert_not_called()

    def test_adapter_must_be_callable(self):
        with self.assertRaises(GameplayEventServiceError):
            GameplayEventService(
                adapters={"consequence": "not-callable"},
                record_event=self.recorder,
            )

    def test_adapter_collection_must_be_a_dictionary(self):
        with self.assertRaises(GameplayEventServiceError):
            GameplayEventService(
                adapters=["not", "a", "dictionary"],
                record_event=self.recorder,
            )

    def test_recorder_must_be_callable(self):
        with self.assertRaises(GameplayEventServiceError):
            GameplayEventService(
                adapters={"consequence": self.adapter},
                record_event="not-callable",
            )

    def test_source_metadata_is_copied_on_creation(self):
        original = {"subject": {"id": "fact-1"}}
        source = valid_source(metadata=original)

        original["subject"]["id"] = "changed"

        self.assertEqual(
            source.metadata,
            {"subject": {"id": "fact-1"}},
        )

    def test_recorder_receives_a_separate_metadata_copy(self):
        source = valid_source()
        self.adapter.return_value = source

        self.service.record_source_event(
            GAME_ID,
            "consequence",
            "disclosure-1",
        )

        recorded_metadata = self.recorder.call_args.kwargs["metadata"]
        recorded_metadata["subject_id"] = "changed"

        self.assertEqual(
            source.metadata,
            {"subject_id": "fact-1"},
        )


if __name__ == "__main__":
    unittest.main()
