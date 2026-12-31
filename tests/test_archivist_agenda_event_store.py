import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import game_store
import paths
from lockin.archivist_agenda_event_store import (
    FILENAME,
    ArchivistAgendaEventStoreError,
    create_archivist_agenda_event_ledger,
    load_archivist_agenda_event_ledger,
    update_archivist_agenda_event_ledger,
)
GAME_ID = "11111111-1111-4111-8111-111111111111"
OTHER_GAME_ID = "22222222-2222-4222-8222-222222222222"
ASSIGNMENTS = [
    {
        "account_id": "guest-1",
        "player_name": "Guest One",
        "is_archivist": False,
    },
    {
        "account_id": "guest-2",
        "player_name": "Guest Two",
        "is_archivist": False,
    },
    {
        "account_id": "archivist-1",
        "player_name": "Archivist",
        "is_archivist": True,
    },
]
class ArchivistAgendaEventStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.data_dir = Path(self.temp_dir.name)
        self.paths_patch = patch.object(paths, "DATA", self.data_dir)
        self.game_store_patch = patch.object(
            game_store,
            "DATA",
            self.data_dir,
        )
        self.paths_patch.start()
        self.game_store_patch.start()
        self.addCleanup(self.paths_patch.stop)
        self.addCleanup(self.game_store_patch.stop)
        self._prepare_game(GAME_ID)
        self._prepare_game(OTHER_GAME_ID)
    def _prepare_game(self, game_id, assignments=None, status="prepared"):
        if assignments is None:
            assignments = ASSIGNMENTS
        game_dir = self.data_dir / "games" / game_id
        game_dir.mkdir(parents=True, exist_ok=True)
        game_store.write_game_json(
            game_id,
            "game_manifest.json",
            {
                "game_id": game_id,
                "status": status,
            },
        )
        game_store.write_game_json(
            game_id,
            "player_assignments.json",
            {
                "assignments": assignments,
            },
        )
    def _create(self, game_id=GAME_ID):
        return create_archivist_agenda_event_ledger(game_id)
    def _saved_store(self, game_id=GAME_ID):
        game_dir = self.data_dir / "games" / game_id
        store_path = game_dir / FILENAME
        with store_path.open("r", encoding="utf-8") as file:
            import json
            return json.load(file)
    def _replace_saved_store(self, payload, game_id=GAME_ID):
        import json
        game_dir = self.data_dir / "games" / game_id
        game_dir.mkdir(parents=True, exist_ok=True)
        store_path = game_dir / FILENAME
        with store_path.open("w", encoding="utf-8") as file:
            json.dump(payload, file)
    def _timestamp(self, minutes=0):
        return (
            datetime.now(timezone.utc) + timedelta(minutes=minutes)
        ).replace(microsecond=0).isoformat()
    def _register_opportunity(self, ledger, opportunity_id="opportunity-1"):
        available_at = datetime.now(timezone.utc).replace(microsecond=0)
        deadline_at = available_at + timedelta(minutes=30)
        return update_archivist_agenda_event_ledger(
            GAME_ID,
            "register_opportunity",
            {
                "opportunity_id": opportunity_id,
                "opportunity_type": "timely_intervention",
                "available_at": available_at.isoformat(),
                "deadline_at": deadline_at.isoformat(),
            },
        )
    def test_creates_empty_persistent_ledger(self):
        ledger = self._create()
        self.assertEqual(ledger.all_events(), [])
        stored = self._saved_store()
        self.assertEqual(stored["game_id"], GAME_ID)
        self.assertEqual(stored["format_version"], 1)
        self.assertEqual(stored["events"], [])
    def test_rejects_duplicate_ledger_creation(self):
        self._create()
        with self.assertRaises(ArchivistAgendaEventStoreError):
            self._create()
    def test_empty_ledger_survives_reload(self):
        self._create()
        ledger = load_archivist_agenda_event_ledger(GAME_ID)
        self.assertEqual(ledger.all_events(), [])
    def test_records_and_reloads_accepted_obligation(self):
        self._create()
        update_archivist_agenda_event_ledger(
            GAME_ID,
            "record_obligation_accepted",
            {
                "obligation_id": "obligation-1",
                "guest_id": "guest-1",
                "source_type": "structured_interaction",
                "source_id": "interaction-1",
            },
        )
        ledger = load_archivist_agenda_event_ledger(GAME_ID)
        events = ledger.all_events()
        self.assertEqual(len(events), 1)
        self.assertEqual(
            events[0]["event_type"],
            "obligation_accepted",
        )
        self.assertEqual(events[0]["actor_id"], "guest-1")
    def test_opportunity_and_resolution_survive_reload(self):
        self._create()
        available_at = datetime.now(timezone.utc).replace(microsecond=0)
        update_archivist_agenda_event_ledger(
            GAME_ID,
            "register_opportunity",
            {
                "opportunity_id": "opportunity-1",
                "opportunity_type": "timely_intervention",
                "available_at": available_at.isoformat(),
                "deadline_at": (
                    available_at + timedelta(minutes=30)
                ).isoformat(),
            },
        )
        update_archivist_agenda_event_ledger(
            GAME_ID,
            "record_opportunity_resolved",
            {
                "opportunity_id": "opportunity-1",
                "source_type": "archivist_action",
                "source_id": "action-1",
                "occurred_at": (
                    available_at + timedelta(minutes=5)
                ).isoformat(),
            },
        )
        ledger = load_archivist_agenda_event_ledger(GAME_ID)
        self.assertEqual(len(ledger.all_events()), 1)
        with self.assertRaises(ArchivistAgendaEventStoreError):
            update_archivist_agenda_event_ledger(
                GAME_ID,
                "record_opportunity_resolved",
                {
                    "opportunity_id": "opportunity-1",
                    "source_type": "archivist_action",
                    "source_id": "action-2",
                    "occurred_at": (
                        available_at + timedelta(minutes=6)
                    ).isoformat(),
                },
            )
    def test_records_and_reloads_linked_commitment(self):
        self._create()
        update_archivist_agenda_event_ledger(
            GAME_ID,
            "record_obligation_accepted",
            {
                "obligation_id": "obligation-1",
                "guest_id": "guest-1",
                "source_type": "structured_interaction",
                "source_id": "interaction-1",
            },
        )
        update_archivist_agenda_event_ledger(
            GAME_ID,
            "record_commitment_secured",
            {
                "obligation_id": "obligation-1",
                "guest_id": "guest-1",
                "commitment_id": "commitment-1",
                "source_type": "consequence",
                "source_id": "consequence-1",
                "occurred_at": self._timestamp(5),
            },
        )
        ledger = load_archivist_agenda_event_ledger(GAME_ID)
        events = ledger.all_events()
        self.assertEqual(len(events), 2)
        self.assertEqual(
            events[1]["event_type"],
            "commitment_secured",
        )
    def test_games_have_separate_histories(self):
        self._create(GAME_ID)
        self._create(OTHER_GAME_ID)
        update_archivist_agenda_event_ledger(
            GAME_ID,
            "record_obligation_accepted",
            {
                "obligation_id": "obligation-1",
                "guest_id": "guest-1",
                "source_type": "structured_interaction",
                "source_id": "interaction-1",
            },
        )
        first = load_archivist_agenda_event_ledger(GAME_ID)
        second = load_archivist_agenda_event_ledger(OTHER_GAME_ID)
        self.assertEqual(len(first.all_events()), 1)
        self.assertEqual(len(second.all_events()), 0)
    def test_closed_game_rejects_new_events(self):
        self._create()
        self._prepare_game(GAME_ID, status="closed")
        with self.assertRaises(ArchivistAgendaEventStoreError):
            update_archivist_agenda_event_ledger(
                GAME_ID,
                "record_obligation_accepted",
                {
                    "obligation_id": "obligation-1",
                    "guest_id": "guest-1",
                    "source_type": "structured_interaction",
                    "source_id": "interaction-1",
                },
            )
    def test_closed_game_history_remains_readable(self):
        self._create()
        self._prepare_game(GAME_ID, status="closed")
        ledger = load_archivist_agenda_event_ledger(GAME_ID)
        self.assertEqual(ledger.all_events(), [])
    def test_rejects_unsupported_store_version(self):
        self._create()
        stored = self._saved_store()
        stored["format_version"] = 999
        self._replace_saved_store(stored)
        with self.assertRaises(ArchivistAgendaEventStoreError):
            load_archivist_agenda_event_ledger(GAME_ID)
    def test_rejects_store_for_another_game(self):
        self._create()
        stored = self._saved_store()
        stored["game_id"] = OTHER_GAME_ID
        self._replace_saved_store(stored)
        with self.assertRaises(ArchivistAgendaEventStoreError):
            load_archivist_agenda_event_ledger(GAME_ID)
    def test_rejects_unexpected_store_fields(self):
        self._create()
        stored = self._saved_store()
        stored["unexpected"] = True
        self._replace_saved_store(stored)
        with self.assertRaises(ArchivistAgendaEventStoreError):
            load_archivist_agenda_event_ledger(GAME_ID)
    def test_rejects_non_list_event_history(self):
        self._create()
        stored = self._saved_store()
        stored["events"] = {}
        self._replace_saved_store(stored)
        with self.assertRaises(ArchivistAgendaEventStoreError):
            load_archivist_agenda_event_ledger(GAME_ID)
    def test_rejects_malformed_event_schema(self):
        self._create()
        update_archivist_agenda_event_ledger(
            GAME_ID,
            "record_obligation_accepted",
            {
                "obligation_id": "obligation-1",
                "guest_id": "guest-1",
                "source_type": "structured_interaction",
                "source_id": "interaction-1",
            },
        )
        stored = self._saved_store()
        del stored["events"][0]["metadata"]
        self._replace_saved_store(stored)
        with self.assertRaises(ArchivistAgendaEventStoreError):
            load_archivist_agenda_event_ledger(GAME_ID)
    def test_rejects_assignment_without_archivist(self):
        assignments = [
            assignment
            for assignment in ASSIGNMENTS
            if not assignment["is_archivist"]
        ]
        self._prepare_game(GAME_ID, assignments=assignments)
        with self.assertRaises(ArchivistAgendaEventStoreError):
            self._create()
    def test_rejects_duplicate_guest_assignments(self):
        assignments = [
            ASSIGNMENTS[0],
            ASSIGNMENTS[0],
            ASSIGNMENTS[2],
        ]
        self._prepare_game(GAME_ID, assignments=assignments)
        with self.assertRaises(ArchivistAgendaEventStoreError):
            self._create()
if __name__ == "__main__":
    unittest.main()
