"""Stakes and grievances are set before the game and judged automatically."""

import json
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import game_store
import paths

from lockin import archivist_effects as fx
from lockin import archivist_stakes as stakes
from lockin import ballot_store, game_builder
from lockin.archivist_scoring import archivist_score
from lockin.outcomes import BallotError
from tests.test_archivist_effects import EffectTests as _Base, GAME, NOW

MOTIVES = ["financial_gain", "revenge", "jealousy"]


class GenerationTests(unittest.TestCase):
    def test_every_foundation_has_five_distinct_stakes_and_a_grievance(self):
        from lockin.scenarios import FOUNDATIONS
        for key in FOUNDATIONS:
            self.assertEqual(len({k for k, _, _ in stakes.STAKES[key]}), 5, key)
            self.assertIn("{guest}", stakes.GRIEVANCES[key])

    def test_stake_is_one_of_its_options(self):
        stake = stakes.create_stake("corporate_retreat", random.Random(3))
        self.assertIn(stake["key"], [o["key"] for o in stake["options"]])
        question = stakes.public_stake_question({"stake": stake})
        self.assertNotIn("key", question)
        self.assertNotIn(stake["summary"], json.dumps(question))

    def test_grievance_never_names_the_killer(self):
        guests = ["g1", "g2", "g3", "g4", "g5"]
        for seed in range(50):
            g = stakes.create_grievance("winter_retreat", guests, "g2",
                                        {x: "acc_" + x for x in guests}, random.Random(seed))
            self.assertNotEqual(g["target_guest_id"], "g2")
            self.assertEqual(g["target_account_id"], "acc_" + g["target_guest_id"])
            self.assertIn(g["target_guest_id"], g["summary"])

    def test_only_self_interested_and_vengeful_get_a_setup(self):
        args = ("country_estate", ["a", "b", "c", "d", "e"], "a", {x: x for x in "abcde"})
        self.assertIn("stake", stakes.create_for_agenda("self_interested", *args, random.Random(1)))
        self.assertIn("grievance", stakes.create_for_agenda("vengeful", *args, random.Random(1)))
        for agenda in ("loyal", "corrupt", "chaotic"):
            self.assertEqual(stakes.create_for_agenda(agenda, *args, random.Random(1)), {})

    def test_corrupt_wording_follows_the_specification(self):
        text = game_builder.ARCHIVIST_AGENDAS["corrupt"]
        self.assertIn("personal advantage", text)
        self.assertNotIn("Prevent", text)

    def test_build_game_writes_the_setup_before_the_game(self):
        enrolments = [dict(account_id=f"acc{i}", player_name=f"Guest {i}") for i in range(6)]
        for agenda in ("self_interested", "vengeful"):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                target = root / "games" / "g"
                target.mkdir(parents=True)
                real_choice = random.Random.choice

                def choose(rng, seq):
                    if list(seq) == list(game_builder.ARCHIVIST_AGENDAS):
                        return agenda
                    return real_choice(rng, seq)

                with patch.object(game_builder, "DATA", root), \
                        patch.object(game_builder, "ensure_data_dir", lambda: None), \
                        patch.object(game_builder, "game_dir", lambda _id: target), \
                        patch.object(random.Random, "choice", choose):
                    game_builder.build_game("g", "T", "corporate_retreat", "2027-01-04",
                                            enrolments, "Arch", "arch")
                private = json.loads((target / "archivist_private.json").read_text())
                master = (target / "archivist_master_file.txt").read_text()
                if agenda == "self_interested":
                    self.assertIn(private["stake"]["summary"], master)
                else:
                    g = private["grievance"]
                    killer = json.loads((target / "mystery.json").read_text())["truth"]["killer_id"]
                    self.assertNotEqual(g["target_guest_id"], killer)
                    self.assertIn(g["target_account_id"], {e["account_id"] for e in enrolments})
                    self.assertIn(g["summary"], master)


