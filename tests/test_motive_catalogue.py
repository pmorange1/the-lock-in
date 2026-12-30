"""Tests for the versioned motive catalogue and ballot matching."""

import unittest

from lockin import motive_catalogue as mc
from lockin import outcomes

GUESTS = ["ana", "ben", "cat", "dev", "eve"]
OFFERED = ["financial_gain", "inheritance", "exposure", "revenge"]


class MotiveCatalogueTests(unittest.TestCase):
    def test_catalogue_is_versioned_and_wordings_are_unique(self):
        self.assertEqual(mc.CATALOGUE_VERSION, 1)
        seen = {}
        for key, (label, variants) in mc.MOTIVES.items():
            for wording in (label,) + variants:
                form = mc.normalise(wording)
                self.assertEqual(seen.setdefault(form, key), key, wording)

    def test_variants_match_their_motive(self):
        for answer, key in (
            ("Money", "financial_gain"),
            ("  the MONEY!! ", "financial_gain"),
            ("The will", "inheritance"),
            ("to keep a secret", "exposure"),
            ("Revenge for an old wrong", "revenge"),
            ("vengeance", "revenge"),
        ):
            with self.subTest(answer=answer):
                self.assertEqual(mc.match_answer(answer, OFFERED), key)

    def test_matching_is_deterministic(self):
        results = {mc.match_answer("Cover-up", OFFERED) for _ in range(50)}
        self.assertEqual(results, {"exposure"})

    def test_unoffered_or_unknown_answers_do_not_match(self):
        self.assertIsNone(mc.match_answer("jealousy", OFFERED))
        self.assertIsNone(mc.match_answer("he was annoying", OFFERED))
        self.assertIsNone(mc.match_answer("", OFFERED))
        self.assertIsNone(mc.match_answer(None, OFFERED))

    def test_legacy_case_pack_motives_map_to_catalogue(self):
        for legacy, key in mc.LEGACY_MOTIVES.items():
            self.assertIn(key, mc.MOTIVES)
            self.assertEqual(mc.canonical(legacy), key)

    def test_ballot_options_need_three_distinct_known_motives(self):
        for keys in (
            ["financial_gain", "revenge"],
            ["financial_gain", "revenge", "revenge"],
            ["financial_gain", "revenge", "made_up"],
        ):
            with self.subTest(keys=keys):
                with self.assertRaises(mc.MotiveError):
                    mc.ballot_options(keys)
        options = mc.ballot_options(OFFERED)
        self.assertEqual(options[0], {"key": "financial_gain", "label": "Money or financial gain"})


class BallotMotiveTests(unittest.TestCase):
    def box(self):
        return outcomes.BallotBox(GUESTS, OFFERED)

    def test_unmatched_motive_is_rejected_and_not_locked(self):
        box = self.box()
        with self.assertRaises(outcomes.BallotError):
            box.lock("ana", "ben", "jealousy")
        self.assertFalse(box.has_voted("ana"))
        box.lock("ana", "ben", "greed")
        self.assertTrue(box.has_voted("ana"))

    def test_ballot_stores_key_and_original_answer(self):
        box = self.box()
        box.lock("ana", "ben", "the will")
        ballot = box.unseal()["ana"]
        self.assertEqual((ballot["motive"], ballot["answer"]), ("inheritance", "the will"))

    def test_different_wordings_of_true_motive_all_count(self):
        box = self.box()
        box.lock("ana", "ben", "money")
        box.lock("cat", "ben", "Greed")
        box.lock("dev", "ben", "financial_gain")
        result = outcomes.collective_outcome(box.unseal(), "ben", "financial_gain")
        self.assertEqual((result["result"], result["correct"]), ("solved", 3))

    def test_true_motive_must_be_in_catalogue(self):
        with self.assertRaises(ValueError):
            outcomes.collective_outcome({}, "ben", "something else")

    def test_bad_option_list_cannot_open_a_ballot(self):
        with self.assertRaises(outcomes.BallotError):
            outcomes.BallotBox(GUESTS, ["revenge"])
