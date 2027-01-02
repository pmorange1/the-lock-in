
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game_store
import paths

from lockin.archivist_interaction_store import (
    FILENAME,
    ArchivistInteractionStoreError,
    create_archivist_offer,
    list_archivist_offers,
    list_guest_offers,
    respond_to_archivist_offer,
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


class ArchivistInteractionStoreTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.data_dir = Path(self.temp_dir.name)

        self.paths_patch = patch.object(
            paths,
            "DATA",
            self.data_dir,
        )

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

    def _prepare_game(
        self,
        game_id,
        assignments=None,
    ):
        if assignments is None:
            assignments = ASSIGNMENTS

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
            assignments,
        )

    def _create_offer(
        self,
        game_id=GAME_ID,
        recipient="guest-1",
        offer_type="gameplay_opportunity",
    ):
        return create_archivist_offer(
            game_id,
            "archivist-1",
            recipient,
            offer_type,
        )

    def _saved_store(self, game_id=GAME_ID):
        path = game_store.game_file(
            game_id,
            FILENAME,
        )

        with path.open("r", encoding="utf-8") as file:
            return json.load(file)

    def _replace_saved_store(
        self,
        payload,
        game_id=GAME_ID,
    ):
        path = game_store.game_file(
            game_id,
            FILENAME,
        )

        with path.open("w", encoding="utf-8") as file:
            json.dump(payload, file)

    def test_creates_and_persists_offer(self):
        offer = self._create_offer()

        self.assertEqual(offer["game_id"], GAME_ID)
        self.assertEqual(
            offer["archivist_account_id"],
            "archivist-1",
        )
        self.assertEqual(
            offer["recipient_account_id"],
            "guest-1",
        )
        self.assertEqual(
            offer["offer_type"],
            "gameplay_opportunity",
        )
        self.assertEqual(offer["status"], "pending")
        self.assertIsNone(offer["responded_at"])

        stored = self._saved_store()

        self.assertEqual(len(stored["offers"]), 1)
        self.assertEqual(
            stored["offers"][0]["offer_id"],
            offer["offer_id"],
        )

    def test_guest_can_accept_offer_once(self):
        offer = self._create_offer()

        response = respond_to_archivist_offer(
            GAME_ID,
            offer["offer_id"],
            "guest-1",
            True,
        )

        self.assertEqual(response["status"], "accepted")
        self.assertIsInstance(
            response["responded_at"],
            str,
        )

        with self.assertRaises(ArchivistInteractionStoreError):
            respond_to_archivist_offer(
                GAME_ID,
                offer["offer_id"],
                "guest-1",
                False,
            )

    def test_guest_can_decline_offer(self):
        offer = self._create_offer()

        response = respond_to_archivist_offer(
            GAME_ID,
            offer["offer_id"],
            "guest-1",
            False,
        )

        self.assertEqual(response["status"], "declined")
        self.assertIsInstance(
            response["responded_at"],
            str,
        )

    def test_other_guest_cannot_respond(self):
        offer = self._create_offer()

        with self.assertRaises(ArchivistInteractionStoreError):
            respond_to_archivist_offer(
                GAME_ID,
                offer["offer_id"],
                "guest-2",
                True,
            )

    def test_non_guest_cannot_respond(self):
        offer = self._create_offer()

        with self.assertRaises(ArchivistInteractionStoreError):
            respond_to_archivist_offer(
                GAME_ID,
                offer["offer_id"],
                "unknown-account",
                True,
            )

    def test_only_archivist_can_create_offer(self):
        with self.assertRaises(ArchivistInteractionStoreError):
            create_archivist_offer(
                GAME_ID,
                "guest-1",
                "guest-2",
                "gameplay_opportunity",
            )

    def test_only_assigned_guest_can_be_recipient(self):
        with self.assertRaises(ArchivistInteractionStoreError):
            create_archivist_offer(
                GAME_ID,
                "archivist-1",
                "unknown-account",
                "gameplay_opportunity",
            )

    def test_only_archivist_can_list_all_offers(self):
        self._create_offer()

        with self.assertRaises(ArchivistInteractionStoreError):
            list_archivist_offers(
                GAME_ID,
                "guest-1",
            )

    def test_guest_only_sees_own_offers(self):
        self._create_offer(recipient="guest-1")
        self._create_offer(recipient="guest-2")

        first_guest_offers = list_guest_offers(
            GAME_ID,
            "guest-1",
        )

        second_guest_offers = list_guest_offers(
            GAME_ID,
            "guest-2",
        )

        self.assertEqual(len(first_guest_offers), 1)
        self.assertEqual(len(second_guest_offers), 1)

        self.assertEqual(
            first_guest_offers[0]["recipient_account_id"],
            "guest-1",
        )

        self.assertEqual(
            second_guest_offers[0]["recipient_account_id"],
            "guest-2",
        )

    def test_rejects_unsupported_offer_type(self):
        with self.assertRaises(ArchivistInteractionStoreError):
            self._create_offer(
                offer_type="unapproved_offer",
            )

    def test_rejects_non_boolean_response(self):
        offer = self._create_offer()

        with self.assertRaises(ArchivistInteractionStoreError):
            respond_to_archivist_offer(
                GAME_ID,
                offer["offer_id"],
                "guest-1",
                "accepted",
            )

    def test_games_have_separate_offer_histories(self):
        first = self._create_offer(GAME_ID)

        second = self._create_offer(
            OTHER_GAME_ID,
            recipient="guest-1",
        )

        first_offers = list_archivist_offers(
            GAME_ID,
            "archivist-1",
        )

        second_offers = list_archivist_offers(
            OTHER_GAME_ID,
            "archivist-1",
        )

        self.assertEqual(len(first_offers), 1)
        self.assertEqual(len(second_offers), 1)

        self.assertEqual(
            first_offers[0]["offer_id"],
            first["offer_id"],
        )

        self.assertEqual(
            second_offers[0]["offer_id"],
            second["offer_id"],
        )

    def test_rejects_unexpected_store_fields(self):
        self._create_offer()

        stored = self._saved_store()
        stored["unexpected"] = True

        self._replace_saved_store(stored)

        with self.assertRaises(ArchivistInteractionStoreError):
            list_archivist_offers(
                GAME_ID,
                "archivist-1",
            )

    def test_rejects_malformed_offer_schema(self):
        self._create_offer()

        stored = self._saved_store()
        del stored["offers"][0]["offer_type"]

        self._replace_saved_store(stored)

        with self.assertRaises(ArchivistInteractionStoreError):
            list_archivist_offers(
                GAME_ID,
                "archivist-1",
            )

    def test_rejects_offer_with_wrong_archivist(self):
        self._create_offer()

        stored = self._saved_store()
        stored["offers"][0]["archivist_account_id"] = "guest-2"

        self._replace_saved_store(stored)

        with self.assertRaises(ArchivistInteractionStoreError):
            list_archivist_offers(
                GAME_ID,
                "archivist-1",
            )

    def test_rejects_offer_with_wrong_recipient(self):
        self._create_offer()

        stored = self._saved_store()
        stored["offers"][0]["recipient_account_id"] = "unknown-account"

        self._replace_saved_store(stored)

        with self.assertRaises(ArchivistInteractionStoreError):
            list_archivist_offers(
                GAME_ID,
                "archivist-1",
            )

    def test_rejects_pending_offer_with_response_timestamp(self):
        self._create_offer()

        stored = self._saved_store()
        stored["offers"][0]["responded_at"] = (
            "2026-12-31T12:00:00Z"
        )

        self._replace_saved_store(stored)

        with self.assertRaises(ArchivistInteractionStoreError):
            list_archivist_offers(
                GAME_ID,
                "archivist-1",
            )

    def test_rejects_accepted_offer_without_response_timestamp(self):
        self._create_offer()

        stored = self._saved_store()
        stored["offers"][0]["status"] = "accepted"
        stored["offers"][0]["responded_at"] = None

        self._replace_saved_store(stored)

        with self.assertRaises(ArchivistInteractionStoreError):
            list_archivist_offers(
                GAME_ID,
                "archivist-1",
            )

    def test_rejects_offer_with_invalid_timestamp(self):
        self._create_offer()

        stored = self._saved_store()
        stored["offers"][0]["created_at"] = "not-a-timestamp"

        self._replace_saved_store(stored)

        with self.assertRaises(ArchivistInteractionStoreError):
            list_archivist_offers(
                GAME_ID,
                "archivist-1",
            )

    def test_does_not_store_messages_or_commitment_terms(self):
        self._create_offer()

        stored = self._saved_store()
        offer = stored["offers"][0]

        self.assertEqual(
            set(offer),
            {
                "offer_id",
                "game_id",
                "archivist_account_id",
                "recipient_account_id",
                "offer_type",
                "status",
                "created_at",
                "responded_at",
            },
        )

        self.assertNotIn("message", offer)
        self.assertNotIn("conversation", offer)
        self.assertNotIn("commitment_terms", offer)


if __name__ == "__main__":
    unittest.main()
