"""Perk and counter effects follow the Game Bible 11.3 table."""

import unittest

from lockin import evidence, perks
from lockin.perk_actions import PerkActionService


def ledger():
    ev = evidence.EvidenceLedger(archivist="arch")
    for evidence_id in ("clue", "second", "wide", "narrow", "object", "secret", "murder"):
        ev.add(evidence_id, "arch", evidence_id.title(), f"{evidence_id} content",
               "Prepared by the House", visibility="private")
    return ev


ROUTES = {
    "r-info": dict(perk="information", evidence_id="clue", second_source="second"),
    "r-wide": dict(perk="influence", evidence_id="wide", narrower=["r-narrow"], duration_days=2),
    "r-narrow": dict(perk="influence", evidence_id="narrow"),
    "r-find": dict(perk="discovery", evidence_id="object", eligible=["ana"]),
}
DISCLOSURES = {
    "d-ben": dict(subject="ben", evidence_id="secret", release_day=3),
    "d-murder": dict(subject="ben", evidence_id="murder", release_day=3, essential=True),
}


class PerkActionTests(unittest.TestCase):
    def setUp(self):
        self.perks = perks.PerkLedger()
        self.ev = ledger()
        self.service = PerkActionService(self.perks, self.ev, ROUTES, DISCLOSURES)

    def clues(self, day):
        return [r["evidence_id"] for r in self.service.due_releases(day) if "evidence_id" in r]

    def released(self, day):
        return [r["disclosure_id"] for r in self.service.due_releases(day) if "disclosure_id" in r]

    def visible(self, who, evidence_id):
        return evidence_id in {item["id"] for item in self.ev.visible_evidence(who)}

    # Information / Challenge
    def test_information_gives_prepared_clue(self):
        self.perks.grant("ana", "information")
        self.service.receive_clue("ana", "r-info", day=2)
        self.assertTrue(self.visible("ana", "clue"))
        self.assertFalse(self.visible("ben", "clue"))
        self.assertNotIn("ana", self.perks.held)

    def test_challenge_requests_second_source_without_removing_clue(self):
        self.perks.grant("ana", "information")
        self.service.receive_clue("ana", "r-info", day=2)
        effect_id = self.perks.active[0]["id"]
        self.perks.grant("ben", "challenge")
        self.service.request_second_source("ben", effect_id, day=2)
        self.assertTrue(self.visible("ana", "clue"))
        self.assertTrue(self.visible("ana", "second"))
        self.assertTrue(self.visible("ben", "second"))
        self.assertEqual(self.ev.evidence["clue"]["content"], "clue content")
        self.assertIn("second_source_requested",
                      [p["event"] for p in self.ev.evidence["clue"]["provenance"]])

    # Influence / Deflect
    def test_influence_releases_investigation_when_due_only_once(self):
        self.perks.grant("ana", "influence")
        release = self.service.request_investigation("ana", "r-wide", day=2)
        self.assertEqual(release["release_day"], 4)
        self.assertEqual(self.clues(3), [])
        self.assertEqual(self.clues(4), ["wide"])
        self.assertEqual(self.clues(4), [])
        self.assertTrue(self.visible("ana", "wide"))

    def test_deflect_narrows_to_prepared_route_only(self):
        self.perks.grant("ana", "influence")
        self.service.request_investigation("ana", "r-wide", day=2)
        effect_id = self.perks.active[0]["id"]
        self.perks.grant("ben", "deflect")
        with self.assertRaises(perks.PerkError):
            self.service.narrow_investigation("ben", effect_id, "r-info", day=2)
        self.assertEqual(self.perks.held["ben"], "deflect")
        release = self.service.narrow_investigation("ben", effect_id, "r-narrow", day=2)
        self.assertEqual(release["evidence_id"], "narrow")
        self.assertEqual(release["history"][0]["from_route"], "r-wide")
        self.service.due_releases(4)
        self.assertTrue(self.visible("ana", "narrow"))
        self.assertFalse(self.visible("ana", "wide"))

    # Discovery / Conceal
    def test_discovery_unlocks_at_next_opening_and_conceal_delays_it(self):
        self.perks.grant("ana", "discovery")
        self.service.unlock_discovery("ana", "r-find", day=2)
        effect_id = self.perks.active[0]["id"]
        self.perks.grant("ben", "conceal")
        release = self.service.conceal_discovery("ben", effect_id, day=2, delay_days=2)
        self.assertEqual(release["release_day"], 5)
        self.service.due_releases(3)
        self.assertFalse(self.visible("ana", "object"))
        self.service.due_releases(5)
        self.assertTrue(self.visible("ana", "object"))

    def test_discovery_route_respects_eligibility(self):
        self.perks.grant("ben", "discovery")
        with self.assertRaises(perks.PerkError):
            self.service.unlock_discovery("ben", "r-find", day=2)
        self.assertEqual(self.perks.held["ben"], "discovery")

    def test_concealed_discovery_still_arrives_at_game_end(self):
        self.perks.grant("ana", "discovery")
        self.service.unlock_discovery("ana", "r-find", day=4)
        effect_id = self.perks.active[0]["id"]
        self.perks.grant("ben", "conceal")
        self.service.conceal_discovery("ben", effect_id, day=4, delay_days=5)
        self.service.expire(5, game_over=True)
        self.assertTrue(self.visible("ana", "object"))

    # Protection / Expose
    def test_protection_shields_own_disclosure_and_expose_restores_timing(self):
        self.perks.grant("ana", "protection")
        with self.assertRaises(perks.PerkError):
            self.service.shield("ana", "d-ben", day=2)
        self.perks.held.pop("ana")
        self.perks.grant("ben", "protection")
        disclosure = self.service.shield("ben", "d-ben", day=2, duration_days=3)
        self.assertEqual(disclosure["release_day"], 5)
        self.assertNotIn("d-ben", self.released(3))
        self.perks.grant("cat", "expose")
        self.service.expose("cat", disclosure["shield"] or self.perks.active[0]["id"], day=3)
        self.assertEqual(disclosure["release_day"], 3)
        self.assertEqual(self.released(3), ["d-ben"])
        self.assertTrue(self.visible("eve", "secret"))

    def test_essential_murder_fact_cannot_be_shielded(self):
        self.perks.grant("ben", "protection")
        with self.assertRaises(perks.PerkError):
            self.service.shield("ben", "d-murder", day=2)
        self.assertEqual(self.perks.held["ben"], "protection")

    def test_counters_cannot_be_countered_and_wrong_counter_is_refused(self):
        self.perks.grant("ana", "protection")
        self.perks.held.pop("ana")
        self.perks.grant("ben", "protection")
        disclosure = self.service.shield("ben", "d-ben", day=2)
        self.perks.grant("cat", "challenge")
        with self.assertRaises(perks.PerkError):
            self.service.request_second_source("cat", disclosure["shield"], day=2)
        self.assertEqual(self.perks.held["cat"], "challenge")

    def test_routes_must_point_at_prepared_evidence(self):
        with self.assertRaises(perks.PerkError):
            PerkActionService(self.perks, self.ev,
                              {"bad": dict(perk="information", evidence_id="missing")})
        with self.assertRaises(perks.PerkError):
            PerkActionService(self.perks, self.ev,
                              {"bad": dict(perk="protection", evidence_id="clue")})


class PerkFailureRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.perks = perks.PerkLedger()
        self.ev = ledger()
        self.service = PerkActionService(self.perks, self.ev, ROUTES, DISCLOSURES)

    def test_failed_clue_delivery_gives_the_perk_back(self):
        self.perks.grant("ana", "information")
        self.ev.release_to("clue", "ben", 1, "setup")
        self.ev.conceal_discovery(self.ev.discoveries[0]["id"], "ben", 1, duration_days=3)
        with self.assertRaises(perks.PerkError):
            self.service.receive_clue("ana", "r-info", day=2)
        self.assertEqual(self.perks.held["ana"], "information")
        self.assertEqual((self.perks.used, self.perks.active), ([], []))
        self.assertNotIn("ana", self.ev.evidence["clue"]["recipients"])

    def test_failed_release_stays_queued_and_retries(self):
        self.perks.grant("ana", "discovery")
        release = self.service.unlock_discovery("ana", "r-find", day=2)
        self.ev.release_to("object", "ben", 2, "setup")
        self.ev.conceal_discovery(self.ev.discoveries[-1]["id"], "ben", 2, duration_days=2)
        self.service.due_releases(3)
        self.assertFalse(release["released"])
        self.assertIn("last_error", release)
        self.service.due_releases(4)
        self.assertTrue(release["released"])
