
"""Tests for persistent, game-scoped evidence storage."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game_store
import paths

from lockin.evidence import EvidenceLedger
from lockin.evidence_store import (
    EVIDENCE_FILENAME,
    EvidenceStoreError,
    load_evidence_ledger,
    save_evidence_ledger,
)


GAME_ID = "11111111-1111-4111-8111-111111111111"
OTHER_GAME_ID = "22222222-2222-4222-8222-222222222222"


class EvidenceStoreTests(unittest.TestCase):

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

    def _ledger(self):
        ledger = EvidenceLedger(archivist="archivist")

        ledger.add(
            evidence_id="evidence-1",
            creator="ana",
            title="The letter",
            content="Original evidence content",
            source="A sealed envelope",
            visibility="house",
            house_original=True,
            day=1,
        )

        ledger.discover(
            evidence_id="evidence-1",
            discoverer="ben",
            day=2,
            visibility="house",
        )

        ledger.challenge(
            evidence_id="evidence-1",
            challenger="ana",
            challenge_type="context",
            claim="The letter may be incomplete.",
            visibility="house",
            day=2,
        )

        ledger.conceal_discovery(
            discovery_id=1,
            concealer="ben",
            day=2,
            duration_days=2,
        )

        return ledger

    def _saved_store(self, game_id=GAME_ID):
        return game_store.read_game_json(
            game_id,
            EVIDENCE_FILENAME,
        )

    def _replace_saved_store(self, stored, game_id=GAME_ID):
        game_store.write_game_json(
            game_id,
            EVIDENCE_FILENAME,
            stored,
        )

    def test_empty_game_loads_empty_ledger(self):
        ledger = load_evidence_ledger(GAME_ID)

        self.assertEqual(ledger.evidence, {})
        self.assertEqual(ledger.discoveries, [])
        self.assertEqual(ledger.challenges, [])
        self.assertEqual(ledger.concealments, [])

    def test_evidence_and_provenance_survive_reload(self):
        original = self._ledger()
        save_evidence_ledger(GAME_ID, original)

        restored = load_evidence_ledger(
            GAME_ID,
            archivist="archivist",
        )

        self.assertEqual(
            restored.evidence,
            original.evidence,
        )
        self.assertEqual(
            restored.discoveries,
            original.discoveries,
        )
        self.assertEqual(
            restored.challenges,
            original.challenges,
        )
        self.assertEqual(
            restored.concealments,
            original.concealments,
        )

    def test_recipient_sets_survive_round_trip(self):
        original = self._ledger()
        save_evidence_ledger(GAME_ID, original)

        restored = load_evidence_ledger(GAME_ID)

        self.assertEqual(
            restored.evidence["evidence-1"]["recipients"],
            {"ana"},
        )
        self.assertEqual(
            restored.discoveries[0]["recipients"],
            {"ben"},
        )
        self.assertEqual(
            restored.challenges[0]["recipients"],
            {"ana"},
        )

    def test_next_record_ids_survive_round_trip(self):
        original = self._ledger()
        save_evidence_ledger(GAME_ID, original)

        restored = load_evidence_ledger(GAME_ID)

        self.assertEqual(restored._next_discovery_id, 2)
        self.assertEqual(restored._next_challenge_id, 2)
        self.assertEqual(restored._next_concealment_id, 2)

    def test_games_have_separate_evidence_histories(self):
        save_evidence_ledger(GAME_ID, self._ledger())

        other = load_evidence_ledger(OTHER_GAME_ID)

        self.assertEqual(other.evidence, {})
        self.assertEqual(other.discoveries, [])

    def test_store_has_expected_schema(self):
        save_evidence_ledger(GAME_ID, self._ledger())

        stored = self._saved_store()

        self.assertEqual(stored["version"], 1)
        self.assertEqual(stored["game_id"], GAME_ID)
        self.assertEqual(
            set(stored),
            {
                "version",
                "game_id",
                "evidence",
                "discoveries",
                "challenges",
                "concealments",
                "next_discovery_id",
                "next_challenge_id",
                "next_concealment_id",
            },
        )

    def test_rejects_unsupported_version(self):
        save_evidence_ledger(GAME_ID, self._ledger())
        stored = self._saved_store()
        stored["version"] = 999
        self._replace_saved_store(stored)

        with self.assertRaises(EvidenceStoreError):
            load_evidence_ledger(GAME_ID)

    def test_rejects_store_for_another_game(self):
        save_evidence_ledger(GAME_ID, self._ledger())
        stored = self._saved_store()
        stored["game_id"] = OTHER_GAME_ID
        self._replace_saved_store(stored)

        with self.assertRaises(EvidenceStoreError):
            load_evidence_ledger(GAME_ID)

    def test_rejects_unexpected_store_fields(self):
        save_evidence_ledger(GAME_ID, self._ledger())
        stored = self._saved_store()
        stored["unexpected"] = True
        self._replace_saved_store(stored)

        with self.assertRaises(EvidenceStoreError):
            load_evidence_ledger(GAME_ID)

    def test_rejects_invalid_evidence_recipients(self):
        save_evidence_ledger(GAME_ID, self._ledger())
        stored = self._saved_store()
        stored["evidence"]["evidence-1"]["recipients"] = ["", "ana"]
        self._replace_saved_store(stored)

        with self.assertRaises(EvidenceStoreError):
            load_evidence_ledger(GAME_ID)

    def test_rejects_invalid_discovery_recipients(self):
        save_evidence_ledger(GAME_ID, self._ledger())
        stored = self._saved_store()
        stored["discoveries"][0]["recipients"] = ["", "ben"]
        self._replace_saved_store(stored)

        with self.assertRaises(EvidenceStoreError):
            load_evidence_ledger(GAME_ID)

    def test_rejects_invalid_next_discovery_id(self):
        save_evidence_ledger(GAME_ID, self._ledger())
        stored = self._saved_store()
        stored["next_discovery_id"] = 1
        self._replace_saved_store(stored)

        with self.assertRaises(EvidenceStoreError):
            load_evidence_ledger(GAME_ID)

    def test_rejects_boolean_next_id(self):
        save_evidence_ledger(GAME_ID, self._ledger())
        stored = self._saved_store()
        stored["next_discovery_id"] = True
        self._replace_saved_store(stored)

        with self.assertRaises(EvidenceStoreError):
            load_evidence_ledger(GAME_ID)

    def test_rejects_invalid_provenance(self):
        save_evidence_ledger(GAME_ID, self._ledger())
        stored = self._saved_store()
        stored["evidence"]["evidence-1"]["provenance"] = {}
        self._replace_saved_store(stored)

        with self.assertRaises(EvidenceStoreError):
            load_evidence_ledger(GAME_ID)

    def test_saved_result_is_a_defensive_copy(self):
        ledger = self._ledger()
        saved = save_evidence_ledger(GAME_ID, ledger)

        saved["evidence"]["evidence-1"]["title"] = "Changed"

        stored = self._saved_store()

        self.assertEqual(
            stored["evidence"]["evidence-1"]["title"],
            "The letter",
        )

    def test_invalid_game_id_is_rejected(self):
        with self.assertRaises((EvidenceStoreError, ValueError)):
            load_evidence_ledger("not-a-game-id")


if __name__ == "__main__":
    unittest.main()
