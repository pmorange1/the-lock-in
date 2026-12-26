"""Tests for the v2 rules package (lockin/). Run: python -m unittest discover tests"""
import unittest
from datetime import date, datetime, timezone

from lockin import outcomes, relationships, consequences, perks, messaging, schedule, roles, scenarios, access, evidence
from lockin.perk_actions import PerkActionService

G = ["ana", "ben", "cat", "dev", "eve"]


class Votes(unittest.TestCase):
    def ballots(self, picks):
        box = outcomes.BallotBox(G + ["fay", "gus"])
        for g, p in picks.items():
            box.lock(g, abstain=True) if p is None else box.lock(g, *p)
        return box.unseal()

    def test_strict_majority_of_valid_votes_solves(self):
        r = outcomes.collective_outcome(self.ballots({"ana": ("ben", "money"), "cat": ("ben", "money"),
                                                     "dev": ("eve", "love"), "eve": None}), "ben", "money")
        self.assertEqual((r["result"], r["valid"]), ("solved", 3))  # abstention left out of the 3
        self.assertFalse(r["killer_role_victory"])

    def test_fewer_than_three_valid_is_inconclusive(self):
        r = outcomes.collective_outcome(self.ballots({"ana": ("ben", "money"), "cat": ("ben", "money"),
                                                     "dev": None, "eve": None}), "ben", "money")
        self.assertEqual(r["result"], "inconclusive")

    def test_tie_is_unsolved(self):
        r = outcomes.collective_outcome(self.ballots({"ana": ("ben", "money"), "cat": ("ben", "money"),
                                                     "dev": ("eve", "love"), "eve": ("eve", "love")}), "ben", "money")
        self.assertEqual(r["result"], "unsolved")
        self.assertTrue(r["killer_role_victory"])

    def test_right_killer_wrong_motive_is_partial(self):
        r = outcomes.collective_outcome(self.ballots({"ana": ("ben", "love"), "cat": ("ben", "money"),
                                                     "dev": ("ben", "fear")}), "ben", "money")
        self.assertEqual(r["result"], "partial")
        self.assertTrue(r["killer_role_victory"])

    def test_ballot_is_locked_and_complete(self):
        box = outcomes.BallotBox(G)
        with self.assertRaises(outcomes.BallotError):
            box.lock("ana", "ben", None)
        box.lock("ana", "ben", "money")
        with self.assertRaises(outcomes.BallotError):
            box.lock("ana", "cat", "money")
        with self.assertRaises(outcomes.BallotError):
            box.lock("zed", "ben", "money")
        self.assertTrue(box.has_voted("ana"))
        
    
    def test_cannot_vote_after_ballot_is_unsealed(self):
        box = outcomes.BallotBox(G)
        box.lock("ana", "ben", "money")
        box.unseal()

        with self.assertRaises(outcomes.BallotError):
            box.lock("cat", "ben", "money")

    def test_inconclusive_result_is_neutral(self):
        result = outcomes.collective_outcome(
            {
                "ana": {
                    "killer": "ben",
                    "motive": "money",
                    "abstain": False,
                },
                "cat": {
                    "killer": "ben",
                    "motive": "money",
                    "abstain": False,
                },
            },
            "ben",
            "money",
        )

        self.assertEqual(result["result"], "inconclusive")
        self.assertFalse(result["killer_role_victory"])


    def test_objectives_are_2_1_0_and_partial_must_be_predefined(self):
        o = dict(full="x", partial=None, failed="z")
        self.assertEqual(outcomes.objective_score(o, "full"), 2)
        self.assertEqual(outcomes.objective_score(o, "failed"), 0)
        with self.assertRaises(ValueError):
            outcomes.objective_score(o, "partial")
        self.assertEqual(outcomes.objective_score(dict(o, partial="y"), "partial"), 1)

    def test_mystery_points_for_guests_and_killer(self):
        expected = {
            "solved": (2, 0),
            "partial": (1, 1),
            "unsolved": (0, 2),
            "inconclusive": (0, 0),
        }

        for result, scores in expected.items():
            with self.subTest(result=result):
                self.assertEqual(
                    outcomes.mystery_score(result, False),
                    scores[0],
                )
                self.assertEqual(
                    outcomes.mystery_score(result, True),
                    scores[1],
                )

    def test_unknown_mystery_result_is_rejected(self):
        with self.assertRaises(ValueError):
            outcomes.mystery_score("unknown", False)

    def test_individual_scores_combine_all_three_categories(self):
        objective = dict(full="x", partial="y", failed="z")
        objectives = {
            "ana": {"personal": objective, "role": objective},
            "ben": {"personal": objective, "role": objective},
        }
        achieved = {
            "ana": {"personal": "full", "role": "partial"},
            "ben": {"personal": "failed", "role": "full"},
        }
        collective = {"result": "solved"}

        scores = outcomes.guest_outcomes(
            objectives,
            achieved,
            collective,
            killer_id="ben",
        )

        self.assertEqual(
            scores["ana"],
            {
                "personal": 2,
                "role": 1,
                "mystery": 2,
                "total": 5,
                "maximum": 6,
            },
        )
        self.assertEqual(
            scores["ben"],
            {
                "personal": 0,
                "role": 2,
                "mystery": 0,
                "total": 2,
                "maximum": 6,
            },
        )

    def test_inconclusive_mystery_awards_no_points_to_either_side(self):
        self.assertEqual(
            outcomes.mystery_score("inconclusive", False),
            0,
        )
        self.assertEqual(
            outcomes.mystery_score("inconclusive", True),
            0,
        )

    def test_objectives_and_achievements_must_cover_same_guests(self):
        objective = dict(full="x", partial="y", failed="z")

        with self.assertRaises(ValueError):
            outcomes.guest_outcomes(
                {"ana": {"personal": objective, "role": objective}},
                {},
            )


