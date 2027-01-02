from datetime import datetime, timedelta, timezone
from uuid import uuid4
import unittest
from lockin.archivist_agenda_events import (
    ArchivistAgendaEventError,
    ArchivistAgendaEventLedger,
)
class ArchivistAgendaEventLedgerTests(unittest.TestCase):
    def setUp(self):
        self.ledger = ArchivistAgendaEventLedger(
            game_id=str(uuid4()),
            archivist_id="archivist-1",
            guest_ids=["guest-1", "guest-2", "guest-3"],
        )
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
    def timestamp(self, offset=0):
        return (
            self.now + timedelta(minutes=offset)
        ).isoformat().replace("+00:00", "Z")
    def register_timely_opportunity(self):
        self.ledger.register_opportunity(
            opportunity_id="opportunity-1",
            opportunity_type="timely_intervention",
            available_at=self.timestamp(0),
            deadline_at=self.timestamp(30),
        )
    def test_records_valid_timely_intervention(self):
        self.register_timely_opportunity()
        event = self.ledger.record_opportunity_resolved(
            opportunity_id="opportunity-1",
            resolved_at=self.timestamp(10),
            source_type="archivist_action",
            source_id="action-1",
        )
        self.assertEqual(event["event_type"], "timely_intervention")
        self.assertEqual(
            event["metadata"]["opportunity_id"],
            "opportunity-1",
        )
    def test_rejects_unregistered_opportunity(self):
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_opportunity_resolved(
                opportunity_id="missing",
                resolved_at=self.timestamp(10),
                source_type="archivist_action",
                source_id="action-1",
            )
    def test_rejects_resolution_before_availability(self):
        self.register_timely_opportunity()
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_opportunity_resolved(
                opportunity_id="opportunity-1",
                resolved_at=self.timestamp(-1),
                source_type="archivist_action",
                source_id="action-1",
            )
    def test_rejects_resolution_after_deadline(self):
        self.register_timely_opportunity()
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_opportunity_resolved(
                opportunity_id="opportunity-1",
                resolved_at=self.timestamp(31),
                source_type="archivist_action",
                source_id="action-1",
            )
    def test_rejects_duplicate_opportunity_registration(self):
        self.register_timely_opportunity()
        with self.assertRaises(ArchivistAgendaEventError):
            self.register_timely_opportunity()
    def test_rejects_duplicate_opportunity_resolution(self):
        self.register_timely_opportunity()
        for _ in range(2):
            if self.ledger.has_source(
                "archivist_action",
                "action-1",
            ):
                break
            self.ledger.record_opportunity_resolved(
                opportunity_id="opportunity-1",
                resolved_at=self.timestamp(10),
                source_type="archivist_action",
                source_id="action-1",
            )
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_opportunity_resolved(
                opportunity_id="opportunity-1",
                resolved_at=self.timestamp(11),
                source_type="archivist_action",
                source_id="action-2",
            )
    def test_records_fair_access_restoration(self):
        self.ledger.register_opportunity(
            opportunity_id="opportunity-2",
            opportunity_type="fair_access_restoration",
            available_at=self.timestamp(0),
            deadline_at=self.timestamp(30),
            restriction_id="restriction-1",
        )
        event = self.ledger.record_opportunity_resolved(
            opportunity_id="opportunity-2",
            resolved_at=self.timestamp(10),
            source_type="archivist_action",
            source_id="action-2",
            restriction_id="restriction-1",
        )
        self.assertEqual(
            event["event_type"],
            "fair_access_restoration",
        )
    def test_rejects_wrong_restored_restriction(self):
        self.ledger.register_opportunity(
            opportunity_id="opportunity-2",
            opportunity_type="fair_access_restoration",
            available_at=self.timestamp(0),
            deadline_at=self.timestamp(30),
            restriction_id="restriction-1",
        )
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_opportunity_resolved(
                opportunity_id="opportunity-2",
                resolved_at=self.timestamp(10),
                source_type="archivist_action",
                source_id="action-2",
                restriction_id="restriction-2",
            )
    def test_rejects_unknown_opportunity_type(self):
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.register_opportunity(
                opportunity_id="opportunity-3",
                opportunity_type="invented_type",
                available_at=self.timestamp(0),
                deadline_at=self.timestamp(30),
            )
    def test_records_voluntary_obligation_acceptance(self):
        event = self.ledger.record_obligation_accepted(
            obligation_id="obligation-1",
            guest_id="guest-1",
            accepted_at=self.timestamp(0),
            source_type="structured_interaction",
            source_id="interaction-1",
        )
        self.assertEqual(
            event["event_type"],
            "archivist_obligation_accepted",
        )
        self.assertTrue(event["metadata"]["voluntary"])
    def test_rejects_unassigned_guest(self):
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_obligation_accepted(
                obligation_id="obligation-1",
                guest_id="unknown-guest",
                accepted_at=self.timestamp(0),
                source_type="structured_interaction",
                source_id="interaction-1",
            )
    def test_records_later_voluntary_commitment(self):
        self.ledger.record_obligation_accepted(
            obligation_id="obligation-1",
            guest_id="guest-1",
            accepted_at=self.timestamp(0),
            source_type="structured_interaction",
            source_id="interaction-1",
        )
        event = self.ledger.record_commitment_secured(
            commitment_id="commitment-1",
            obligation_id="obligation-1",
            guest_id="guest-1",
            committed_at=self.timestamp(10),
            source_type="game_commitment",
            source_id="commitment-source-1",
        )
        self.assertEqual(
            event["event_type"],
            "archivist_commitment_secured",
        )
        self.assertTrue(event["metadata"]["voluntary"])
    def test_rejects_commitment_without_accepted_obligation(self):
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_commitment_secured(
                commitment_id="commitment-1",
                obligation_id="missing",
                guest_id="guest-1",
                committed_at=self.timestamp(10),
                source_type="game_commitment",
                source_id="commitment-source-1",
            )
    def test_rejects_commitment_by_different_guest(self):
        self.ledger.record_obligation_accepted(
            obligation_id="obligation-1",
            guest_id="guest-1",
            accepted_at=self.timestamp(0),
            source_type="structured_interaction",
            source_id="interaction-1",
        )
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_commitment_secured(
                commitment_id="commitment-1",
                obligation_id="obligation-1",
                guest_id="guest-2",
                committed_at=self.timestamp(10),
                source_type="game_commitment",
                source_id="commitment-source-1",
            )
    def test_rejects_commitment_not_later_than_acceptance(self):
        self.ledger.record_obligation_accepted(
            obligation_id="obligation-1",
            guest_id="guest-1",
            accepted_at=self.timestamp(10),
            source_type="structured_interaction",
            source_id="interaction-1",
        )
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_commitment_secured(
                commitment_id="commitment-1",
                obligation_id="obligation-1",
                guest_id="guest-1",
                committed_at=self.timestamp(10),
                source_type="game_commitment",
                source_id="commitment-source-1",
            )
    def test_rejects_duplicate_obligation(self):
        for _ in range(2):
            if self.ledger.all_events():
                break
            self.ledger.record_obligation_accepted(
                obligation_id="obligation-1",
                guest_id="guest-1",
                accepted_at=self.timestamp(0),
                source_type="structured_interaction",
                source_id="interaction-1",
            )
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_obligation_accepted(
                obligation_id="obligation-1",
                guest_id="guest-1",
                accepted_at=self.timestamp(1),
                source_type="structured_interaction",
                source_id="interaction-2",
            )
    def test_rejects_duplicate_source_record(self):
        self.ledger.record_obligation_accepted(
            obligation_id="obligation-1",
            guest_id="guest-1",
            accepted_at=self.timestamp(0),
            source_type="structured_interaction",
            source_id="interaction-1",
        )
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.record_obligation_accepted(
                obligation_id="obligation-2",
                guest_id="guest-2",
                accepted_at=self.timestamp(1),
                source_type="structured_interaction",
                source_id="interaction-1",
            )
    def test_rejects_timestamp_without_timezone(self):
        with self.assertRaises(ArchivistAgendaEventError):
            self.ledger.register_opportunity(
                opportunity_id="opportunity-1",
                opportunity_type="timely_intervention",
                available_at="2026-12-31T12:00:00",
                deadline_at="2026-12-31T13:00:00",
            )
    def test_returns_defensive_event_copies(self):
        self.ledger.record_obligation_accepted(
            obligation_id="obligation-1",
            guest_id="guest-1",
            accepted_at=self.timestamp(0),
            source_type="structured_interaction",
            source_id="interaction-1",
        )
        events = self.ledger.all_events()
        events[0]["metadata"]["guest_id"] = "changed"
        stored = self.ledger.all_events()
        self.assertEqual(
            stored[0]["metadata"]["guest_id"],
            "guest-1",
        )
if __name__ == "__main__":
    unittest.main()
