
"""Tests for persistent Archivist action ledger storage."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game_store
import paths

from lockin.archivist_action_store import (
    FILENAME,
    ArchivistActionStoreError,
    create_archivist_action_ledger,
    load_archivist_action_ledger,
    update_archivist_action_ledger,
)
from lockin.archivist_actions import ArchivistActionError


GAME_ID = "11111111-1111-4111-8111-111111111111"
OTHER_GAME_ID = "22222222-2222-4222-8222-222222222222"

ASSIGNMENTS = [
    {"account_id": "ana", "player_name": "Ana", "is_archivist": False},
    {"account_id": "ben", "player_name": "Ben", "is_archivist": False},
    {
        "account_id": "archivist-account",
        "player_name": "Archivist",
        "is_archivist": True,
    },
]


class ArchivistActionStoreTests(unittest.TestCase):

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)

        self.paths_patch = patch.object(paths, "DATA", self.root)
        self.store_patch = patch.object(game_store, "DATA", self.root)

        self.paths_patch.start()
        self.store_patch.start()

        self.addCleanup(self.store_patch.stop)
        self.addCleanup(self.paths_patch.stop)
        self.addCleanup(self.temporary.cleanup)

        self._prepare_game(GAME_ID)
        self._prepare_game(OTHER_GAME_ID)

    def _prepare_game(self, game_id):
        game_store.write_game_json(
            game_id,
            "game_manifest.json",
            {"game_id": game_id, "status": "prepared"},
        )
        game_store.write_game_json(
            game_id,
            "player_assignments.json",
            ASSIGNMENTS,
        )

    def _create(self, game_id=GAME_ID):
        return create_archivist_action_ledger(game_id)

    def _saved(self, game_id=GAME_ID):
        return game_store.read_game_json(game_id, FILENAME)

    def _replace_saved(self, payload, game_id=GAME_ID):
        game_store.write_game_json(game_id, FILENAME, payload)

    def _start_day(self, game_id=GAME_ID, day=1):
        return update_archivist_action_ledger(
            game_id, "start_day", day
        )

    def _schedule(self, action_id="information_release", target="Test"):
        return update_archivist_action_ledger(
            GAME_ID, "schedule", action_id, target
        )["result"]["reservation_id"]

    def test_create_and_reload_empty_ledger(self):
        created = self._create()
        loaded = load_archivist_action_ledger(GAME_ID)

        self.assertEqual(created.game_id, GAME_ID)
        self.assertEqual(loaded.game_id, GAME_ID)
        self.assertEqual(loaded.current_day, 0)
        self.assertEqual(loaded.routine_remaining, 0)
        self.assertEqual(loaded.influence, 0)
        self.assertEqual(loaded.reservations, {})
        self.assertEqual(loaded.completed, {})
        self.assertEqual(loaded.cancelled, {})

    def test_new_ledger_is_persisted(self):
        self._create()
        stored = self._saved()

        self.assertEqual(stored["format_version"], 1)
        self.assertEqual(stored["game_id"], GAME_ID)
        self.assertEqual(stored["current_day"], 0)

    def test_ledger_cannot_be_created_twice(self):
        self._create()
        with self.assertRaises(ArchivistActionStoreError):
            self._create()

    def test_missing_ledger_is_rejected(self):
        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_first_day_resources_survive_reload(self):
        self._create()
        self._start_day()

        loaded = load_archivist_action_ledger(GAME_ID)

        self.assertEqual(loaded.current_day, 1)
        self.assertEqual(loaded.routine_remaining, 2)
        self.assertEqual(loaded.influence, 3)

    def test_scheduled_action_survives_reload(self):
        self._create()
        self._start_day()
        reservation_id = self._schedule(target="House discovery")

        loaded = load_archivist_action_ledger(GAME_ID)

        self.assertIn(reservation_id, loaded.reservations)
        self.assertEqual(
            loaded.reservations[reservation_id]["target"],
            "House discovery",
        )
        self.assertEqual(loaded.routine_remaining, 1)

    def test_completed_action_survives_reload(self):
        self._create()
        self._start_day()
        reservation_id = self._schedule("publish_evidence", "Evidence one")

        update_archivist_action_ledger(
            GAME_ID, "complete", reservation_id
        )
        loaded = load_archivist_action_ledger(GAME_ID)

        self.assertNotIn(reservation_id, loaded.reservations)
        self.assertIn(reservation_id, loaded.completed)
        self.assertEqual(
            loaded.completed[reservation_id]["status"], "completed"
        )

    def test_cancellation_and_refunds_survive_reload(self):
        self._create()
        self._start_day()
        reservation_id = self._schedule(
            "major_intervention", "House intervention"
        )

        result = update_archivist_action_ledger(
            GAME_ID, "cancel", reservation_id, "No longer required"
        )
        loaded = load_archivist_action_ledger(GAME_ID)

        self.assertEqual(result["result"]["status"], "cancelled")
        self.assertIn(reservation_id, loaded.cancelled)
        self.assertEqual(loaded.routine_remaining, 2)
        self.assertEqual(loaded.influence, 3)

    def test_technical_failure_refunds_resources(self):
        self._create()
        self._start_day()
        reservation_id = self._schedule(
            "major_complication", "Scheduled complication"
        )

        update_archivist_action_ledger(
            GAME_ID,
            "technical_failure",
            reservation_id,
            "Execution unavailable",
        )
        loaded = load_archivist_action_ledger(GAME_ID)

        self.assertEqual(loaded.routine_remaining, 2)
        self.assertEqual(loaded.influence, 3)
        self.assertEqual(
            loaded.cancelled[reservation_id]["status"],
            "technical_failure",
        )

    def test_strategic_failure_consumes_resources(self):
        self._create()
        self._start_day()
        reservation_id = self._schedule(
            "major_complication", "Planned complication"
        )

        update_archivist_action_ledger(
            GAME_ID,
            "strategic_failure",
            reservation_id,
            "The intervention failed",
        )
        loaded = load_archivist_action_ledger(GAME_ID)

        self.assertEqual(loaded.routine_remaining, 2)
        self.assertEqual(loaded.influence, 1)
        self.assertEqual(
            loaded.completed[reservation_id]["status"],
            "strategic_failure",
        )

    def test_next_day_resources_survive_reload(self):
        self._create()
        self._start_day()
        self._schedule("major_complication", "Day one action")
        self._start_day(day=2)

        loaded = load_archivist_action_ledger(GAME_ID)

        self.assertEqual(loaded.current_day, 2)
        self.assertEqual(loaded.routine_remaining, 2)
        self.assertEqual(loaded.influence, 2)

    def test_prior_day_cancellation_does_not_restore_routine_action(self):
        self._create()
        self._start_day()
        reservation_id = self._schedule()

        self._start_day(day=2)
        update_archivist_action_ledger(
            GAME_ID, "cancel", reservation_id, "Cancelled on day two"
        )

        loaded = load_archivist_action_ledger(GAME_ID)

        self.assertEqual(loaded.current_day, 2)
        self.assertEqual(loaded.routine_remaining, 2)

    def test_games_have_separate_ledgers(self):
        self._create(GAME_ID)
        self._create(OTHER_GAME_ID)
        self._start_day(GAME_ID)

        first = load_archivist_action_ledger(GAME_ID)
        second = load_archivist_action_ledger(OTHER_GAME_ID)

        self.assertEqual(first.current_day, 1)
        self.assertEqual(second.current_day, 0)

    def test_wrong_game_id_in_saved_store_is_rejected(self):
        self._create()
        stored = self._saved()
        stored["game_id"] = OTHER_GAME_ID
        self._replace_saved(stored)

        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_unsupported_store_version_is_rejected(self):
        self._create()
        stored = self._saved()
        stored["format_version"] = 999
        self._replace_saved(stored)

        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_boolean_store_version_is_rejected(self):
        self._create()
        stored = self._saved()
        stored["format_version"] = True
        self._replace_saved(stored)

        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_unexpected_store_field_is_rejected(self):
        self._create()
        stored = self._saved()
        stored["unexpected"] = True
        self._replace_saved(stored)

        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_boolean_game_day_is_rejected(self):
        self._create()
        stored = self._saved()
        stored["current_day"] = True
        self._replace_saved(stored)

        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_invalid_action_status_is_rejected(self):
        self._create()
        self._start_day()
        self._schedule()

        stored = self._saved()
        stored["reservations"][0]["status"] = "completed"
        self._replace_saved(stored)

        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_invalid_action_record_schema_is_rejected(self):
        self._create()
        self._start_day()
        self._schedule()

        stored = self._saved()
        stored["reservations"][0]["unexpected"] = "value"
        self._replace_saved(stored)

        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_boolean_action_cost_is_rejected(self):
        self._create()
        self._start_day()
        self._schedule()

        stored = self._saved()
        stored["reservations"][0]["routine_cost"] = True
        self._replace_saved(stored)

        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_invalid_action_reason_type_is_rejected(self):
        self._create()
        self._start_day()
        reservation_id = self._schedule("major_complication")

        update_archivist_action_ledger(
            GAME_ID,
            "strategic_failure",
            reservation_id,
            "Failure reason",
        )

        stored = self._saved()
        stored["completed"][0]["failure_reason"] = {"invalid": True}
        self._replace_saved(stored)

        with self.assertRaises(ArchivistActionStoreError):
            load_archivist_action_ledger(GAME_ID)

    def test_unknown_operation_is_rejected(self):
        self._create()
        with self.assertRaises(ArchivistActionStoreError):
            update_archivist_action_ledger(
                GAME_ID, "delete_everything"
            )

    def test_failed_operation_does_not_change_saved_state(self):
        self._create()
        self._start_day()
        before = self._saved()

        with self.assertRaises(ArchivistActionError):
            update_archivist_action_ledger(
                GAME_ID, "schedule", "unknown_action"
            )

        self.assertEqual(self._saved(), before)

    def test_invalid_game_manifest_is_rejected(self):
        game_store.write_game_json(
            GAME_ID,
            "game_manifest.json",
            {"game_id": OTHER_GAME_ID, "status": "prepared"},
        )

        with self.assertRaises(ArchivistActionStoreError):
            self._create()

    def test_unprepared_game_is_rejected(self):
        game_store.write_game_json(
            GAME_ID,
            "game_manifest.json",
            {"game_id": GAME_ID, "status": "active"},
        )

        with self.assertRaises(ArchivistActionStoreError):
            self._create()

    def test_game_without_exactly_one_archivist_is_rejected(self):
        game_store.write_game_json(
            GAME_ID,
            "player_assignments.json",
            [
                {"account_id": "ana", "is_archivist": False},
                {"account_id": "ben", "is_archivist": False},
            ],
        )

        with self.assertRaises(ArchivistActionStoreError):
            self._create()


if __name__ == "__main__":
    unittest.main()
