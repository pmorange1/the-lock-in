"""Loyal and Chaotic corrections, public House replies and the sealed ballot."""

import random
import unittest
from datetime import timedelta
from unittest.mock import patch

import game_store

from lockin import archivist_effects as fx
from lockin import archivist_stakes as stakes
from lockin import ballot_store
from lockin.archivist_scoring import archivist_score, killer_account
from lockin.outcomes import BallotError
from tests.test_archivist_effects import EffectTests as _Base, GAME, NOW

MOTIVES = ["financial_gain", "revenge", "jealousy"]


class _Fixture(_Base):
    agenda = "loyal"

    def setUp(self):
        super().setUp()
        game_store.write_game_json(GAME, "archivist_private.json",
                                   {"account_id": "arch", "agenda": {"key": self.agenda}})

    def agenda_points(self):
        return archivist_score(GAME)["components"]["agenda"]

    def fail_then(self, action, params):
        rid = self.reserve(action, params)
        self.out.fail = True
        status, _ = fx.execute_plan(GAME, rid, self.out, NOW)
        self.out.fail = False
        self.assertEqual(status, "technical_failure")
        return f"failure-{rid}"

    def act_at(self, action, params, when):
        rid = self.reserve(action, params)
        status, summary = fx.execute_plan(GAME, rid, self.out, when)
        self.assertEqual(status, "completed", summary)
        return rid


for _name in [n for n in vars(_Base) if n.startswith("test_")]:
    setattr(_Fixture, _name, None)


