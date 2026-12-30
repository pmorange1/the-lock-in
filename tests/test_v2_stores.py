"""Permission and persistence tests for the game-scoped v2 stores."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game_store
import paths

from lockin import ballot_store, consequence_store, membership, messaging_store
from lockin.messaging import MessagingError
from lockin.outcomes import BallotError

GAME = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
GUESTS = ["ana", "ben", "cat", "dev", "eve"]
MOTIVES = ["financial_gain", "revenge", "jealousy"]


class StoreTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        root = Path(temporary.name)
        for target in (paths, game_store):
            patcher = patch.object(target, "DATA", root)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(temporary.cleanup)
        self.make_game(GAME)
        self.make_game(OTHER, guests=["zed", "yan", "xia", "wil", "val"], archivist="arch2")

    def make_game(self, game_id, guests=GUESTS, archivist="arch", statuses=None, lifecycle=None):
        manifest = {"game_id": game_id, "status": "prepared"}
        if lifecycle:
            manifest["lifecycle"] = lifecycle
        game_store.write_game_json(game_id, "game_manifest.json", manifest)
        statuses = statuses or {}
        assignments = [
            dict(account_id=g, player_name=g.title(), role_key="witness",
                 is_archivist=False, status=statuses.get(g, "active"))
            for g in guests
        ] + [dict(account_id=archivist, player_name="Archivist", is_archivist=True)]
        game_store.write_game_json(game_id, "player_assignments.json", assignments)

    def set_status(self, **statuses):
        self.make_game(GAME, statuses=statuses)

    def set_lifecycle(self, lifecycle):
        self.make_game(GAME, lifecycle=lifecycle)


class MembershipTests(StoreTestCase):
    def test_roles_come_from_assignments_not_the_client(self):
        self.assertEqual(membership.member(GAME, "ana").kind, "guest")
        self.assertTrue(membership.member(GAME, "arch").is_archivist)

    def test_non_member_removed_and_other_game_look_identical(self):
        self.set_status(eve="removed")
        for game_id, account in ((GAME, "zed"), (GAME, "eve"), (GAME, ""), (OTHER, "ana"),
                                 ("33333333-3333-4333-8333-333333333333", "ana"), ("bad", "ana")):
            with self.subTest(game=game_id, account=account):
                with self.assertRaises(membership.NotFound) as caught:
                    membership.member(game_id, account)
                self.assertEqual(str(caught.exception), "Not found.")

    def test_paused_and_withdrawn_members_can_read_but_not_write(self):
        self.set_status(dev="paused", eve="withdrawn")
        for who in ("dev", "eve"):
            membership.reader(GAME, who)
            with self.assertRaises(membership.NotAllowed):
                membership.guest_writer(GAME, who)

    def test_paused_game_blocks_all_writes(self):
        self.set_lifecycle("paused")
        with self.assertRaises(membership.NotAllowed):
            membership.guest_writer(GAME, "ana")


class BallotStoreTests(StoreTestCase):
    def open(self):
        ballot_store.open_final_ballot(GAME, "arch", MOTIVES)

    def test_only_archivist_opens_and_only_once(self):
        with self.assertRaises(membership.NotFound):
            ballot_store.open_final_ballot(GAME, "ana", MOTIVES)
        self.open()
        with self.assertRaises(BallotError):
            self.open()

    def test_cannot_vote_before_open_or_twice(self):
        with self.assertRaises(BallotError):
            ballot_store.lock_final_ballot(GAME, "ana", "ben", "money")
        self.open()
        ballot_store.lock_final_ballot(GAME, "ana", "ben", "money")
        with self.assertRaises(BallotError):
            ballot_store.lock_final_ballot(GAME, "ana", "cat", "revenge")

    def test_ballots_stay_sealed_from_everyone_including_archivist(self):
        self.open()
        ballot_store.lock_final_ballot(GAME, "ana", "ben", "money")
        ben = ballot_store.final_ballot_status(GAME, "ben")
        self.assertIsNone(ben["my_ballot"])
        self.assertNotIn("ballots", ben)
        arch = ballot_store.final_ballot_status(GAME, "arch")
        self.assertEqual(arch["locked_count"], 1)
        self.assertNotIn("ballots", arch)
        self.assertEqual(ballot_store.final_ballot_status(GAME, "ana")["my_ballot"]["motive"],
                         "financial_gain")

    def test_archivist_cannot_vote_and_paused_guest_cannot_vote(self):
        self.open()
        with self.assertRaises(membership.NotFound):
            ballot_store.lock_final_ballot(GAME, "arch", "ben", "money")
        self.set_status(dev="paused")
        with self.assertRaises(membership.NotAllowed):
            ballot_store.lock_final_ballot(GAME, "dev", "ben", "money")

    def test_unseal_reveals_result_and_closes_voting(self):
        self.open()
        for guest in ("ana", "cat", "dev"):
            ballot_store.lock_final_ballot(GAME, guest, "ben", "greed")
        ballot_store.lock_final_ballot(GAME, "eve", abstain=True)
        with self.assertRaises(membership.NotFound):
            ballot_store.unseal_final_ballot(GAME, "ana", "ben", "financial_gain")
        result = ballot_store.unseal_final_ballot(GAME, "arch", "ben", "financial_gain")
        self.assertEqual((result["result"], result["valid"]), ("solved", 3))
        with self.assertRaises(BallotError):
            ballot_store.lock_final_ballot(GAME, "ben", "cat", "revenge")
        with self.assertRaises(BallotError):
            ballot_store.unseal_final_ballot(GAME, "arch", "ben", "financial_gain")
        self.assertEqual(len(ballot_store.final_ballot_status(GAME, "ben")["ballots"]), 4)

    def test_fewer_than_three_valid_votes_is_inconclusive_not_killer_win(self):
        self.open()
        ballot_store.lock_final_ballot(GAME, "ana", "ben", "money")
        ballot_store.lock_final_ballot(GAME, "cat", abstain=True)
        result = ballot_store.unseal_final_ballot(GAME, "arch", "ben", "financial_gain")
        self.assertEqual(result["result"], "inconclusive")
        self.assertFalse(result["killer_role_victory"])

    def test_games_are_isolated(self):
        self.open()
        ballot_store.lock_final_ballot(GAME, "ana", "ben", "money")
        with self.assertRaises(BallotError):
            ballot_store.lock_final_ballot(OTHER, "zed", "yan", "money")
        with self.assertRaises(membership.NotFound):
            ballot_store.final_ballot_status(OTHER, "ana")


class MessagingStoreTests(StoreTestCase):
    def test_direct_conversation_is_private_and_persisted(self):
        cid = messaging_store.open_direct(GAME, "ana", "ben")
        messaging_store.send(GAME, "ana", cid, "meet me in the library")
        self.assertEqual([m["text"] for m in messaging_store.read(GAME, "ben", cid)],
                         ["meet me in the library"])
        for outsider in ("cat", "arch", "zed"):
            with self.subTest(outsider=outsider):
                with self.assertRaises(membership.NotFound):
                    messaging_store.read(GAME, outsider, cid)

    def test_unknown_and_foreign_conversations_give_same_error(self):
        cid = messaging_store.open_direct(GAME, "ana", "ben")
        errors = set()
        for target in (cid, 999):
            with self.assertRaises(membership.NotFound) as caught:
                messaging_store.read(GAME, "cat", target)
            errors.add(str(caught.exception))
        self.assertEqual(len(errors), 1)

    def test_archivist_has_no_messaging_route(self):
        with self.assertRaises(membership.NotFound):
            messaging_store.open_group(GAME, "arch")
        with self.assertRaises(membership.NotFound):
            messaging_store.open_direct(GAME, "ana", "arch")
        with self.assertRaises(membership.NotFound):
            messaging_store.my_conversations(GAME, "arch")

    def test_cannot_message_someone_outside_the_game(self):
        with self.assertRaises(membership.NotFound):
            messaging_store.open_direct(GAME, "ana", "zed")

    def test_group_rejoin_does_not_restore_history(self):
        gid = messaging_store.open_group(GAME, "ana")
        messaging_store.invite(GAME, "ana", gid, "ben")
        self.assertTrue(messaging_store.approve(GAME, "ana", gid, "ben"))
        messaging_store.send(GAME, "ana", gid, "before ben left")
        messaging_store.leave(GAME, "ben", gid)
        messaging_store.send(GAME, "ana", gid, "while ben was away")
        messaging_store.invite(GAME, "ana", gid, "ben")
        messaging_store.approve(GAME, "ana", gid, "ben")
        messaging_store.send(GAME, "ana", gid, "welcome back")
        self.assertEqual([m["text"] for m in messaging_store.read(GAME, "ben", gid)],
                         ["welcome back"])

    def test_direct_closes_for_both_when_one_leaves(self):
        cid = messaging_store.open_direct(GAME, "ana", "ben")
        messaging_store.leave(GAME, "ben", cid)
        for who in ("ana", "ben"):
            with self.assertRaises(MessagingError):
                messaging_store.send(GAME, who, cid, "hello?")

    def test_paused_guest_reads_but_cannot_send(self):
        cid = messaging_store.open_direct(GAME, "ana", "ben")
        messaging_store.send(GAME, "ana", cid, "hi")
        self.set_status(ben="paused")
        self.assertEqual(len(messaging_store.read(GAME, "ben", cid)), 1)
        with self.assertRaises(membership.NotAllowed):
            messaging_store.send(GAME, "ben", cid, "hi back")

    def test_removed_guest_loses_access(self):
        cid = messaging_store.open_direct(GAME, "ana", "ben")
        self.set_status(ben="removed")
        with self.assertRaises(membership.NotFound):
            messaging_store.read(GAME, "ben", cid)

    def test_block_stops_new_direct_messages(self):
        cid = messaging_store.open_direct(GAME, "ana", "ben")
        messaging_store.block(GAME, "ben", "ana")
        with self.assertRaises(MessagingError):
            messaging_store.send(GAME, "ana", cid, "please")
        with self.assertRaises(MessagingError):
            messaging_store.open_direct(GAME, "ana", "ben")

    def test_closing_the_game_closes_conversations_without_reading(self):
        cid = messaging_store.open_direct(GAME, "ana", "ben")
        with self.assertRaises(membership.NotFound):
            messaging_store.close_game_conversations(GAME, "ana")
        self.assertIsNone(messaging_store.close_game_conversations(GAME, "arch"))
        with self.assertRaises(MessagingError):
            messaging_store.send(GAME, "ana", cid, "late")

    def test_listing_shows_only_own_conversations(self):
        messaging_store.open_direct(GAME, "ana", "ben")
        messaging_store.open_direct(GAME, "cat", "dev")
        self.assertEqual([c["members"] for c in messaging_store.my_conversations(GAME, "ana")],
                         [["ana", "ben"]])


class ConsequenceStoreTests(StoreTestCase):
    def test_private_commitment_hidden_from_others_visible_to_archivist(self):
        record = consequence_store.propose_commitment(GAME, "ana", ["ben"], "say nothing",
                                                      visibility="private")
        self.assertEqual(consequence_store.confirm_commitment(GAME, "ben", record["id"]), "formal")
        self.assertEqual(consequence_store.visible_records(GAME, "cat"), [])
        self.assertEqual(len(consequence_store.visible_records(GAME, "arch")), 1)
        with self.assertRaises(membership.NotFound):
            consequence_store.confirm_commitment(GAME, "cat", record["id"])

    def test_archivist_cannot_create_player_records(self):
        with self.assertRaises(membership.NotFound):
            consequence_store.accuse(GAME, "arch", "ben", "lied", "the letter")

    def test_parties_must_belong_to_the_game(self):
        with self.assertRaises(membership.NotFound):
            consequence_store.propose_commitment(GAME, "ana", ["zed"], "help me")
        with self.assertRaises(membership.NotFound):
            consequence_store.accuse(GAME, "ana", "arch", "lied", "the letter")

    def test_house_accusation_and_reply_persist(self):
        record = consequence_store.accuse(GAME, "ana", "ben", "was in the study", "the invite")
        consequence_store.reply(GAME, "ben", record["id"], "I was outside")
        seen = consequence_store.visible_records(GAME, "eve")
        self.assertEqual(seen[0]["reply"], "I was outside")
        self.assertEqual(consequence_store.visible_records(OTHER, "zed"), [])

    def test_disclosure_correction_keeps_the_original(self):
        record = consequence_store.disclose(GAME, "ana", "the debt", "partial",
                                            "Ben owed money", "house")
        corrected = consequence_store.correct_disclosure(GAME, "ana", record["id"], "It was a loan")
        self.assertEqual(corrected["content"], "Ben owed money")
        self.assertEqual(corrected["log"][0]["note"], "It was a loan")


class LifecycleAndRevealTests(StoreTestCase):
    def test_archivist_cannot_open_ballot_in_paused_or_void_game(self):
        for lifecycle in ("paused", "void", "closed"):
            with self.subTest(lifecycle=lifecycle):
                self.set_lifecycle(lifecycle)
                with self.assertRaises(membership.NotAllowed):
                    ballot_store.open_final_ballot(GAME, "arch", MOTIVES)

    def test_unseal_refused_while_paused(self):
        ballot_store.open_final_ballot(GAME, "arch", MOTIVES)
        self.set_lifecycle("paused")
        with self.assertRaises(membership.NotAllowed):
            ballot_store.unseal_final_ballot(GAME, "arch", "ben", "financial_gain")

    def test_conversations_can_still_be_closed_at_game_end(self):
        messaging_store.open_direct(GAME, "ana", "ben")
        self.set_lifecycle("closed")
        messaging_store.close_game_conversations(GAME, "arch")
        self.set_lifecycle("paused")
        with self.assertRaises(membership.NotAllowed):
            messaging_store.close_game_conversations(GAME, "arch")

    def test_reveal_lists_each_voters_result(self):
        ballot_store.open_final_ballot(GAME, "arch", MOTIVES)
        ballot_store.lock_final_ballot(GAME, "ana", "ben", "money")
        ballot_store.lock_final_ballot(GAME, "cat", "ben", "revenge")
        ballot_store.lock_final_ballot(GAME, "dev", "eve", "money")
        ballot_store.lock_final_ballot(GAME, "eve", abstain=True)
        result = ballot_store.unseal_final_ballot(GAME, "arch", "ben", "financial_gain")
        self.assertEqual(result["per_voter"], {"ana": "correct", "cat": "killer_only",
                                               "dev": "incorrect", "eve": "abstained"})