class Relationships(unittest.TestCase):
    def test_accusation_alone_changes_nothing(self):
        b = relationships.RelationshipBook()
        self.assertEqual(b.record("ana", "ben", "accusation"), "trust")
        self.assertEqual(b.record("ana", "ben", "lie"), "trust")

    def test_breach_worsens_and_recovery_needs_recognition(self):
        b = relationships.RelationshipBook()
        b.record("ana", "ben", "formal_breach")
        self.assertEqual(b.record("ana", "ben", "betrayal"), "broken")
        self.assertEqual(b.record("ana", "ben", "meaningful_amends"), "broken")
        self.assertEqual(b.record("ana", "ben", "meaningful_amends", recognised_by_other=True), "strained")
        self.assertEqual(b.state("ben", "ana"), "trust")  # views are per person
        self.assertEqual(len(b.history), 4)


class Consequences(unittest.TestCase):
    def test_commitment_needs_every_party_before_a_breach_counts(self):
        L = consequences.Ledger()
        c = L.propose_commitment("ana", ["ben"], "keep quiet about the letter")
        with self.assertRaises(consequences.ConsequenceError):
            L.breach(c["id"], "ben")  # not formal yet
        self.assertEqual(L.confirm(c["id"], "ben"), "formal")
        L.renegotiate(c["id"], "ben", "keep quiet until Day 4")
        self.assertEqual(c["status"], "proposed")
        L.confirm(c["id"], "ana")
        self.assertEqual(L.breach(c["id"], "ana")["status"], "breached")

    def test_accusation_reply_and_repeat(self):
        L = consequences.Ledger()
        a = L.accuse("ana", "ben", "was in the study", "the torn invitation")
        with self.assertRaises(consequences.ConsequenceError):
            L.reply(a["id"], "cat", "not me")
        L.reply(a["id"], "ben", "I was in the garden")
        with self.assertRaises(consequences.ConsequenceError):
            L.accuse("ana", "ben", "was in the study", "the torn invitation")
        L.accuse("ana", "ben", "was in the study", "the new photograph")

    def test_disclosure_keeps_original_and_private_stays_private(self):
        L = consequences.Ledger()
        d = L.disclose("ana", "the debt", "partial", "Ben owed him money", "participants")
        L.correct(d["id"], "ana", "It was a loan, not a debt", "correction")
        self.assertEqual(d["content"], "Ben owed him money")
        p = L.propose_commitment("cat", ["dev"], "share notes", visibility="private")
        self.assertNotIn(p, L.visible_to("eve"))
        self.assertIn(p, L.visible_to("dev"))

    
    def test_archivist_sees_consequences_but_players_respect_visibility(self):
        L = consequences.Ledger(archivist="arch")

        private = L.propose_commitment(
            "ana", ["ben"], "keep the letter private", visibility="private"
        )
        house = L.accuse(
            "cat", "dev", "hid the photograph", "the witness account"
        )

        self.assertIn(private, L.visible_to("arch"))
        self.assertIn(house, L.visible_to("arch"))

        self.assertIn(private, L.visible_to("ana"))
        self.assertIn(private, L.visible_to("ben"))
        self.assertNotIn(private, L.visible_to("cat"))

        self.assertIn(house, L.visible_to("eve"))

        self.assertNotIn(private, L.visible_to("arch", house_record_only=True))




class Perks(unittest.TestCase):
    def test_one_unused_perk_single_use_and_counter(self):
        P = perks.PerkLedger()
        P.grant("ana", "influence")

        with self.assertRaises(perks.PerkError):
            P.grant("ana", "information")

        effect = P.use(
            "ana", target="the accusation", day=2, duration_days=1
        )

        with self.assertRaises(perks.PerkError):
            P.use("ana")

        P.grant("ben", "protection")
        P.use("ben", day=2, against=effect["id"])
        self.assertEqual(effect["countered_by"], "ben")

        P.grant("cat", "conceal")
        with self.assertRaises(perks.PerkError):
            P.use("cat", day=2, against=effect["id"])

        P.expire(3)
        self.assertEqual(P.active, [])

    def test_invalid_use_does_not_consume_perk(self):
        P = perks.PerkLedger()
        P.grant("ana", "information")

        with self.assertRaises(perks.PerkError):
            P.use("ana", day=2)

        self.assertEqual(P.held["ana"], "information")
        self.assertEqual(P.used, [])

    def test_invalid_day_and_duration_are_rejected(self):
        P = perks.PerkLedger()
        P.grant("ana", "information")

        for day, duration in ((0, 1), (6, 1), (2, 0), (2, 6)):
            with self.assertRaises(perks.PerkError):
                P.use(
                    "ana",
                    target="letter-1",
                    day=day,
                    duration_days=duration,
                )

        self.assertEqual(P.held["ana"], "information")
        self.assertEqual(P.used, [])

    def test_counter_cannot_be_used_twice_or_after_expiry(self):
        P = perks.PerkLedger()
        P.grant("ana", "influence")
        effect = P.use(
            "ana",
            target="the accusation",
            day=2,
            duration_days=1,
        )

        P.grant("ben", "protection")
        P.use("ben", day=2, against=effect["id"])

        P.grant("cat", "protection")
        with self.assertRaises(perks.PerkError):
            P.use("cat", day=2, against=effect["id"])

        self.assertEqual(P.held["cat"], "protection")

    def test_effect_cannot_be_countered_after_expiry(self):
        P = perks.PerkLedger()
        P.grant("ana", "influence")
        effect = P.use(
            "ana",
            target="the accusation",
            day=2,
            duration_days=1,
        )

        P.grant("ben", "protection")
        with self.assertRaises(perks.PerkError):
            P.use("ben", day=3, against=effect["id"])

        self.assertEqual(P.held["ben"], "protection")


