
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
        self.concealments = []
        self._next_concealment_id = 1
        self._next_discovery_id = 1
        self._next_challenge_id = 1

    @staticmethod
    def _valid_person(person):
        return isinstance(person, str) and bool(person.strip())

    @classmethod
    def _valid_people(cls, people):
        return all(cls._valid_person(person) for person in people)

    def _can_access_evidence(self, evidence_id, viewer, day=None):
        item = self.evidence.get(evidence_id)
        if item is None:
            return False

        if not self.access.can_view_consequence(
            viewer,
            item["visibility"],
            participants=item["recipients"],
        ):
            return False

        concealed_discoveries = [
            discovery
            for discovery in self.discoveries
            if discovery["evidence_id"] == evidence_id
            and any(
                concealment["discovery_id"] == discovery["id"]
                and concealment["status"] == "active"
                and (
                    day is None
                    or day < concealment["until_day"]
                )
                for concealment in self.concealments
            )
        ]

        # A concealment delays a discovery record; it never hides an original
        # House artefact, so every other discovery route stays open (Bible 7).
        if (
            concealed_discoveries
            and not item["house_original"]
            and not self.access.is_archivist(viewer)
        ):
            if not any(
                viewer in discovery["recipients"]
                for discovery in concealed_discoveries
            ):
                return False

        return True
        
    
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
            raise EvidenceError("Evidence recipients must be valid.")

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

    def release_to(self, evidence_id, recipient, day, via):
        """Give one more guest access through a prepared House route.

        The original content never changes; only the distribution and its
        provenance grow. Returns the recipient's discovery record.
        """
        item = self.evidence.get(evidence_id)
        if item is None:
            raise EvidenceError("Unknown evidence item.")

        if not self._valid_person(recipient):
            raise EvidenceError("A valid recipient is required.")

        if not isinstance(via, str) or not via.strip():
            raise EvidenceError("A release must name its prepared route.")

        recipients = set(item["recipients"])
        provenance = list(item["provenance"])

        if item["visibility"] != "house":
            item["recipients"].add(recipient)

        item["provenance"].append(
            {"event": "released", "to": recipient, "via": via, "day": day}
        )

        try:
            return self.discover(evidence_id, recipient, day)
        except EvidenceError:
            item["recipients"], item["provenance"] = recipients, provenance
            raise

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

        if not self._can_access_evidence(
            evidence_id,
            discoverer,
            day=day,
        ):
            raise EvidenceError("You cannot access this evidence.")
        if visibility not in VISIBILITY:
            raise EvidenceError("Unknown discovery visibility.")

        try:
            people = set(recipients) | {discoverer}
        except TypeError as exc:
            raise EvidenceError("Invalid discovery recipients.") from exc

        if not self._valid_people(people):
            raise EvidenceError("Discovery recipients must be valid players.")

        self._validate_sharing_scope(
            self.evidence[evidence_id],
            visibility,
            people,
        )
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
            {
                "event": "discovered",
                "discovery_id": discovery["id"],
                "by": discoverer,
                "day": day,
            }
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
        day=None,
    ):
        if evidence_id not in self.evidence:
            raise EvidenceError("Unknown evidence item.")

        if not self._valid_person(challenger):
            raise EvidenceError("A valid challenger is required.")

        if not self._can_access_evidence(
            evidence_id,
            challenger,
            day=day,
        ):
            raise EvidenceError("You cannot access this evidence.")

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

    
    def conceal_discovery(
        self,
        discovery_id,
        concealer,
        day,
        duration_days=1,
    ):
        discovery = next(
            (
                item for item in self.discoveries
                if item["id"] == discovery_id
            ),
            None,
        )

        if discovery is None:
            raise EvidenceError("Unknown discovery.")

        if not self._valid_person(concealer):
            raise EvidenceError("A valid concealer is required.")

        if discovery["discoverer"] != concealer:
            raise EvidenceError("Only the discoverer can conceal this record.")

        if (
            not isinstance(day, int)
            or isinstance(day, bool)
            or not 1 <= day <= 5
        ):
            raise EvidenceError("A valid game day from 1 to 5 is required.")

        if (
            not isinstance(duration_days, int)
            or isinstance(duration_days, bool)
            or not 1 <= duration_days <= 5
        ):
            raise EvidenceError("Duration must be between 1 and 5 days.")

        if any(
            item["discovery_id"] == discovery_id
            and item["status"] == "active"
            and item["until_day"] > day
            for item in self.concealments
        ):
            raise EvidenceError("This discovery is already concealed.")

        concealment = {
            "id": self._next_concealment_id,
            "discovery_id": discovery_id,
            "concealer": concealer,
            "day": day,
            "until_day": min(day + duration_days, 6),
            "status": "active",
        }

        self._next_concealment_id += 1
        self.concealments.append(concealment)
        return concealment

    def end_concealment(self, concealment_id, by, reason="countered"):
        concealment = next(
            (
                item for item in self.concealments
                if item["id"] == concealment_id
            ),
            None,
        )

        if concealment is None or concealment["status"] != "active":
            raise EvidenceError("No active concealment exists.")

        if reason not in {"countered", "expired"}:
            raise EvidenceError("Invalid concealment end reason.")

        if not self._valid_person(by):
            raise EvidenceError("A valid actor is required.")

        if reason == "countered" and by != concealment["concealer"]:
            raise EvidenceError(
                "Only the discoverer can end this concealment."
            )

        if reason == "expired" and by != "system":
            raise EvidenceError(
                "Only the system can expire concealment."
            )

        concealment["status"] = reason
        concealment["ended_by"] = by
        return concealment

    def expire_concealments(self, day):
        if (
            not isinstance(day, int)
            or isinstance(day, bool)
            or not 1 <= day <= 5
        ):
            raise EvidenceError("A valid game day from 1 to 5 is required.")

        for concealment in self.concealments:
            if (
                concealment["status"] == "active"
                and concealment["until_day"] <= day
            ):
                concealment["status"] = "expired"
                concealment["ended_by"] = "system"

    def visible_discoveries(
        self,
        viewer,
        house_record_only=False,
        day=None,
    ):
        visible = []

        for discovery in self.discoveries:
            if not self.access.can_view_consequence(
                viewer,
                discovery["visibility"],
                participants=discovery["recipients"],
                house_record_only=house_record_only,
            ):
                continue

            active_concealment = any(
                item["discovery_id"] == discovery["id"]
                and item["status"] == "active"
                and (day is None or day < item["until_day"])
                for item in self.concealments
            )

            if active_concealment:
                if house_record_only:
                    continue

                if (
                    viewer not in discovery["recipients"]
                    and not self.access.is_archivist(viewer)
                ):
                    continue

            visible.append(discovery)

        return visible


    def visible_evidence(
        self,
        viewer,
        house_record_only=False,
        day=None,
    ):
        visible = []

        visible_discovery_records = self.visible_discoveries(
            viewer,
            house_record_only=house_record_only,
            day=day,
        )

        visible_discovery_ids = {
            discovery["id"]
            for discovery in visible_discovery_records
        }

        # Compatibility for provenance entries created before discovery IDs
        # were included in them.
        visible_discovery_keys = {
            (discovery["discoverer"], discovery["day"])
            for discovery in visible_discovery_records
        }

        for item in self.evidence.values():
            if not self.access.can_view_consequence(
                viewer,
                item["visibility"],
                participants=item["recipients"],
                house_record_only=house_record_only,
            ):
                continue

            related_discoveries = [
                discovery
                for discovery in self.discoveries
                if discovery["evidence_id"] == item["id"]
            ]

            concealed = any(
                concealment["discovery_id"] == discovery["id"]
                and concealment["status"] == "active"
                and (day is None or day < concealment["until_day"])
                for discovery in related_discoveries
                for concealment in self.concealments
            )

            if concealed and not item["house_original"]:
                if house_record_only:
                    continue

                if (
                    not any(
                        viewer in discovery["recipients"]
                        for discovery in related_discoveries
                        if any(
                            concealment["discovery_id"] == discovery["id"]
                            and concealment["status"] == "active"
                            and (day is None or day < concealment["until_day"])
                            for concealment in self.concealments
                        )
                    )
                    and not self.access.is_archivist(viewer)
                ):
                    continue

            # Return a filtered copy. Never modify the original record:
            # the complete provenance remains available to the Archivist
            # and the post-game Archive.
            visible_item = dict(item)
            visible_item["provenance"] = [
                entry
                for entry in item.get("provenance", [])
                if entry.get("event") != "discovered"
                or (
                    entry.get("discovery_id") in visible_discovery_ids
                    if "discovery_id" in entry
                    else (
                        entry.get("by"),
                        entry.get("day"),
                    ) in visible_discovery_keys
                )
            ]

            visible.append(visible_item)

        return visible


    def visible_challenges(
        self,
        viewer,
        house_record_only=False,
        day=None,
    ):
        visible = []

        for challenge in self.challenges:
            if not self.access.can_view_consequence(
                viewer,
                challenge["visibility"],
                participants=challenge["recipients"],
                house_record_only=house_record_only,
            ):
                continue

            related_discoveries = [
                discovery
                for discovery in self.discoveries
                if discovery["evidence_id"] == challenge["evidence_id"]
            ]

            concealed_discoveries = [
                discovery
                for discovery in related_discoveries
                if any(
                    concealment["discovery_id"] == discovery["id"]
                    and concealment["status"] == "active"
                    and (
                        day is None
                        or day < concealment["until_day"]
                    )
                    for concealment in self.concealments
                )
            ]

            if concealed_discoveries:
                if house_record_only:
                    continue

                if (
                    not any(
                        discovery["discoverer"] == viewer
                        for discovery in concealed_discoveries
                    )
                    and not self.access.is_archivist(viewer)
                ):
                    continue

            visible.append(challenge)

        return visible