class LoyalTests(_Fixture):
    agenda = "loyal"

    def test_typed_failure_reference_is_not_enough(self):
        with self.assertRaises(fx.ArchivistEffectError):
            fx.validate_plan(GAME, "major_intervention", {
                "intervention": "restore_access", "evidence_id": "ev_timeline",
                "recipient_account_id": "ben", "failure_reference": "arch-anything"})
        with self.assertRaises(fx.ArchivistEffectError):
            fx.validate_plan(GAME, "major_intervention", {
                "intervention": "restore_access", "issue_id": "made-up"})

    def test_correction_notice_alone_earns_nothing(self):
        for params in ({"notice": "correction_notice"},
                       {"notice": "correction_notice", "issue_id": "made-up"}):
            with self.assertRaises(fx.ArchivistEffectError):
                fx.validate_plan(GAME, "procedural_announcement", params)
        self.act("procedural_announcement", {"notice": "rules_reminder"})
        points = self.agenda_points()
        self.assertFalse(points["fair_access"]["earned"])
        self.assertFalse(points["procedure_upheld"]["earned"])

    def test_recorded_access_failure_restored_then_corrected(self):
        issue = self.fail_then("information_release",
                               {"evidence_id": "ev_timeline", "recipient_account_id": "ben"})
        saved = fx.effects_view(GAME)["issues"][issue]
        self.assertEqual((saved["kind"], saved["affected"]), ("access_failure", ["ben"]))
        # Correction before the problem is resolved is refused.
        with self.assertRaises(fx.ArchivistEffectError):
            fx.validate_plan(GAME, "procedural_announcement",
                             {"notice": "correction_notice", "issue_id": issue})
        # Only an affected guest can be restored.
        with self.assertRaises(fx.ArchivistEffectError):
            fx.validate_plan(GAME, "major_intervention", {
                "intervention": "restore_access", "issue_id": issue,
                "recipient_account_id": "cat"})
        self.next_day()
        self.act_at("major_intervention", {"intervention": "restore_access", "issue_id": issue,
                                           "recipient_account_id": "ben"}, NOW + timedelta(hours=2))
        self.assertIn("Timeline content.", self.out.sent[-1]["message"])
        self.assertEqual(self.out.sent[-1]["account_id"], "ben")
        points = self.agenda_points()
        self.assertTrue(points["fair_access"]["earned"])
        self.assertFalse(points["procedure_upheld"]["earned"])
        self.act_at("procedural_announcement", {"notice": "correction_notice", "issue_id": issue},
                    NOW + timedelta(hours=3))
        self.assertTrue(self.agenda_points()["procedure_upheld"]["earned"])
        with self.assertRaises(fx.ArchivistEffectError):
            fx.validate_plan(GAME, "procedural_announcement",
                             {"notice": "correction_notice", "issue_id": issue})

    def test_late_resolution_does_not_uphold_procedure(self):
        issue = self.fail_then("publish_evidence", {"evidence_id": "ev_timeline"})
        self.next_day()
        self.act_at("major_intervention", {"intervention": "restore_access", "issue_id": issue},
                    NOW + timedelta(hours=30))
        self.act_at("procedural_announcement", {"notice": "correction_notice", "issue_id": issue},
                    NOW + timedelta(hours=31))
        points = self.agenda_points()
        self.assertTrue(points["fair_access"]["earned"])
        self.assertFalse(points["procedure_upheld"]["earned"])

    def test_changed_outcome_is_never_rewarded(self):
        issue = self.fail_then("publish_evidence", {"evidence_id": "ev_timeline"})
        mystery = game_store.read_game_json(GAME, "mystery.json")
        mystery["truth"]["killer_id"] = "ben"
        game_store.write_game_json(GAME, "mystery.json", mystery)
        self.next_day()
        self.act_at("major_intervention", {"intervention": "restore_access", "issue_id": issue},
                    NOW + timedelta(hours=1))
        self.act_at("procedural_announcement", {"notice": "correction_notice", "issue_id": issue},
                    NOW + timedelta(hours=2))
        points = self.agenda_points()
        self.assertFalse(points["fair_access"]["earned"])
        self.assertFalse(points["procedure_upheld"]["earned"])

    def test_failed_notice_is_resolved_by_posting_it_again(self):
        issue = self.fail_then("procedural_announcement", {"notice": "deadline_reminder"})
        self.act_at("procedural_announcement", {"notice": "deadline_reminder"}, NOW + timedelta(hours=1))
        self.assertEqual(fx.effects_view(GAME)["issues"][issue]["resolution"]["how"], "reissued")
        self.next_day()
        self.act_at("procedural_announcement", {"notice": "correction_notice", "issue_id": issue},
                    NOW + timedelta(hours=2))
        points = self.agenda_points()
        self.assertFalse(points["fair_access"]["earned"])   # nobody lost a record
        self.assertTrue(points["procedure_upheld"]["earned"])

    def test_scenario_filing_error_becomes_a_recorded_issue_on_its_day(self):
        game_store.write_game_json(GAME, "master_schedule.json", [
            {"day": 1, "event_type": "house_open", "send_at": "2027-01-02 09:00"},
            {"day": 2, "event_type": "house_open", "send_at": "2027-01-03 09:00"},
        ])
        private = game_store.read_game_json(GAME, "archivist_private.json")
        private["procedural_issues"] = [dict(
            issue_id="scenario-filing-error", day=2, guest_id="g_ben", account_id="ben",
            evidence_id="ev_incident", summary="A filing error.")]
        game_store.write_game_json(GAME, "archivist_private.json", private)
        self.assertEqual(fx.run_due_actions(GAME, NOW), [])
        self.assertNotIn("scenario-filing-error", fx.effects_view(GAME)["issues"])
        later = NOW + timedelta(days=1)
        fx.run_due_actions(GAME, later)
        saved = fx.effects_view(GAME)["issues"]["scenario-filing-error"]
        self.assertEqual((saved["source"], saved["affected"]), ("scenario", ["ben"]))
        self.act_at("major_intervention", {"intervention": "restore_access",
                                           "issue_id": "scenario-filing-error",
                                           "recipient_account_id": "ben"}, later)
        self.assertTrue(self.agenda_points()["fair_access"]["earned"])


class ChaoticTests(_Fixture):
    agenda = "chaotic"

    def reveal(self, ballots):
        game_store.write_game_json(GAME, "final_ballot.json", dict(
            opened=True, sealed=False, ballots=ballots, result={"result": "unsolved"}))
        return self.agenda_points()["divided_house"]

    def test_same_wrong_accusation_from_three_guests_counts(self):
        point = self.reveal({g: {"killer": "ben", "motive": "revenge"} for g in ("cat", "dev", "eve")})
        self.assertTrue(point["earned"], point)

    def test_abstentions_and_invalid_ballots_are_not_votes(self):
        point = self.reveal({
            "cat": {"killer": "ben", "motive": "revenge"},
            "dev": {"killer": "ben", "motive": "revenge"},
            "eve": {"abstain": True},
            "ben": {"killer": "cat", "motive": "not a listed motive"},
        })
        self.assertFalse(point["earned"])
        self.assertIn("Only 2", point["reason"])

    def test_majority_naming_the_killer_fails(self):
        point = self.reveal({
            "ben": {"killer": "ana", "motive": "revenge"},
            "cat": {"killer": "ana", "motive": "jealousy"},
            "dev": {"killer": "ben", "motive": "revenge"},
        })
        self.assertFalse(point["earned"])

    def test_half_is_not_a_majority(self):
        point = self.reveal({
            "ben": {"killer": "ana", "motive": "revenge"},
            "cat": {"killer": "ana", "motive": "revenge"},
            "dev": {"killer": "ben", "motive": "revenge"},
            "eve": {"killer": "cat", "motive": "revenge"},
        })
        self.assertTrue(point["earned"])

    def test_killer_is_matched_by_account_not_guest_id(self):
        rows = game_store.read_game_json(GAME, "player_assignments.json")
        for row in rows:
            row["guest_id"] = "g_" + row["account_id"]
        game_store.write_game_json(GAME, "player_assignments.json", rows)
        mystery = game_store.read_game_json(GAME, "mystery.json")
        mystery["truth"]["killer_id"] = "g_ana"
        game_store.write_game_json(GAME, "mystery.json", mystery)
        self.assertEqual(killer_account(GAME, "g_ana"), "ana")
        point = self.reveal({g: {"killer": "ana", "motive": "revenge"} for g in ("cat", "dev", "eve")})
        self.assertFalse(point["earned"])