class Messaging(unittest.TestCase):
    def test_group_needs_all_approvals_and_hides_pre_join_history(self):
        po = messaging.PostOffice(archivist="arch")
        g = po.open_group("ana", at=1)
        po.invite(g, "ana", "ben")
        self.assertTrue(po.approve(g, "ana", "ben", at=2))
        po.send(g, "ana", "before cat", at=3)
        po.invite(g, "ana", "cat")
        self.assertFalse(po.approve(g, "ana", "cat", at=4))
        self.assertTrue(po.approve(g, "ben", "cat", at=5))
        po.send(g, "ben", "welcome", at=6)

        self.assertEqual(
            [m["text"] for m in po.read(g, "cat")],
            ["welcome"],
        )

        po.leave(g, "cat", at=7)
        po.send(g, "ana", "after cat left", at=8)
        po.invite(g, "ana", "cat")
        po.approve(g, "ben", "cat", at=9)

        self.assertEqual(
            po.read(g, "cat"),
            [],
        )

    def test_archivist_and_outsiders_cannot_read(self):
        po = messaging.PostOffice(archivist="arch")
        d = po.open_direct("ana", "ben", at=1)
        po.send(d, "ana", "secret", at=2)
        for who in ("arch", "cat"):
            with self.assertRaises(messaging.MessagingError):
                po.read(d, who)

    def test_block_stops_new_messages_but_keeps_history(self):
        po = messaging.PostOffice()
        d = po.open_direct("ana", "ben", at=1)
        po.send(d, "ana", "hello", at=2)
        po.block("ben", "ana")
        with self.assertRaises(messaging.MessagingError):
            po.send(d, "ana", "again", at=3)
        with self.assertRaises(messaging.MessagingError):
            po.open_direct("ana", "ben", at=4)
        self.assertEqual(len(po.read(d, "ben")), 1)
        po.close_all()
        with self.assertRaises(messaging.MessagingError):
            po.send(d, "ben", "late", at=5)
            
    
    def test_direct_conversation_closes_when_either_person_leaves(self):
        po = messaging.PostOffice()
        conversation = po.open_direct("ana", "ben", at=1)

        po.send(conversation, "ana", "Hello", at=2)
        po.leave(conversation, "ben", at=3)

        with self.assertRaises(messaging.MessagingError):
            po.send(conversation, "ana", "Are you there?", at=4)

        with self.assertRaises(messaging.MessagingError):
            po.send(conversation, "ben", "One last message", at=4)



class Schedule(unittest.TestCase):
    def test_london_times_follow_bst(self):
        self.assertEqual(schedule.release_time(date(2027, 7, 1), 1).astimezone(timezone.utc).hour, 8)
        self.assertEqual(schedule.release_time(date(2027, 1, 4), 1).astimezone(timezone.utc).hour, 9)
        s = schedule.house_status(datetime(2027, 7, 2, 20, 30, tzinfo=timezone.utc), date(2027, 7, 1))
        self.assertEqual((s["day"], s["phase"]), (2, "closed"))  # 21:30 London

    def test_releases_run_once_and_not_while_paused(self):
        sent = []
        log = schedule.ReleaseLog("g1", 3)
        log.paused = True
        self.assertEqual(log.run("d1-open", lambda: sent.append(1)), "paused")
        log.paused = False
        self.assertEqual(log.run("d1-open", lambda: sent.append(1)), "released")
        self.assertEqual(log.run("d1-open", lambda: sent.append(1)), "already_released")
        with self.assertRaises(ValueError):
            log.run("d1-open", lambda: None, game_id="g2", schedule_version=3)
        self.assertEqual(sent, [1])


