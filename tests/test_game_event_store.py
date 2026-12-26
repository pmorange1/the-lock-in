
"""Tests for persistent, game-scoped gameplay event storage."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game_store
import multiprocessing
from queue import Empty
import paths
from lockin.game_event_store import (
    EVENTS_FILENAME,
    GameEventStoreError,
    load_game_event_ledger,
    record_game_event,
)


GAME_ID = "11111111-1111-4111-8111-111111111111"
OTHER_GAME_ID = "22222222-2222-4222-8222-222222222222"

def _record_event_in_process(start_event, result_queue, source_id):
    """Attempt a concurrent event write in a separate process."""

    start_event.wait(timeout=10)

    try:
        record_game_event(
            game_id=GAME_ID,
            actor_id="ana",
            event_type="disclosure",
            source_type="consequence",
            source_id=source_id,
            metadata={"subject_id": source_id},
        )
        result_queue.put("success")
    except Exception as error:
        result_queue.put(f"error: {error}")

ASSIGNMENTS = [
    {
        "account_id": "ana",
        "player_name": "Ana",
        "is_archivist": False,
    },
    {
        "account_id": "ben",
        "player_name": "Ben",
        "is_archivist": False,
    },
    {
        "account_id": "archivist-account",
        "player_name": "Archivist",
        "is_archivist": True,
    },
]


class GameEventStoreTests(unittest.TestCase):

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
            {
                "game_id": game_id,
                "status": "prepared",
            },
        )

        game_store.write_game_json(
            game_id,
            "player_assignments.json",
            ASSIGNMENTS,
        )

    def _record(self, game_id=GAME_ID, **overrides):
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

        return record_game_event(
            game_id=game_id,
            **values,
        )

    def _saved_store(self, game_id=GAME_ID):
        return game_store.read_game_json(
            game_id,
            EVENTS_FILENAME,
        )

    def _replace_saved_store(self, stored, game_id=GAME_ID):
        game_store.write_game_json(
            game_id,
            EVENTS_FILENAME,
            stored,
        )

    def test_empty_game_loads_an_empty_ledger(self):
        ledger = load_game_event_ledger(GAME_ID)

        self.assertEqual(ledger.game_id, GAME_ID)
        self.assertEqual(ledger.players, {"ana", "ben"})
        self.assertEqual(ledger.all_events(), [])

    def test_archivist_is_not_a_guest_event_actor(self):
        ledger = load_game_event_ledger(GAME_ID)

        self.assertNotIn("archivist-account", ledger.players)

        with self.assertRaises(GameEventStoreError):
            self._record(actor_id="archivist-account")

    def test_event_is_persisted(self):
        event = self._record()

        stored = self._saved_store()

        self.assertEqual(stored["version"], 1)
        self.assertEqual(stored["game_id"], GAME_ID)
        self.assertEqual(len(stored["events"]), 1)
        self.assertEqual(
            stored["events"][0]["event_id"],
            event["event_id"],
        )

    def test_event_survives_reload_with_same_identity(self):
        original = self._record()

        loaded = load_game_event_ledger(GAME_ID)
        restored = loaded.get(original["event_id"])

        self.assertIsNotNone(restored)
        self.assertEqual(restored["event_id"], original["event_id"])
        self.assertEqual(
            restored["occurred_at"],
            original["occurred_at"],
        )
        self.assertEqual(
            restored["metadata"],
            original["metadata"],
        )

    def test_multiple_events_survive_reload(self):
        first = self._record()

        second = self._record(
            source_id="disclosure-2",
            metadata={"subject_id": "fact-2"},
        )

        loaded = load_game_event_ledger(GAME_ID)

        self.assertEqual(len(loaded.all_events()), 2)
        self.assertIsNotNone(loaded.get(first["event_id"]))
        self.assertIsNotNone(loaded.get(second["event_id"]))

    def test_duplicate_source_is_rejected_after_reload(self):
        self._record()

        # A fresh load must still know that this source was used.
        load_game_event_ledger(GAME_ID)

        with self.assertRaises(GameEventStoreError):
            self._record()

        self.assertEqual(len(self._saved_store()["events"]), 1)

    def test_failed_event_is_not_written(self):
        with self.assertRaises(GameEventStoreError):
            self._record(actor_id="unassigned-account")

        self.assertIsNone(self._saved_store())

    def test_private_message_content_is_rejected(self):
        with self.assertRaises(GameEventStoreError):
            self._record(
                metadata={
                    "subject_id": "fact-1",
                    "message": "Private message contents",
                },
            )

        self.assertIsNone(self._saved_store())

    def test_games_have_separate_event_histories(self):
        first = self._record(game_id=GAME_ID)

        other_ledger = load_game_event_ledger(OTHER_GAME_ID)

        self.assertEqual(other_ledger.all_events(), [])
        self.assertIsNone(other_ledger.get(first["event_id"]))

        self._record(
            game_id=OTHER_GAME_ID,
            source_id="other-game-disclosure",
        )

        self.assertEqual(len(load_game_event_ledger(GAME_ID).all_events()), 1)
        self.assertEqual(
            len(load_game_event_ledger(OTHER_GAME_ID).all_events()),
            1,
        )

    def test_rejects_unsupported_store_version(self):
        self._record()

        stored = self._saved_store()
        stored["version"] = 999
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_store_for_another_game(self):
        self._record()

        stored = self._saved_store()
        stored["game_id"] = OTHER_GAME_ID
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_event_for_another_game(self):
        self._record()

        stored = self._saved_store()
        stored["events"][0]["game_id"] = OTHER_GAME_ID
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_invalid_event_id(self):
        self._record()

        stored = self._saved_store()
        stored["events"][0]["event_id"] = "not-a-uuid"
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_duplicate_event_ids(self):
        self._record()

        stored = self._saved_store()
        duplicate = dict(stored["events"][0])
        stored["events"].append(duplicate)
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_invalid_timestamp(self):
        self._record()

        stored = self._saved_store()
        stored["events"][0]["occurred_at"] = "not-a-timestamp"
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_timestamp_without_timezone(self):
        self._record()

        stored = self._saved_store()
        stored["events"][0]["occurred_at"] = "2026-12-26T12:00:00"
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_unassigned_actor_in_saved_history(self):
        self._record()

        stored = self._saved_store()
        stored["events"][0]["actor_id"] = "unassigned-account"
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_duplicate_sources_in_saved_history(self):
        self._record()

        stored = self._saved_store()
        duplicate = dict(stored["events"][0])
        duplicate["event_id"] = (
            "33333333-3333-4333-8333-333333333333"
        )
        stored["events"].append(duplicate)
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_private_content_in_saved_metadata(self):
        self._record()

        stored = self._saved_store()
        stored["events"][0]["metadata"] = {
            "message": "Private conversation contents",
        }
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_non_list_event_history(self):
        self._record()

        stored = self._saved_store()
        stored["events"] = {}
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_game_without_archivist_assignment(self):
        assignments = [
            item for item in ASSIGNMENTS
            if not item["is_archivist"]
        ]

        game_store.write_game_json(
            GAME_ID,
            "player_assignments.json",
            assignments,
        )

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_game_with_duplicate_guest_assignments(self):
        assignments = [
            dict(ASSIGNMENTS[0]),
            dict(ASSIGNMENTS[0]),
            dict(ASSIGNMENTS[2]),
        ]

        game_store.write_game_json(
            GAME_ID,
            "player_assignments.json",
            assignments,
        )

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    
    def test_rejects_unexpected_store_fields(self):
        self._record()
        stored = self._saved_store()
        stored["unexpected"] = True
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_unexpected_event_fields(self):
        self._record()
        stored = self._saved_store()
        stored["events"][0]["unexpected"] = True
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_missing_event_fields(self):
        self._record()
        stored = self._saved_store()
        del stored["events"][0]["metadata"]
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)

    def test_rejects_boolean_store_version(self):
        self._record()
        stored = self._saved_store()
        stored["version"] = True
        self._replace_saved_store(stored)

        with self.assertRaises(GameEventStoreError):
            load_game_event_ledger(GAME_ID)


    def test_closed_game_history_remains_readable(self):
        original = self._record()

        game_store.write_game_json(
            GAME_ID,
            "game_manifest.json",
            {
                "game_id": GAME_ID,
                "status": "closed",
            },
        )

        ledger = load_game_event_ledger(GAME_ID)

        self.assertEqual(len(ledger.all_events()), 1)
        self.assertEqual(
            ledger.get(original["event_id"])["event_id"],
            original["event_id"],
        )

    def test_rejects_recording_events_for_closed_game(self):
        game_store.write_game_json(
            GAME_ID,
            "game_manifest.json",
            {
                "game_id": GAME_ID,
                "status": "closed",
            },
        )

        with self.assertRaises(GameEventStoreError):
            self._record()

        self.assertIsNone(self._saved_store())

    def test_concurrent_process_writes_preserve_every_event(self):
        if "fork" not in multiprocessing.get_all_start_methods():
            self.skipTest("This test requires the Unix fork start method.")

        context = multiprocessing.get_context("fork")
        start_event = context.Event()
        result_queue = context.Queue()

        process_count = 6
        processes = [
            context.Process(
                target=_record_event_in_process,
                args=(
                    start_event,
                    result_queue,
                    f"concurrent-disclosure-{index}",
                ),
            )
            for index in range(process_count)
        ]

        try:
            for process in processes:
                process.start()

            start_event.set()

            results = [
                result_queue.get(timeout=20)
                for _ in range(process_count)
            ]

            for process in processes:
                process.join(timeout=20)

            self.assertEqual(results, ["success"] * process_count)

            for process in processes:
                self.assertEqual(process.exitcode, 0)

            ledger = load_game_event_ledger(GAME_ID)

            self.assertEqual(
                len(ledger.all_events()),
                process_count,
            )

            self.assertEqual(
                {
                    event["source_id"]
                    for event in ledger.all_events()
                },
                {
                    f"concurrent-disclosure-{index}"
                    for index in range(process_count)
                },
            )

        finally:
            for process in processes:
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5)

            result_queue.close()
            result_queue.join_thread()


if __name__ == "__main__":
    unittest.main()
