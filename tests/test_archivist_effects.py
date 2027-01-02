"""Archivist actions have real, safe, once-only gameplay effects."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import game_store
import paths

from lockin import archivist_effects as fx
from lockin.archivist_action_store import (
    create_archivist_action_ledger,
    load_archivist_action_ledger,
    update_archivist_action_ledger,
)
from lockin.archivist_scoring import (
    archivist_score,
    _agenda_points,
    _judgement_points,
    _consequence_points,
)

GAME = "11111111-1111-4111-8111-111111111111"
GUESTS = ["ana", "ben", "cat", "dev", "eve"]
NOW = datetime(2027, 1, 2, 12, tzinfo=timezone.utc)


def record(eid, title, truth="established", routes=("house_release", "investigation")):
    return dict(id=eid, title=title, content=f"{title} content.", source="House file",
                truth_status=truth, discovery_routes=list(routes))


class Deliveries:
    def __init__(self):
        self.sent = []
        self.fail = False

    def __call__(self, game_id, kind, message, account_id=None, ref=None):
        if self.fail:
            raise RuntimeError("network down")
        self.sent.append(dict(kind=kind, message=message, account_id=account_id, ref=ref))


class EffectTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for target in (paths, game_store):
            p = patch.object(target, "DATA", Path(tmp.name))
            p.start()
            self.addCleanup(p.stop)
        w = game_store.write_game_json
        w(GAME, "game_manifest.json", {"game_id": GAME, "status": "prepared"})
        w(GAME, "player_assignments.json",
          [dict(account_id=g, player_name=g.title(), is_archivist=False, status="active")
           for g in GUESTS] + [dict(account_id="arch", player_name="Archivist", is_archivist=True)])
        w(GAME, "mystery.json", {
            "truth": {"killer_id": "ana"},
            "evidence": [
                record("ev_timeline", "Timeline"),
                record("ev_relationship", "Relationship"),
                record("ev_incident", "Incident"),
                record("ev_solution", "Solution", truth="solution_fact", routes=()),
                record("ev_private", "Private", routes=("investigation",)),
            ],
        })
        w(GAME, "archivist_private.json", {"account_id": "arch", "agenda": {"key": "chaotic"}})
        create_archivist_action_ledger(GAME)
        self.day = 0
        self.next_day()
        self.out = Deliveries()

    def next_day(self):
        self.day += 1
        update_archivist_action_ledger(GAME, "start_day", self.day)

    def reserve(self, action, params=None, release_at=None):
        fx.validate_plan(GAME, action, params, release_at)
        res = update_archivist_action_ledger(GAME, "schedule", action, None)["result"]
        fx.plan_action(GAME, res, params, release_at, actor="arch")
        return res["reservation_id"]

    def act(self, action, params=None):
        rid = self.reserve(action, params)
        status, summary = fx.execute_plan(GAME, rid, self.out, NOW)
        self.assertEqual(status, "completed", summary)
        return rid

    # ------------------------------------------------------------ safeguards

    def test_solution_records_can_never_be_released(self):
        for eid in ("ev_solution", "ev_private", "ev_missing"):
            with self.assertRaises(fx.ArchivistEffectError):
                fx.validate_plan(GAME, "publish_evidence", {"evidence_id": eid})

    def test_bad_plan_costs_nothing(self):
        before = load_archivist_action_ledger(GAME).state()
        with self.assertRaises(fx.ArchivistEffectError):
            fx.validate_plan(GAME, "highlight_evidence", {"evidence_id": "ev_timeline"})
        self.assertEqual(before, load_archivist_action_ledger(GAME).state())

    def test_released_text_is_copied_unchanged(self):
        self.act("publish_evidence", {"evidence_id": "ev_timeline"})
        self.assertIn("Timeline content.", self.out.sent[0]["message"])
        self.assertIsNone(self.out.sent[0]["account_id"])

    def test_effect_happens_exactly_once(self):
        rid = self.act("publish_evidence", {"evidence_id": "ev_timeline"})
        with self.assertRaises(fx.ArchivistEffectError):
            fx.execute_plan(GAME, rid, self.out, NOW)
        with self.assertRaises(fx.ArchivistEffectError):
            fx.update_plan(GAME, rid, release_at="2027-01-03T00:00:00Z")
        self.assertEqual(len(self.out.sent), 1)

    def test_technical_failure_refunds_and_is_not_held_against_archivist(self):
        rid = self.reserve("publish_evidence", {"evidence_id": "ev_timeline"})
        self.out.fail = True
        status, _ = fx.execute_plan(GAME, rid, self.out, NOW)
        self.assertEqual(status, "technical_failure")
        state = load_archivist_action_ledger(GAME).state()
        self.assertEqual(state["routine_remaining"], 2)
        self.assertNotIn("ev_timeline", fx.effects_view(GAME)["published"])

    def test_scheduled_action_can_change_then_runs_offline(self):
        later = (NOW + timedelta(hours=2)).isoformat()
        rid = self.reserve("publish_evidence", {"evidence_id": "ev_timeline"}, later)
        fx.update_plan(GAME, rid, {"evidence_id": "ev_incident"})
        self.assertEqual(fx.run_due_actions(GAME, NOW, self.out), [])
        done = fx.run_due_actions(GAME, NOW + timedelta(hours=3), self.out)
        self.assertEqual(done[0][1], "completed")
        self.assertIn("Incident", self.out.sent[0]["message"])

    def test_cancel_before_effect(self):
        rid = self.reserve("publish_evidence", {"evidence_id": "ev_timeline"},
                           (NOW + timedelta(hours=1)).isoformat())
        update_archivist_action_ledger(GAME, "cancel", rid, None)
        fx.drop_plan(GAME, rid, "cancelled")
        self.assertEqual(fx.run_due_actions(GAME, NOW + timedelta(days=1), self.out), [])

    # ------------------------------------------------------------ all 13 actions

    def test_every_action_has_a_real_effect(self):
        self.act("information_release", {"evidence_id": "ev_relationship",
                                          "recipient_account_id": "ben"})
        self.act("publish_evidence", {"evidence_id": "ev_timeline"})
        self.act("procedural_announcement", {"notice": "rules_reminder"})
        self.act("accelerated_information_release", {"evidence_id": "ev_incident"})
        self.next_day()
        self.act("highlight_evidence", {"evidence_id": "ev_timeline"})
        self.act("connect_evidence", {"evidence_id": "ev_timeline",
                                      "second_evidence_id": "ev_incident"})
        self.act("standard_challenge", {"challenge": "open_question"})
        self.act("structured_interaction", {"recipient_account_id": "cat",
                                            "offer_type": "gameplay_opportunity"})
        self.act("insight")
        self.next_day()
        self.act("information_announcement", {"evidence_id": "ev_incident"})
        self.act("major_complication", {"complication": "contested_record",
                                        "evidence_id": "ev_timeline"})
        self.next_day()
        self.next_day()
        self.act("special_challenge", {"challenge": "private_trial",
                                       "recipient_account_id": "dev",
                                       "evidence_id": "ev_relationship"})
        self.next_day()
        self.next_day()
        opp = next(o for o in fx.effects_view(GAME)["opportunities"].values()
                   if o["key"] == "open_question")
        self.act("major_intervention", {"intervention": "extend_window",
                                        "opportunity_id": opp["opportunity_id"]})

        view = fx.effects_view(GAME)
        self.assertEqual(len(view["effects"]), 13)
        self.assertEqual(set(view["published"]), {"ev_timeline", "ev_incident"})
        self.assertEqual(len(view["insights"]), 1)
        self.assertEqual(view["insights"][0]["unreleased"], ["ev_relationship"])
        from lockin.archivist_interaction_store import list_guest_offers
        self.assertEqual(len(list_guest_offers(GAME, "cat")), 1)

        # counterplay: a guest clears the contested mark with a second record
        contested = next(o for o in view["opportunities"].values()
                         if o["key"] == "contested_record")
        with self.assertRaises(fx.ArchivistEffectError):
            fx.respond_to_opportunity(GAME, contested["opportunity_id"], "eve", True,
                                      "ev_timeline", self.out, NOW)
        cleared = fx.respond_to_opportunity(GAME, contested["opportunity_id"], "eve",
                                            True, "ev_incident", self.out, NOW)
        self.assertEqual(cleared["result"], "cleared_by_guest")

        # a personal challenge is only for its guest, and its reward is prepared
        trial = next(o for o in view["opportunities"].values() if o["key"] == "private_trial")
        with self.assertRaises(fx.ArchivistEffectError):
            fx.respond_to_opportunity(GAME, trial["opportunity_id"], "eve", True, None, self.out, NOW)
        fx.respond_to_opportunity(GAME, trial["opportunity_id"], "dev", True, None, self.out, NOW)
        self.assertEqual(self.out.sent[-1]["account_id"], "dev")
        self.assertIn("Relationship content.", self.out.sent[-1]["message"])

        # guests never see who responded or personal offers to others
        public = fx.effects_view(GAME, for_archivist=False)
        self.assertTrue(all(not o.get("target") for o in public["opportunities"].values()))

    # ------------------------------------------------------------ scoring

    def test_score_is_six_components_from_trusted_records(self):
        score = archivist_score(GAME)
        self.assertEqual(score["maximum"], 6)
        self.assertEqual(score["total"], 0)
        self.assertEqual(sorted(score["components"]),
                         ["agenda", "consequence_management", "strategic_judgement"])
        self.assertTrue(all(len(c) == 2 for c in score["components"].values()))

    def test_chaotic_needs_two_kinds_and_a_divided_vote(self):
        self.act("publish_evidence", {"evidence_id": "ev_timeline"})
        self.act("publish_evidence", {"evidence_id": "ev_incident"})
        self.act("standard_challenge", {"challenge": "open_question"})
        self.act("major_complication", {"complication": "contested_record",
                                        "evidence_id": "ev_timeline"})

        opportunities = fx.effects_view(GAME)["opportunities"]
        question = next(o for o in opportunities.values()
                        if o["key"] == "open_question")
        contested = next(o for o in opportunities.values()
                         if o["key"] == "contested_record")

        fx.respond_to_opportunity(
            GAME, question["opportunity_id"], "ben", True,
            deliver=self.out, now=NOW, reply="I have a different account."
        )
        fx.respond_to_opportunity(
            GAME, contested["opportunity_id"], "cat", True,
            "ev_incident", self.out, NOW
        )

        game_store.write_game_json(GAME, "final_ballot.json", dict(
            opened=True, sealed=False, ballots={
                "ben": {"killer": "ana", "motive": "revenge"},
                "cat": {"killer": "ben", "motive": "revenge"},
                "dev": {"killer": "cat", "motive": "revenge"},
                "eve": {"killer": "ben", "motive": "revenge"},
            }, result={"result": "unsolved"}))
        agenda = archivist_score(GAME)["components"]["agenda"]
        self.assertTrue(agenda["complications"]["earned"])
        self.assertTrue(agenda["divided_house"]["earned"]) 

    def test_chaotic_does_not_count_ineffective_opportunities(self):
        self.act("publish_evidence", {"evidence_id": "ev_timeline"})
        self.act("standard_challenge", {"challenge": "open_question"})
        self.act("major_complication", {"complication": "contested_record",
                                        "evidence_id": "ev_timeline"})

        agenda = archivist_score(GAME)["components"]["agenda"]
        self.assertFalse(agenda["complications"]["earned"])

    def test_complications_must_be_settled_before_ballot(self):
        self.act("publish_evidence", {"evidence_id": "ev_timeline"})
        self.act("publish_evidence", {"evidence_id": "ev_incident"})
        rid = self.act("major_complication", {"complication": "contested_record",
                                              "evidence_id": "ev_timeline"})
        game_store.write_game_json(GAME, "final_ballot.json", dict(opened=True, sealed=True))
        cm = archivist_score(GAME)["components"]["consequence_management"]
        self.assertFalse(cm["complications_settled"]["earned"])
        fx.respond_to_opportunity(GAME, rid, "ben", True, "ev_incident", self.out, NOW)
        cm = archivist_score(GAME)["components"]["consequence_management"]
        self.assertTrue(cm["complications_settled"]["earned"])

    def test_strategic_failure_does_not_erase_guest_uptake(self):
        eff = {
            "opportunities": {
                "offer": {
                    "kind": "challenge",
                    "responses": {"ben": {"accepted": True}},
                }
            },
            "published": {},
        }
        result = _judgement_points(eff, {}, [])
        self.assertTrue(result["opportunity_taken_up"]["earned"])

    def test_expired_personal_offer_counts_as_concluded(self):
        eff = {
            "opportunities": {
                "offer": {
                    "kind": "challenge",
                    "target": "ben",
                    "status": "closed",
                    "result": "expired",
                    "closed_at": "2027-01-02T11:00:00Z",
                    "responses": {},
                }
            }
        }
        result = _consequence_points(
            eff, True, "2027-01-02T12:00:00Z"
        )
        self.assertTrue(result["offers_concluded"]["earned"])

    def test_personal_offer_still_open_at_ballot_does_not_count(self):
        eff = {
            "opportunities": {
                "offer": {
                    "kind": "challenge",
                    "target": "ben",
                    "status": "open",
                    "closes_at": "2027-01-02T13:00:00Z",
                    "responses": {},
                }
            }
        }
        result = _consequence_points(
            eff, True, "2027-01-02T12:00:00Z"
        )
        self.assertFalse(result["offers_concluded"]["earned"])

    def test_closed_personal_offer_needs_a_closure_timestamp(self):
        eff = {
            "opportunities": {
                "offer": {
                    "kind": "challenge",
                    "target": "ben",
                    "status": "closed",
                    "result": "declined",
                    "closes_at": "2027-01-02T11:00:00Z",
                    "responses": {},
                }
            }
        }
        result = _consequence_points(
            eff, True, "2027-01-02T12:00:00Z"
        )
        self.assertFalse(result["offers_concluded"]["earned"])

    def test_offer_closing_at_ballot_open_does_not_count(self):
        opened_at = "2027-01-02T12:00:00Z"
        eff = {
            "opportunities": {
                "closed_at_boundary": {
                    "kind": "challenge",
                    "target": "ben",
                    "status": "closed",
                    "result": "declined",
                    "closed_at": opened_at,
                    "responses": {},
                }
            }
        }
        result = _consequence_points(eff, True, opened_at)
        self.assertFalse(result["offers_concluded"]["earned"])

    def test_closed_personal_offer_needs_a_terminal_result(self):
        eff = {
            "opportunities": {
                "closed_without_result": {
                    "kind": "challenge",
                    "target": "ben",
                    "status": "closed",
                    "closed_at": "2027-01-02T11:00:00Z",
                    "responses": {},
                }
            }
        }
        result = _consequence_points(
            eff, True, "2027-01-02T12:00:00Z"
        )
        self.assertFalse(result["offers_concluded"]["earned"])

    def test_declined_contested_record_does_not_count_as_settled(self):
        eff = {
            "opportunities": {
                "contested": {
                    "kind": "complication",
                    "key": "contested_record",
                    "status": "closed",
                    "result": "expired",
                    "closed_at": "2027-01-02T11:00:00Z",
                    "closes_at": "2027-01-02T11:00:00Z",
                    "responses": {
                        "ben": {"accepted": False}
                    },
                }
            }
        }
        result = _consequence_points(
            eff, True, "2027-01-02T12:00:00Z"
        )
        self.assertFalse(result["complications_settled"]["earned"])
    def test_sealed_ballot_is_never_read_for_scoring(self):
        game_store.write_game_json(GAME, "final_ballot.json", dict(
            opened=True, sealed=True, ballots={"ben": {"killer": "x", "motive": "y"}}))
        self.assertFalse(archivist_score(GAME)["components"]["agenda"]["divided_house"]["earned"])

    def test_vengeful_hearing_needs_a_valid_grievance_target(self):
        eff = {
            "plans": {},
            "opportunities": {
                "hearing": {
                    "key": "formal_hearing",
                    "status": "closed",
                    "target": "ben",
                }
            },
        }
        result = _agenda_points(
            "vengeful", eff, [], None, None, False, [], {}, []
        )
        self.assertFalse(result["redress_process"]["earned"])
    def test_vengeful_hearing_needs_a_terminal_result(self):
        eff = {
            "plans": {},
            "opportunities": {
                "hearing": {
                    "key": "formal_hearing",
                    "status": "closed",
                    "target": "ben",
                    # Deliberately missing "result".
                }
            },
        }
        private = {"grievance": {"target_account_id": "ben"}}
        result = _agenda_points(
            "vengeful", eff, [], None, None, False, [], private, []
        )
        self.assertFalse(result["redress_process"]["earned"])

    def test_vengeful_hearing_for_grievance_target_counts(self):
        eff = {
            "plans": {},
            "opportunities": {
                "hearing": {
                    "key": "formal_hearing",
                    "status": "closed",
                    "target": "ben",
                    "result": "declined",
                }
            },
        }
        private = {"grievance": {"target_account_id": "ben"}}
        result = _agenda_points(
            "vengeful", eff, [], None, None, False, [], private, []
        )
        self.assertTrue(result["redress_process"]["earned"])



if __name__ == "__main__":
    unittest.main()