class RolesAndScenarios(unittest.TestCase):
    def test_allocation_rules(self):
        ok = dict(zip(G, ["killer", "witness", "lookout", "insider", "confidant"]))
        self.assertEqual(roles.validate_allocation(ok), [])
        self.assertTrue(roles.validate_allocation(dict(ok, eve="killer")))
        self.assertTrue(roles.validate_allocation(dict(ok, eve="misinformed")))
        self.assertTrue(roles.validate_allocation({"a": "killer"}))
        self.assertTrue(roles.validate_allocation(ok, archivist_role="witness"))
        self.assertNotIn("ability", str(roles.public_role_guide()))

    def test_five_foundations(self):
        self.assertEqual(len(scenarios.FOUNDATIONS), 5)

    
    def test_role_count_matches_bible(self):
        self.assertEqual(len(roles.ROLES), roles.ROLE_COUNT_SPECIFIED)
        self.assertIn("mediator", roles.ROLES)
        self.assertIn("mediator", roles.ROLE_OBJECTIVES)
        self.assertNotIn("ability", str(roles.public_role_guide()))

    
    def test_duplicate_roles_need_distinct_design(self):
        allocation = {
            "ana": "witness",
            "ben": "witness",
            "cat": "killer",
            "dev": "insider",
            "eve": "confidant",
        }

        self.assertTrue(roles.validate_allocation(allocation))

    def test_duplicate_roles_allowed_when_all_three_dimensions_differ(self):
        allocation = {
            "ana": "witness",
            "ben": "witness",
            "cat": "killer",
            "dev": "insider",
            "eve": "confidant",
        }

        details = {
            "ana": {
                "knowledge": "saw the arrival",
                "objective": "protect a friendship",
                "ability": "share a private observation",
            },
            "ben": {
                "knowledge": "heard the argument",
                "objective": "expose an old promise",
                "ability": "request a separate account",
            },
        }

        self.assertEqual(
            roles.validate_allocation(
                allocation,
                duplicate_role_details=details,
            ),
            [],
        )


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.ledger = evidence.EvidenceLedger(archivist="arch")
        self.original = self.ledger.add(
            "letter-1",
            "ana",
            "The letter",
            "An original private letter",
            "Found in the study",
            visibility="private",
            recipients=["ben"],
        )

    def test_private_evidence_blocks_unauthorised_discovery(self):
        with self.assertRaises(evidence.EvidenceError):
            self.ledger.discover("letter-1", "cat", day=1)

        self.assertEqual(self.ledger.discoveries, [])

    def test_authorised_recipient_can_discover(self):
        discovery = self.ledger.discover(
            "letter-1", "ben", day=1
        )

        self.assertEqual(discovery["discoverer"], "ben")
        self.assertEqual(len(self.original["provenance"]), 2)

    def test_archivist_can_access_private_evidence(self):
        discovery = self.ledger.discover(
            "letter-1", "arch", day=1
        )

        self.assertEqual(discovery["discoverer"], "arch")

    def test_private_evidence_blocks_unauthorised_challenge(self):
        with self.assertRaises(evidence.EvidenceError):
            self.ledger.challenge(
                "letter-1",
                "cat",
                "authenticity",
                "This letter is false.",
            )

        self.assertEqual(self.ledger.challenges, [])

    def test_challenge_visibility_is_enforced(self):
        challenge = self.ledger.challenge(
            "letter-1",
            "ben",
            "context",
            "The date may be misleading.",
            visibility="private",
            recipients=["ana"],
        )

        self.assertIn(challenge, self.ledger.visible_challenges("ana"))
        self.assertIn(challenge, self.ledger.visible_challenges("ben"))
        self.assertNotIn(challenge, self.ledger.visible_challenges("cat"))
        self.assertIn(challenge, self.ledger.visible_challenges("arch"))

    def test_challenge_does_not_change_original_evidence(self):
        original_content = self.original["content"]
        original_source = self.original["source"]

        self.ledger.challenge(
            "letter-1",
            "ben",
            "contradiction",
            "The account conflicts with another statement.",
        )

        self.assertEqual(self.original["content"], original_content)
        self.assertEqual(self.original["source"], original_source)
        self.assertEqual(
            self.ledger.challenges[0]["status"],
            "unresolved",
        )

    def test_unknown_evidence_cannot_be_discovered_or_challenged(self):
        with self.assertRaises(evidence.EvidenceError):
            self.ledger.discover("missing", "ana", day=1)

        with self.assertRaises(evidence.EvidenceError):
            self.ledger.challenge(
                "missing",
                "ana",
                "context",
                "There is a problem.",
            )

    
    def test_private_evidence_cannot_be_promoted_to_house(self):
        with self.assertRaises(evidence.EvidenceError):
            self.ledger.discover(
                "letter-1",
                "ben",
                day=1,
                visibility="house",
            )

        with self.assertRaises(evidence.EvidenceError):
            self.ledger.challenge(
                "letter-1",
                "ben",
                "context",
                "This needs wider attention.",
                visibility="participants",
                recipients=["cat"],
            )

    def test_participant_evidence_cannot_be_promoted_to_house(self):
        self.ledger.add(
            "photo-1",
            "ana",
            "Photograph",
            "A photograph",
            "The hallway",
            visibility="participants",
            recipients=["ben"],
        )

        with self.assertRaises(evidence.EvidenceError):
            self.ledger.discover(
                "photo-1",
                "ben",
                day=2,
                visibility="house",
            )

    def test_discovery_cannot_add_unauthorised_recipients(self):
        with self.assertRaises(evidence.EvidenceError):
            self.ledger.discover(
                "letter-1",
                "ben",
                day=1,
                visibility="private",
                recipients=["cat"],
            )

    def test_house_evidence_can_be_discovered_by_house_members(self):
        self.ledger.add(
            "house-1",
            "arch",
            "House statement",
            "An official statement",
            "The House",
            visibility="house",
            house_original=True,
        )

        discovery = self.ledger.discover(
            "house-1",
            "cat",
            day=1,
            visibility="house",
        )

        self.assertEqual(discovery["discoverer"], "cat")

    def test_private_discovery_provenance_is_hidden_from_other_players(self):
        self.ledger.add(
            "house-letter",
            "arch",
            "House letter",
            "Original letter",
            "The library",
            visibility="house",
            house_original=True,
        )

        private_discovery = self.ledger.discover(
            "house-letter",
            "ana",
            day=2,
            visibility="private",
        )

        house_discovery = self.ledger.discover(
            "house-letter",
            "ben",
            day=2,
            visibility="house",
        )

        ben_evidence = next(
            item for item in self.ledger.visible_evidence("ben")
            if item["id"] == "house-letter"
        )
        ana_evidence = next(
            item for item in self.ledger.visible_evidence("ana")
            if item["id"] == "house-letter"
        )
        archivist_evidence = next(
            item for item in self.ledger.visible_evidence("arch")
            if item["id"] == "house-letter"
        )
        ben_discoveries = [
            entry
            for entry in ben_evidence["provenance"]
            if entry["event"] == "discovered"
        ]

        self.assertEqual(
            [entry["by"] for entry in ben_discoveries],
            ["ben"],
        )

        self.assertEqual(
            len([
                entry
                for entry in ana_evidence["provenance"]
                if entry["event"] == "discovered"
            ]),
            2,
        )

        self.assertEqual(
            len([
                entry
                for entry in archivist_evidence["provenance"]
                if entry["event"] == "discovered"
            ]),
            2,
        )

        # The original record retains the complete history.
        self.assertEqual(
            len(self.ledger.evidence["house-letter"]["provenance"]),
            3,
        )