class CorruptAndSelfInterestedTests(_Fixture):
    agenda = "corrupt"

    def test_prominence_needs_a_guest_to_use_the_record(self):
        self.act("publish_evidence", {"evidence_id": "ev_timeline"})
        self.act("highlight_evidence", {"evidence_id": "ev_timeline"})
        self.assertFalse(self.agenda_points()["preferred_prominence"]["earned"])

        class Ledger:
            def all_events(self):
                return [{"event_type": "evidence_challenge", "metadata": {"evidence_id": "ev_timeline"}}]
        with patch("lockin.game_event_store.load_game_event_ledger", lambda g: Ledger()):
            self.assertTrue(self.agenda_points()["preferred_prominence"]["earned"])

    def test_prominence_counts_guest_discovery(self):
        self.act("publish_evidence", {"evidence_id": "ev_timeline"})
        self.act("highlight_evidence", {"evidence_id": "ev_timeline"})
        self.assertFalse(self.agenda_points()["preferred_prominence"]["earned"])

        class Ledger:
            def all_events(self):
                return [{
                    "event_type": "evidence_discovery",
                    "metadata": {"evidence_id": "ev_timeline"},
                }]

        with patch("lockin.game_event_store.load_game_event_ledger", lambda g: Ledger()):
            self.assertTrue(self.agenda_points()["preferred_prominence"]["earned"])

    def test_accepted_formal_offer_is_the_institutional_advantage(self):
        self.assertFalse(self.agenda_points()["institutional_advantage"]["earned"])
        game_store.write_game_json(GAME, "archivist_interactions.json", {
            "offers": [{"offer_id": "o1", "status": "declined"}]})
        self.assertFalse(self.agenda_points()["institutional_advantage"]["earned"])
        game_store.write_game_json(GAME, "archivist_interactions.json", {
            "offers": [{"offer_id": "o1", "status": "accepted"}]})
        self.assertTrue(self.agenda_points()["institutional_advantage"]["earned"])
        private = game_store.read_game_json(GAME, "archivist_private.json")
        private["agenda"]["key"] = "self_interested"
        game_store.write_game_json(GAME, "archivist_private.json", private)
        self.assertTrue(self.agenda_points()["measurable_advantage"]["earned"])


class PublicReplyTests(_Fixture):
    def open_question(self):
        return self.act("standard_challenge", {"challenge": "open_question"})

    def test_written_reply_joins_the_house_discussion(self):
        rid = self.open_question()
        with self.assertRaises(fx.ArchivistEffectError):
            fx.respond_to_opportunity(GAME, rid, "ben", True, deliver=self.out, now=NOW)
        fx.respond_to_opportunity(GAME, rid, "ben", True, deliver=self.out, now=NOW,
                                  reply="  I saw the lights go out at eleven.  ")
        fx.respond_to_opportunity(GAME, rid, "cat", False, deliver=self.out, now=NOW)
        archivist = fx.effects_view(GAME)["opportunities"][rid]
        self.assertEqual([(r["account_id"], r["text"]) for r in archivist["replies"]],
                         [("ben", "I saw the lights go out at eleven.")])
        self.assertFalse(archivist["responses"]["cat"]["accepted"])
        cat = fx.guest_opportunity(archivist, "cat")
        self.assertEqual(cat["replies"][0]["name"], "Ben")
        self.assertNotIn("account_id", cat["replies"][0])
        self.assertNotIn("responses", cat)
        self.assertFalse(cat["my_response"]["accepted"])
        public = fx.effects_view(GAME, for_archivist=False)["opportunities"][rid]
        self.assertEqual(len(public["replies"]), 1)
        with self.assertRaises(fx.ArchivistEffectError):
            fx.respond_to_opportunity(GAME, rid, "ben", True, deliver=self.out, now=NOW, reply="again")

    def test_replies_are_public_only_and_limited(self):
        rid = self.open_question()
        with self.assertRaises(fx.ArchivistEffectError):
            fx.respond_to_opportunity(GAME, rid, "ben", True, deliver=self.out, now=NOW, reply="x" * 601)
        with self.assertRaises(fx.ArchivistEffectError):
            fx.respond_to_opportunity(GAME, rid, "ben", False, deliver=self.out, now=NOW, reply="no")
        hearing = self.act("special_challenge", {"challenge": "formal_hearing",
                                                 "recipient_account_id": "dev"})
        with self.assertRaises(fx.ArchivistEffectError):
            fx.respond_to_opportunity(GAME, hearing, "dev", True, deliver=self.out, now=NOW, reply="hi")

    def test_replies_never_create_private_messages(self):
        rid = self.open_question()
        sent = len(self.out.sent)
        fx.respond_to_opportunity(GAME, rid, "ben", True, deliver=self.out, now=NOW, reply="Hello")
        self.assertEqual(len(self.out.sent), sent)