class ScoringTests(_Base):
    def set_agenda(self, key, **extra):
        game_store.write_game_json(GAME, "archivist_private.json",
                                   {"account_id": "arch", "agenda": {"key": key}, **extra})

    def stake(self):
        return {"fact_id": "archivist_stake", "key": "a", "label": "A", "summary": "s",
                "options": [{"key": k, "label": k.upper()} for k in "abcde"]}

    def close(self, guesses):
        game_store.write_game_json(GAME, "game_manifest.json",
                                   {"game_id": GAME, "status": "prepared", "lifecycle": "closed"})
        game_store.write_game_json(GAME, "final_ballot.json", dict(
            opened=True, sealed=False, ballots={}, stake_guesses=guesses, result={"result": "unsolved"}))

    def agenda(self):
        return archivist_score(GAME)["components"]["agenda"]

    def test_stake_protected_is_judged_from_ballots_not_a_tick(self):
        self.set_agenda("self_interested", stake=self.stake())
        self.assertFalse(self.agenda()["stake_protected"]["earned"])  # not closed yet
        self.close({"ben": "a", "cat": "b", "dev": "c", "eve": None})
        self.assertTrue(self.agenda()["stake_protected"]["earned"])   # 1 of 3: hidden
        self.close({"ben": "a", "cat": "a", "dev": "c"})
        self.assertFalse(self.agenda()["stake_protected"]["earned"])  # 2 of 3: disclosed
        self.close({"ben": "a", "cat": "a", "dev": "c", "eve": "d"})
        self.assertTrue(self.agenda()["stake_protected"]["earned"])   # 2 of 4: not a majority

    def test_trusted_disclosure_event_discloses_the_stake(self):
        self.set_agenda("self_interested", stake=self.stake())
        self.close({})
        event = {"event_type": "disclosure", "metadata": {"fact_id": "archivist_stake"}}
        with patch("lockin.game_event_store.load_game_event_ledger") as ledger:
            ledger.return_value.all_events.return_value = [event]
            self.assertFalse(self.agenda()["stake_protected"]["earned"])

    def test_game_without_a_stake_cannot_earn_it(self):
        self.set_agenda("self_interested")
        self.close({})
        self.assertFalse(self.agenda()["stake_protected"]["earned"])

    def test_vengeful_hearing_must_concern_the_grievance_guest(self):
        self.set_agenda("vengeful", grievance={"target_account_id": "cat", "target_guest_id": "g",
                                               "summary": "x", "fact_id": "archivist_grievance"})
        other = self.act("special_challenge", {"challenge": "formal_hearing", "recipient_account_id": "dev"})
        fx.respond_to_opportunity(GAME, other, "dev", False, None, self.out, NOW)
        self.assertFalse(self.agenda()["redress_process"]["earned"])
        mine = self.act("special_challenge", {"challenge": "formal_hearing", "recipient_account_id": "cat"})
        fx.respond_to_opportunity(GAME, mine, "cat", False, None, self.out, NOW)
        self.assertTrue(self.agenda()["redress_process"]["earned"])

    def test_judgement_needs_a_guest_to_take_something_up_not_action_counts(self):
        for _ in range(4):
            self.act("procedural_announcement", {"notice": "rules_reminder"})
            self.next_day()
        sj = archivist_score(GAME)["components"]["strategic_judgement"]
        self.assertNotIn("disciplined_play", sj)
        self.assertFalse(sj["opportunity_taken_up"]["earned"])   # busy is not enough
        opp = self.act("standard_challenge", {"challenge": "open_question"})
        fx.respond_to_opportunity(GAME, opp, "ben", True, None, self.out, NOW, reply="My answer.")
        sj = archivist_score(GAME)["components"]["strategic_judgement"]
        self.assertTrue(sj["opportunity_taken_up"]["earned"])    # one meaningful take-up is

    def test_expired_offer_does_not_conclude_it(self):
        opp = self.act("special_challenge", {"challenge": "formal_hearing", "recipient_account_id": "dev"})
        game_store.write_game_json(GAME, "final_ballot.json", dict(opened=True, sealed=True))
        self.assertFalse(archivist_score(GAME)["components"]["consequence_management"]
                         ["offers_concluded"]["earned"])
        fx.respond_to_opportunity(GAME, opp, "dev", False, None, self.out, NOW)
        self.assertTrue(archivist_score(GAME)["components"]["consequence_management"]
                        ["offers_concluded"]["earned"])


class BallotGuessTests(_Base):
    def setUp(self):
        super().setUp()
        game_store.write_game_json(GAME, "archivist_private.json", {
            "account_id": "arch", "agenda": {"key": "self_interested"},
            "stake": {"fact_id": "archivist_stake", "key": "a", "label": "A", "summary": "secret",
                      "options": [{"key": k, "label": k.upper()} for k in "abcde"]}})
        game_store.write_game_json(GAME, "game_manifest.json",
                                   {"game_id": GAME, "status": "prepared", "lifecycle": "active"})
        ballot_store.open_final_ballot(GAME, "arch", MOTIVES)

    def test_guess_is_validated_locked_and_hidden_from_the_archivist(self):
        with self.assertRaises(BallotError):
            ballot_store.lock_final_ballot(GAME, "ben", "ana", "revenge", archivist_stake="zzz")
        ballot_store.lock_final_ballot(GAME, "ben", "ana", "revenge", archivist_stake="a")
        mine = ballot_store.final_ballot_status(GAME, "ben")
        self.assertEqual(mine["my_stake_guess"], "a")
        self.assertNotIn("secret", json.dumps(mine))
        arch = ballot_store.final_ballot_status(GAME, "arch")
        self.assertNotIn("stake_guesses", json.dumps(arch))
        self.assertNotIn("my_stake_guess", arch)


# The base class's own tests already run in test_archivist_effects.
for _cls in (ScoringTests, BallotGuessTests):
    for _name in [n for n in vars(_Base) if n.startswith("test_")]:
        setattr(_cls, _name, None)
del _Base, _cls, _name  # keep the imported base class out of this module's test run

if __name__ == "__main__":
    unittest.main()