class AccessPolicyTests(unittest.TestCase):
    def test_missing_viewer_is_denied(self):
        policy = __import__(
            "lockin.access", fromlist=["AccessPolicy"]
        ).AccessPolicy()

        self.assertFalse(
            policy.can_view_consequence(
                None, "private", {"ana", "ben"}
            )
        )

    def test_unconfigured_archivist_does_not_grant_access(self):
        ledger = consequences.Ledger()

        private = ledger.propose_commitment(
            "ana", ["ben"], "keep the letter private",
            visibility="private"
        )

        self.assertNotIn(private, ledger.visible_to(None))

    def test_archivist_cannot_read_private_conversation(self):
        policy = __import__(
            "lockin.access", fromlist=["AccessPolicy"]
        ).AccessPolicy(archivist_id="arch")

        self.assertFalse(
            policy.can_read_conversation("arch", {"arch", "ana"})
        )

    def test_conversation_members_can_read(self):
        policy = __import__(
            "lockin.access", fromlist=["AccessPolicy"]
        ).AccessPolicy(archivist_id="arch")

        self.assertTrue(
            policy.can_read_conversation("ana", {"ana", "ben"})
        )

    def test_unknown_visibility_is_denied(self):
        policy = __import__(
            "lockin.access", fromlist=["AccessPolicy"]
        ).AccessPolicy(archivist_id="arch")

        self.assertFalse(
            policy.can_view_consequence(
                "arch", "unknown", {"ana"}
            )
        )

class PerkActionIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.perks = perks.PerkLedger()
        self.evidence = evidence.EvidenceLedger(archivist="arch")
        self.service = PerkActionService(
            self.perks,
            self.evidence,
        )

        self.evidence.add(
            "letter-1",
            "ana",
            "The letter",
            "Original letter content",
            "Found in the study",
            visibility="private",
            recipients=["ben"],
        )

    def test_information_perk_creates_real_challenge(self):
        self.perks.grant("ben", "information")

        challenge = self.service.challenge(
            "ben",
            "letter-1",
            "context",
            "The date may be misleading.",
            day=2,
        )

        self.assertEqual(len(self.evidence.challenges), 1)
        self.assertIs(self.evidence.challenges[0], challenge)
        self.assertNotIn("ben", self.perks.held)
        self.assertEqual(len(self.perks.used), 1)
        self.assertEqual(self.perks.active, [])

    def test_failed_challenge_does_not_consume_information(self):
        self.perks.grant("cat", "information")

        with self.assertRaises(evidence.EvidenceError):
            self.service.challenge(
                "cat",
                "letter-1",
                "context",
                "I cannot access this letter.",
                day=2,
            )

        self.assertEqual(
            self.perks.held["cat"],
            "information",
        )
        self.assertEqual(self.perks.used, [])
        self.assertEqual(self.evidence.challenges, [])

    def test_information_cannot_bypass_evidence_permissions(self):
        self.perks.grant("cat", "information")

        with self.assertRaises(evidence.EvidenceError):
            self.service.challenge(
                "cat",
                "letter-1",
                "context",
                "I want to challenge this.",
                day=2,
                visibility="house",
            )

        self.assertEqual(
            self.perks.held["cat"],
            "information",
        )
        self.assertEqual(self.evidence.challenges, [])

    def test_information_requires_information_perk(self):
        self.perks.grant("ben", "protection")

        with self.assertRaises(perks.PerkError):
            self.service.challenge(
                "ben",
                "letter-1",
                "context",
                "The date may be misleading.",
                day=2,
            )

        self.assertEqual(self.evidence.challenges, [])


    def test_discovery_perk_conceals_and_then_expires(self):
        self.evidence.add(
            "house-letter",
            "arch",
            "House letter",
            "Original house letter",
            "Found in the library",
            visibility="house",
            house_original=True,
        )

        discovery = self.evidence.discover(
            "house-letter",
            "ana",
            day=2,
            visibility="house",
        )

        challenge = self.evidence.challenge(
            "house-letter",
            "ana",
            "context",
            "The letter's date may be misleading.",
            visibility="house",
        )

        original_content = self.evidence.evidence[
            "house-letter"
        ]["content"]
        original_provenance = list(
            self.evidence.evidence["house-letter"]["provenance"]
        )

        self.perks.grant("ana", "discovery")
        concealment = self.service.conceal(
            "ana",
            discovery["id"],
            day=2,
            duration_days=1,
        )

        self.assertEqual(concealment["status"], "active")
        self.assertIn(
            discovery,
            self.evidence.visible_discoveries("ana", day=2),
        )
        self.assertIn(
            discovery,
            self.evidence.visible_discoveries("arch", day=2),
        )
        self.assertNotIn(
            discovery,
            self.evidence.visible_discoveries("ben", day=2),
        )
        self.assertIn(
            self.evidence.evidence["house-letter"],
            self.evidence.visible_evidence("ana", day=2),
        )
        self.assertIn(
            self.evidence.evidence["house-letter"],
            self.evidence.visible_evidence("arch", day=2),
        )
        # The House original stays visible: only the discovery record is hidden.
        ben_evidence = next(
            item
            for item in self.evidence.visible_evidence(
                "ben",
                day=2,
            )
            if item["id"] == "house-letter"
        )

        self.assertEqual(
            ben_evidence["content"],
            original_content,
        )

        self.assertEqual(
            [
                entry["by"]
                for entry in ben_evidence["provenance"]
                if entry["event"] == "discovered"
            ],
            [],
        )
        self.assertNotIn(
            discovery,
            self.evidence.visible_discoveries(
                "arch",
                house_record_only=True,
                day=2,
            ),
        )
        self.assertIn(
            challenge,
            self.evidence.visible_challenges("ana", day=2),
        )
        self.assertIn(
            challenge,
            self.evidence.visible_challenges("arch", day=2),
        )
        self.assertNotIn(
            challenge,
            self.evidence.visible_challenges("ben", day=2),
        )

        self.assertNotIn("ana", self.perks.held)
        self.assertEqual(len(self.perks.used), 1)

        self.assertEqual(
            self.evidence.evidence["house-letter"]["content"],
            original_content,
        )
        self.assertEqual(
            self.evidence.evidence["house-letter"]["provenance"],
            original_provenance,
        )

        self.service.expire(3)

        self.assertIn(
            challenge,
            self.evidence.visible_challenges("ben", day=3),
        )

        self.assertIn(
            self.evidence.evidence["house-letter"],
            self.evidence.visible_evidence("ben", day=3),
        )

        self.assertEqual(concealment["status"], "expired")
        self.assertIn(
            discovery,
            self.evidence.visible_discoveries("ben", day=3),
        )

    def test_failed_conceal_does_not_consume_discovery(self):
        self.evidence.add(
            "house-letter",
            "arch",
            "House letter",
            "Original house letter",
            "Found in the library",
            visibility="house",
            house_original=True,
        )

        discovery = self.evidence.discover(
            "house-letter",
            "ana",
            day=2,
            visibility="house",
        )

        self.perks.grant("ben", "discovery")

        with self.assertRaises(perks.PerkError):
            self.service.conceal(
                "ben",
                discovery["id"],
                day=2,
            )

        self.assertEqual(self.perks.held["ben"], "discovery")
        self.assertEqual(self.perks.used, [])
        self.assertEqual(self.evidence.concealments, [])

    def test_invalid_conceal_duration_does_not_consume_discovery(self):
        self.evidence.add(
            "house-letter",
            "arch",
            "House letter",
            "Original house letter",
            "Found in the library",
            visibility="house",
            house_original=True,
        )

        discovery = self.evidence.discover(
            "house-letter",
            "ana",
            day=2,
            visibility="house",
        )

        self.perks.grant("ana", "discovery")

        with self.assertRaises(perks.PerkError):
            self.service.conceal(
                "ana",
                discovery["id"],
                day=2,
                duration_days=0,
            )

        self.assertEqual(self.perks.held["ana"], "discovery")
        self.assertEqual(self.perks.used, [])
        self.assertEqual(self.evidence.concealments, [])

    def test_game_over_ends_active_concealments(self):
        self.evidence.add(
            "house-letter",
            "arch",
            "House letter",
            "Original house letter",
            "Found in the library",
            visibility="house",
            house_original=True,
        )

        discovery = self.evidence.discover(
            "house-letter",
            "ana",
            day=2,
            visibility="house",
        )

        self.perks.grant("ana", "discovery")
        concealment = self.service.conceal(
            "ana",
            discovery["id"],
            day=2,
            duration_days=5,
        )

        self.service.expire(5, game_over=True)

        self.assertEqual(concealment["status"], "expired")
        self.assertIn(
            discovery,
            self.evidence.visible_discoveries("ben", day=5),
        )

    def test_concealment_never_blocks_other_routes_to_a_house_original(self):
        """Game Bible 7: two independent routes; House originals can't be hidden."""
        self.evidence.add(
            "house-letter", "arch", "House letter", "Original house letter",
            "Found in the library", visibility="house", house_original=True,
        )
        discovery = self.evidence.discover("house-letter", "ana", day=2, visibility="house")
        self.perks.grant("ana", "discovery")
        self.service.conceal("ana", discovery["id"], day=2, duration_days=2)

        # Ben's own route still works, and he can challenge the original.
        ben_found = self.evidence.discover("house-letter", "ben", day=2, visibility="house")
        self.perks.grant("ben", "information")
        self.service.challenge("ben", "house-letter", "context", "I want to challenge this.", day=2)
        self.assertEqual(len(self.evidence.challenges), 1)
        self.assertNotIn("ben", self.perks.held)

        # Only Ana's discovery record is hidden from him.
        self.assertNotIn(discovery, self.evidence.visible_discoveries("ben", day=2))
        self.assertIn(ben_found, self.evidence.visible_discoveries("ben", day=2))

    def test_concealment_still_delays_shared_non_house_evidence(self):
        self.evidence.add(
            "ana-note", "ana", "Ana's note", "A copied page", "Ana's notebook",
            visibility="participants", recipients=("ben",),
        )
        discovery = self.evidence.discover("ana-note", "ana", day=2, visibility="private")
        self.perks.grant("ana", "discovery")
        self.service.conceal("ana", discovery["id"], day=2, duration_days=1)

        with self.assertRaises(evidence.EvidenceError):
            self.evidence.discover("ana-note", "ben", day=2, visibility="private")
        self.assertTrue(self.evidence._can_access_evidence("ana-note", "ana", day=2))
        self.assertTrue(self.evidence._can_access_evidence("ana-note", "arch", day=2))
        self.assertTrue(self.evidence._can_access_evidence("ana-note", "ben", day=3))


