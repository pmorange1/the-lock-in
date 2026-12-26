
"""Tests for recognised achievement source events."""

import unittest

from lockin.achievement_events import (
    AchievementEventError,
    EVENT_SCHEMAS,
    PERSONAL_EVENT_RULES,
    validate_personal_event,
    validate_source_event,
)
from lockin.personal_objectives import all_variation_ids


VALID_METADATA = {
    "protection_action": {
        "target_id": "secret-1",
        "route_id": "route-1",
        "action_id": "action-1",
    },
    "disclosure": {
        "fact_id": "fact-1",
        "audience_id": "audience-1",
    },
    "evidence_challenge": {
        "contradiction_id": "contradiction-1",
        "evidence_ids": ["evidence-1", "evidence-2"],
    },
    "obtain_claim": {
        "target_id": "item-1",
        "claim_id": "claim-1",
    },
    "control_transfer": {
        "target_id": "item-1",
        "transfer_id": "transfer-1",
    },
    "proposal": {
        "decision_id": "decision-1",
        "proposal_id": "proposal-1",
    },
    "confrontation": {
        "grievance_id": "grievance-1",
        "target_guest_id": "guest-1",
    },
    "formal_grievance": {
        "grievance_id": "grievance-1",
        "record_id": "record-1",
    },
    "recovery_claim": {
        "grievance_id": "grievance-1",
        "claim_id": "claim-1",
    },
    "redress_claim": {
        "grievance_id": "grievance-1",
        "redress_id": "redress-1",
    },
    "alliance_proposal": {
        "target_guest_id": "guest-1",
        "terms_id": "terms-1",
        "proposal_id": "proposal-1",
    },
    "personal_commitment": {
        "proposal_id": "proposal-1",
        "commitment_id": "commitment-1",
    },
}


class AchievementEventTests(unittest.TestCase):
    def test_all_twenty_one_variations_have_event_rules(self):
        self.assertEqual(
            set(PERSONAL_EVENT_RULES),
            set(all_variation_ids()),
        )

    def test_every_event_schema_accepts_valid_metadata(self):
        self.assertEqual(
            set(EVENT_SCHEMAS),
            set(VALID_METADATA),
        )

        for event_type, metadata in VALID_METADATA.items():
            with self.subTest(event_type=event_type):
                self.assertTrue(
                    validate_source_event(event_type, metadata)
                )

    def test_every_milestone_accepts_its_defined_event_type(self):
        for variation_id, rules in PERSONAL_EVENT_RULES.items():
            for index, permitted in enumerate(rules, start=1):
                event_types = (
                    (permitted,)
                    if isinstance(permitted, str)
                    else permitted
                )

                for event_type in event_types:
                    with self.subTest(
                        variation=variation_id,
                        milestone=index,
                        event=event_type,
                    ):
                        self.assertTrue(
                            validate_personal_event(
                                variation_id,
                                f"milestone_{index}",
                                event_type,
                                VALID_METADATA[event_type],
                            )
                        )

    def test_score_three_accepts_disclosure_or_formal_grievance(self):
        for event_type in ("disclosure", "formal_grievance"):
            with self.subTest(event_type=event_type):
                self.assertTrue(
                    validate_personal_event(
                        "score_3",
                        "milestone_2",
                        event_type,
                        VALID_METADATA[event_type],
                    )
                )

    def test_wrong_event_type_is_rejected(self):
        with self.assertRaises(AchievementEventError):
            validate_personal_event(
                "protect_1",
                "milestone_1",
                "disclosure",
                VALID_METADATA["disclosure"],
            )

    def test_unknown_variation_is_rejected(self):
        with self.assertRaises(AchievementEventError):
            validate_personal_event(
                "unknown_1",
                "milestone_1",
                "disclosure",
                VALID_METADATA["disclosure"],
            )

    def test_unknown_milestone_is_rejected(self):
        with self.assertRaises(AchievementEventError):
            validate_personal_event(
                "protect_1",
                "milestone_3",
                "protection_action",
                VALID_METADATA["protection_action"],
            )

    def test_unknown_event_type_is_rejected(self):
        with self.assertRaises(AchievementEventError):
            validate_source_event("unrecognised", {})

    def test_missing_metadata_is_rejected(self):
        with self.assertRaises(AchievementEventError):
            validate_source_event(
                "disclosure",
                {"fact_id": "fact-1"},
            )

    def test_blank_metadata_is_rejected(self):
        with self.assertRaises(AchievementEventError):
            validate_source_event(
                "disclosure",
                {
                    "fact_id": " ",
                    "audience_id": "audience-1",
                },
            )

    def test_non_dictionary_metadata_is_rejected(self):
        with self.assertRaises(AchievementEventError):
            validate_source_event("disclosure", [])

    def test_evidence_challenge_requires_two_distinct_evidence_ids(self):
        invalid_values = (
            [],
            ["evidence-1"],
            ["evidence-1", "evidence-1"],
            ["evidence-1", ""],
            ["evidence-1", 123],
        )

        for evidence_ids in invalid_values:
            with self.subTest(evidence_ids=evidence_ids):
                with self.assertRaises(AchievementEventError):
                    validate_source_event(
                        "evidence_challenge",
                        {
                            "contradiction_id": "contradiction-1",
                            "evidence_ids": evidence_ids,
                        },
                    )


if __name__ == "__main__":
    unittest.main()