class SealedBallotTests(_Fixture):
    agenda = "self_interested"

    def setUp(self):
        super().setUp()
        private = game_store.read_game_json(GAME, "archivist_private.json")
        private["stake"] = stakes.create_stake("corporate_retreat", random.Random(1))
        game_store.write_game_json(GAME, "archivist_private.json", private)
        manifest = game_store.read_game_json(GAME, "game_manifest.json")
        manifest["lifecycle"] = "active"
        game_store.write_game_json(GAME, "game_manifest.json", manifest)
        self.stake = private["stake"]
        ballot_store.open_final_ballot(GAME, "arch", MOTIVES)

    def test_guess_is_locked_with_the_ballot_and_hidden_from_the_archivist(self):
        guess = self.stake["options"][0]["key"]
        ballot_store.lock_final_ballot(GAME, "ben", killer="ana", motive="revenge",
                                       archivist_stake=guess)
        ben = ballot_store.final_ballot_status(GAME, "ben")
        self.assertEqual(ben["my_stake_guess"], guess)
        self.assertEqual(len(ben["stake_question"]["options"]), 5)
        arch = ballot_store.final_ballot_status(GAME, "arch")
        self.assertEqual(arch["locked_count"], 1)
        self.assertNotIn(guess, repr(arch))
        with self.assertRaises(BallotError):
            ballot_store.lock_final_ballot(GAME, "ben", killer="cat", motive="revenge",
                                           archivist_stake=self.stake["options"][1]["key"])
        self.assertEqual(ballot_store.final_ballot_status(GAME, "ben")["my_stake_guess"], guess)
        ballot_store.unseal_final_ballot(GAME, "arch", "ana", "revenge")
        self.assertNotIn("stake_guesses", ballot_store.final_ballot_status(GAME, "arch"))

    def test_question_is_optional_and_voting_rules_are_unchanged(self):
        ballot_store.lock_final_ballot(GAME, "ben", abstain=True)
        with self.assertRaises(BallotError):
            ballot_store.lock_final_ballot(GAME, "cat", archivist_stake=self.stake["key"])
        with self.assertRaises(BallotError):
            ballot_store.lock_final_ballot(GAME, "cat", killer="ana", motive="revenge",
                                           archivist_stake="not_an_option")
        self.assertIsNone(ballot_store.final_ballot_status(GAME, "ben")["my_stake_guess"])


class LoyalGenerationTests(unittest.TestCase):
    def test_loyal_gets_a_filing_error_from_a_releasable_record(self):
        evidence = [
            dict(id="ev_a", title="A", truth_status="established", discovery_routes=["house_release"]),
            dict(id="ev_s", title="S", truth_status="solution_fact", discovery_routes=["house_release"]),
            dict(id="ev_p", title="P", truth_status="established", discovery_routes=["investigation"]),
        ]
        setup = stakes.create_for_agenda("loyal", "corporate_retreat", ["g1", "g2"], "g1",
                                         {"g1": "a1", "g2": "a2"}, random.Random(4), evidence=evidence)
        issue = setup["procedural_issues"][0]
        self.assertEqual(issue["evidence_id"], "ev_a")
        self.assertIn(issue["day"], (2, 3))
        self.assertEqual(issue["account_id"], {"g1": "a1", "g2": "a2"}[issue["guest_id"]])


del _Base, _name

if __name__ == "__main__":
    unittest.main()