class InfluenceDeflectTests(unittest.TestCase):
    def setUp(self):
        self.perks = perks.PerkLedger()
        self.evidence = evidence.EvidenceLedger(archivist="arch")
        self.consequences = consequences.Ledger(archivist="arch")
        self.service = PerkActionService(
            self.perks,
            self.evidence,
            self.consequences,
        )
        self.accusation = self.consequences.accuse(
            "ana",
            "ben",
            "hid the photograph",
            "the witness account",
        )

    def test_only_accused_can_deflect(self):
        self.perks.grant("cat", "influence")

        with self.assertRaises(perks.PerkError):
            self.service.deflect("cat", self.accusation["id"], 2)

        self.assertEqual(self.perks.held["cat"], "influence")

    def test_deflection_hides_accusation_from_house(self):
        self.perks.grant("ben", "influence")
        self.service.deflect("ben", self.accusation["id"], 2)

        self.assertIn(self.accusation, self.consequences.visible_to("ana", day=2))
        self.assertIn(self.accusation, self.consequences.visible_to("ben", day=2))
        self.assertIn(self.accusation, self.consequences.visible_to("arch", day=2))
        self.assertNotIn(self.accusation, self.consequences.visible_to("cat", day=2))

        self.assertEqual(self.accusation["visibility"], "house")

    def test_accused_can_still_reply_during_deflection(self):
        self.perks.grant("ben", "influence")
        self.service.deflect("ben", self.accusation["id"], 2)

        self.consequences.reply(
            self.accusation["id"],
            "ben",
            "I did not hide it.",
        )
        self.assertEqual(self.accusation["reply"], "I did not hide it.")

    def test_deflection_expires_and_house_access_returns(self):
        self.perks.grant("ben", "influence")
        self.service.deflect(
            "ben",
            self.accusation["id"],
            2,
            duration_days=1,
        )

        self.assertNotIn(self.accusation, self.consequences.visible_to("cat", day=2))

        self.service.expire(3)

        self.assertIn(self.accusation, self.consequences.visible_to("cat", day=3))
        self.assertEqual(
            self.accusation["deflection"]["status"],
            "expired",
        )

    def test_protection_exposes_and_ends_deflection(self):
        self.perks.grant("ben", "influence")
        self.service.deflect(self.accusation["accused"], self.accusation["id"], 2)

        effect_id = self.accusation["deflection"]["effect_id"]
        self.perks.grant("cat", "protection")
        self.service.expose("cat", self.accusation["id"], effect_id, 2)

        self.assertIn(self.accusation, self.consequences.visible_to("cat", day=2))
        self.assertEqual(
            self.accusation["deflection"]["status"],
            "countered",
        )
        self.assertNotIn("cat", self.perks.held)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        from lockin import archive, evidence as ev, consequences as cq

        self.archive = archive
        self.ev = ev.EvidenceLedger(archivist="arch")
        self.cq = cq.Ledger(archivist="arch")

        self.ev.add(
            "house-letter",
            "arch",
            "House letter",
            "Original",
            "Library",
            visibility="house",
            house_original=True,
        )

        self.ev.add(
            "ana-note",
            "ana",
            "Ana's note",
            "Private page",
            "Notebook",
            visibility="private",
        )

        # Even explicit designation must not override private visibility.
        self.ev.evidence["ana-note"]["archive_designated"] = True

        self.truth = {
            "victim": "vic",
            "killer": "ben",
            "motive": "money",
            "chronology": ["21:40 study"],
        }

        self.cq.disclose(
            "ana",
            "private secret",
            "full",
            "Private information",
            visibility="private",
        )

        self.cq.disclose(
            "ben",
            "House statement",
            "public",
            "Shared statement",
            visibility="house",
        )

    def build(self, extra=()):
        return self.archive.build_archive(
            self.truth,
            self.ev,
            self.cq,
            {
                "result": "solved",
                "valid": 5,
                "correct": 4,
                "ballots": {"ana": {"killer": "ben"}},
            },
            {
                "ana": {"personal": 2, "role": 1},
                "ben": {"personal": 1, "role": 2},
            },
            ["ana", "ben"],
            extra,
        )

    def seal(self, archive):
        archive.seal({
            "completeness": True,
            "privacy": True,
            "safeguarding": True,
            "scoring": True,
        })

    def test_only_house_material_enters(self):
        archive = self.build()
        self.seal(archive)
        record = archive.read("ana")

        self.assertEqual(
            [item["id"] for item in record["evidence"]],
            ["house-letter"],
        )

        self.assertEqual(
            [item["subject"] for item in record["consequences"]],
            ["House statement"],
        )

        self.assertNotIn(
            "ana-note",
            [item["id"] for item in record["evidence"]],
        )

    def test_individual_scores_and_ballots_are_excluded(self):
        archive = self.build()
        self.seal(archive)
        record = archive.read("ana")

        self.assertNotIn("outcomes", record)
        self.assertNotIn("ballots", record["votes"])
        self.assertEqual(record["votes"]["result"], "solved")
        self.assertEqual(record["votes"]["valid"], 5)

    def test_private_messages_and_notebooks_are_rejected(self):
        for kind in (
            "private_message",
            "group_conversation",
            "notebook",
        ):
            with self.subTest(kind=kind):
                with self.assertRaises(self.archive.ArchiveError):
                    self.build(
                        extra=[
                            {
                                "source_type": kind,
                                "visibility": "house",
                            }
                        ]
                    )

    def test_all_additional_material_is_rejected(self):
        with self.assertRaises(self.archive.ArchiveError):
            self.build(
                extra=[
                    {
                        "source_type": "shared_story",
                        "visibility": "house",
                        "content": "Unapproved material",
                    }
                ]
            )

    def test_access_and_revocation(self):
        archive = self.build()
        self.seal(archive)

        with self.assertRaises(self.archive.ArchiveError):
            archive.read("stranger")

        archive.revoke("ana")

        with self.assertRaises(self.archive.ArchiveError):
            archive.read("ana")

        self.assertEqual(
            archive.read("ben")["truth"]["killer"],
            "ben",
        )

    def test_archive_has_no_correction_api(self):
        archive = self.build()

        self.assertFalse(hasattr(archive, "correct"))
        self.assertFalse(hasattr(archive, "corrections"))

    def test_seal_needs_all_checks(self):
        archive = self.build()

        with self.assertRaises(self.archive.ArchiveError):
            archive.seal({
                "completeness": True,
                "privacy": True,
                "scoring": True,
            })

        self.seal(archive)
        self.assertTrue(archive.sealed)

        with self.assertRaises(self.archive.ArchiveError):
            self.seal(archive)

    def test_archive_cannot_be_read_before_sealing(self):
        archive = self.build()

        with self.assertRaises(self.archive.ArchiveError):
            archive.read("ana")

        self.seal(archive)

        self.assertEqual(
            archive.read("ana")["truth"]["killer"],
            "ben",
        )

    def test_archive_is_a_snapshot(self):
        archive = self.build()
        self.seal(archive)

        # Changing the original ledger must not change the Archive.
        self.ev.evidence["house-letter"]["content"] = "Changed later"

        self.assertEqual(
            archive.read("ana")["evidence"][0]["content"],
            "Original",
        )

        # Changing a returned copy must not change the Archive either.
        returned = archive.read("ana")
        returned["truth"]["killer"] = "ana"

        self.assertEqual(
            archive.read("ana")["truth"]["killer"],
            "ben",
        )

    def test_archive_preserves_complete_discovery_provenance(self):
        self.ev.discover(
            "house-letter",
            "ana",
            day=2,
            visibility="private",
        )

        self.ev.discover(
            "house-letter",
            "ben",
            day=2,
            visibility="house",
        )

        archive = self.build()
        self.seal(archive)

        record = archive.read("ana")
        archived_evidence = record["evidence"][0]

        discoveries = [
            entry
            for entry in archived_evidence["provenance"]
            if entry["event"] == "discovered"
        ]

        self.assertEqual(
            [entry["by"] for entry in discoveries],
            ["ana", "ben"],
        )



if __name__ == "__main__":
    unittest.main()




