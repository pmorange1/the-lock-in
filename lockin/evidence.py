
"""Evidence and discovery records for The Lock-In v2.

Evidence originals are preserved. Discoveries record who found an item and
when. Challenges record player claims; they never alter the underlying truth.
"""

from .access import AccessPolicy

VISIBILITY = {"private", "participants", "house"}

CHALLENGE_TYPES = {
    "authenticity",
    "context",
    "contradiction",
    "unreliable_account",
    "unsupported_interpretation",
}


class EvidenceError(ValueError):
    pass


class EvidenceLedger:
    def __init__(self, archivist=None):
        self.access = AccessPolicy(archivist)
        self.evidence = {}
        self.discoveries = []
        self.challenges = []
        self._next_discovery_id = 1
        self._next_challenge_id = 1

    @staticmethod
    def _valid_person(person):
        return isinstance(person, str) and bool(person.strip())

    @classmethod
    def _valid_people(cls, people):
        return all(cls._valid_person(person) for person in people)

    def _can_access_evidence(self, evidence_id, viewer):
        item = self.evidence.get(evidence_id)
        if item is None:
            return False

        return self.access.can_view_consequence(
            viewer,
            item["visibility"],
            participants=item["recipients"],
        )
        
    
    def _validate_sharing_scope(self, item, visibility, people):
        levels = {
            "private": 0,
            "participants": 1,
            "house": 2,
        }

        if levels[visibility] > levels[item["visibility"]]:
            raise EvidenceError(
                "A record cannot be shared more widely than its evidence."
            )

        if item["visibility"] != "house":
            authorised = set(item["recipients"])

            if self.access.archivist_id is not None:
                authorised.add(self.access.archivist_id)

            if not people.issubset(authorised):
                raise EvidenceError(
                    "A record cannot include unauthorised recipients."
                )


    def add(
        self,
        evidence_id,
        creator,
        title,
        content,
        source,
        visibility="private",
        recipients=(),
        house_original=False,
        day=None,
    ):
        if not self._valid_person(creator):
            raise EvidenceError("Evidence needs a valid creator.")

        if not isinstance(evidence_id, str) or not evidence_id.strip():
            raise EvidenceError("Evidence needs a unique ID.")

        if evidence_id in self.evidence:
            raise EvidenceError("Evidence ID already exists.")

        if visibility not in VISIBILITY:
            raise EvidenceError("Unknown evidence visibility.")

        if not all(
            isinstance(value, str) and value.strip()
            for value in (title, content, source)
        ):
            raise EvidenceError("Title, content and source are required.")

        try:
            people = set(recipients) | {creator}
        except TypeError as exc:
            raise EvidenceError("Invalid evidence recipients.") from exc

        if not self._valid_people(people):
            raise EvidenceError("Evidence recipients must be valid players.")
            
            self._validate_sharing_scope(
                self.evidence[evidence_id],
                visibility,
                people,
            )

        if house_original and visibility != "house":
            raise EvidenceError("House originals must have House visibility.")

        self.evidence[evidence_id] = {
            "id": evidence_id,
            "creator": creator,
            "title": title,
            "content": content,
            "source": source,
            "visibility": visibility,
            "recipients": people,
            "house_original": bool(house_original),
            "day": day,
            "provenance": [
                {"event": "created", "by": creator, "day": day}
            ],
        }

        return self.evidence[evidence_id]

    def discover(
        self,
        evidence_id,
        discoverer,
        day,
        visibility="private",
        recipients=(),
    ):
        if evidence_id not in self.evidence:
            raise EvidenceError("Unknown evidence item.")

        if not self._valid_person(discoverer):
            raise EvidenceError("A valid discoverer is required.")

        if not self._can_access_evidence(evidence_id, discoverer):
            raise EvidenceError("Discoverer cannot access this evidence.")

        if visibility not in VISIBILITY:
            raise EvidenceError("Unknown discovery visibility.")

        try:
            people = set(recipients) | {discoverer}
        except TypeError as exc:
            raise EvidenceError("Invalid discovery recipients.") from exc

        if not self._valid_people(people):
            raise EvidenceError("Discovery recipients must be valid players.")

        discovery = {
            "id": self._next_discovery_id,
            "evidence_id": evidence_id,
            "discoverer": discoverer,
            "day": day,
            "visibility": visibility,
            "recipients": people,
        }

        self._next_discovery_id += 1
        self.discoveries.append(discovery)

        self.evidence[evidence_id]["provenance"].append(
            {"event": "discovered", "by": discoverer, "day": day}
        )

        return discovery

    def challenge(
        self,
        evidence_id,
        challenger,
        challenge_type,
        claim,
        visibility="private",
        recipients=(),
    ):
        if evidence_id not in self.evidence:
            raise EvidenceError("Unknown evidence item.")

        if not self._valid_person(challenger):
            raise EvidenceError("A valid challenger is required.")

        if not self._can_access_evidence(evidence_id, challenger):
            raise EvidenceError("Challenger cannot access this evidence.")

        if challenge_type not in CHALLENGE_TYPES:
            raise EvidenceError("Unknown challenge type.")

        if not isinstance(claim, str) or not claim.strip():
            raise EvidenceError("A challenge needs an explanation.")

        if visibility not in VISIBILITY:
            raise EvidenceError("Unknown challenge visibility.")

        try:
            people = set(recipients) | {challenger}
        except TypeError as exc:
            raise EvidenceError("Invalid challenge recipients.") from exc

        if not self._valid_people(people):
            raise EvidenceError("Challenge recipients must be valid players.")
            
            self._validate_sharing_scope(
                self.evidence[evidence_id],
                visibility,  
                people,
            )

        challenge = {
            "id": self._next_challenge_id,
            "evidence_id": evidence_id,
            "challenger": challenger,
            "type": challenge_type,
            "claim": claim,
            "visibility": visibility,
            "recipients": people,
            "status": "unresolved",
        }

        self._next_challenge_id += 1
        self.challenges.append(challenge)
        return challenge

    def visible_evidence(self, viewer, house_record_only=False):
        return [
            item
            for item in self.evidence.values()
            if self.access.can_view_consequence(
                viewer,
                item["visibility"],
                participants=item["recipients"],
                house_record_only=house_record_only,
            )
        ]

    def visible_discoveries(self, viewer, house_record_only=False):
        return [
            discovery
            for discovery in self.discoveries
            if self.access.can_view_consequence(
                viewer,
                discovery["visibility"],
                participants=discovery["recipients"],
                house_record_only=house_record_only,
            )
        ]

    def visible_challenges(self, viewer, house_record_only=False):
        return [
            challenge
            for challenge in self.challenges
            if self.access.can_view_consequence(
                viewer,
                challenge["visibility"],
                participants=challenge["recipients"],
                house_record_only=house_record_only,
            )
        ]
