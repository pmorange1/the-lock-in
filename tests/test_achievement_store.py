
"""Tests for persistent achievement ledger storage."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game_store
import paths
from lockin.achievement_store import (
    create_achievement_ledger,
    load_achievement_ledger,
    save_achievement_ledger,
)
from lockin.achievements import AchievementError


GAME_ID = "11111111-1111-4111-8111-111111111111"
OTHER_GAME_ID = "22222222-2222-4222-8222-222222222222"

DEFINITIONS = {
    "role": {"witness": ("detail_one", "detail_two")},
    "personal": {"protect_1": ("milestone_1", "milestone_2")},
}


class AchievementStoreTests(unittest.TestCase):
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
            [
                {"account_id": "ana", "player_name": "Ana", "is_archivist": False},
                {"account_id": "ben", "player_name": "Ben", "is_archivist": False},
                {
                    "account_id": "archivist-account",
                    "player_name": "Archivist",
                    "is_archivist": True,
                },
            ],
        )

    def test_create_and_reload_empty_ledger(self):
        created = create_achievement_ledger(GAME_ID, DEFINITIONS)
        loaded = load_achievement_ledger(GAME_ID)

        self.assertEqual(loaded.game_id, GAME_ID)
        self.assertEqual(loaded.players, {"ana", "ben"})
        self.assertEqual(loaded.archivist_id, "archivist-account")
        self.assertEqual(loaded.events, {})
        self.assertEqual(created.objectives, loaded.objectives)

    def test_pending_and_verified_events_survive_reload(self):
        ledger = create_achievement_ledger(GAME_ID, DEFINITIONS)

        for event_id, criterion, source_id in (
            ("event-1", "detail_one", "source-1"),
            ("event-2", "detail_two", "source-2"),
        ):
            ledger.record(
                event_id=event_id,
                player_id="ana",
                category="role",
                objective_id="witness",
                criterion_id=criterion,
                source_type="game_event",
                source_id=source_id,
                occurred_at="2026-12-26T12:00:00Z",
            )

        ledger.verify("event-2", "archivist-account")
        save_achievement_ledger(ledger)

        loaded = load_achievement_ledger(GAME_ID)

        self.assertEqual(loaded.events["event-1"]["status"], "pending")
        self.assertEqual(loaded.events["event-2"]["status"], "verified")
        self.assertEqual(
            loaded.objective_points("ana", "role", "witness"), 1
        )
        self.assertEqual(
            loaded.events["event-2"]["verified_by"], "archivist-account"
        )

    def test_personal_event_metadata_survives_reload(self):
        ledger = create_achievement_ledger(GAME_ID, DEFINITIONS)

        metadata = {
            "target_id": "ben",
            "route_id": "route-1",
            "action_id": "action-1",
        }

        ledger.record(
            event_id="personal-event",
            player_id="ana",
            category="personal",
            objective_id="protect_1",
            criterion_id="milestone_1",
            source_type="protection_action",
            source_id="protection-source-1",
            occurred_at="2026-12-26T12:00:00Z",
            source_metadata=metadata,
        )

        ledger.verify("personal-event", "archivist-account")
        save_achievement_ledger(ledger)

        loaded = load_achievement_ledger(GAME_ID)

        self.assertEqual(
            loaded.events["personal-event"]["source_metadata"],
            metadata,
        )
        self.assertEqual(
            loaded.objective_points("ana", "personal", "protect_1"),
            1,
        )
        self.assertEqual(
            loaded.events["personal-event"]["status"],
            "verified",
        )

    def test_ledger_cannot_be_created_twice(self):
        create_achievement_ledger(GAME_ID, DEFINITIONS)
        with self.assertRaises(AchievementError):
            create_achievement_ledger(GAME_ID, DEFINITIONS)

    def test_saved_ledger_must_match_game_assignments(self):
        create_achievement_ledger(GAME_ID, DEFINITIONS)

        game_store.write_game_json(
            GAME_ID,
            "player_assignments.json",
            [
                {
                    "account_id": "different-player",
                    "player_name": "Different",
                    "is_archivist": False,
                },
                {"account_id": "ben", "player_name": "Ben", "is_archivist": False},
                {
                    "account_id": "archivist-account",
                    "player_name": "Archivist",
                    "is_archivist": True,
                },
            ],
        )

        with self.assertRaises(AchievementError):
            load_achievement_ledger(GAME_ID)

    def test_ledger_is_isolated_to_its_game(self):
        create_achievement_ledger(GAME_ID, DEFINITIONS)
        with self.assertRaises(AchievementError):
            load_achievement_ledger(OTHER_GAME_ID)


if __name__ == "__main__":
    unittest.main()
