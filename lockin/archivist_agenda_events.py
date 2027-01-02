"""Trusted, game-scoped events for Archivist agenda objectives.
This ledger records metadata references only. It never stores message content,
private conversations, or the terms of a guest commitment.
"""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import UUID, uuid4
class ArchivistAgendaEventError(ValueError):
    """Raised when an Archivist agenda event is invalid."""
OPPORTUNITY_TYPES = {
    "timely_intervention",
    "fair_access_restoration",
}
def _required_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ArchivistAgendaEventError(
            f"{field} must be a non-empty string."
        )
    return value.strip()
def _timestamp(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ArchivistAgendaEventError(
            f"{field} must be an ISO 8601 timestamp."
        )
    try:
        parsed = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ArchivistAgendaEventError(
            f"{field} must be a valid ISO 8601 timestamp."
        ) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ArchivistAgendaEventError(
            f"{field} must include a timezone."
        )
    return parsed.astimezone(timezone.utc)
class ArchivistAgendaEventLedger:
    """Validate and record the four measurable Archivist agenda events."""
    def __init__(self, game_id, archivist_id, guest_ids):
        try:
            self.game_id = str(UUID(str(game_id)))
        except (TypeError, ValueError, AttributeError) as exc:
            raise ArchivistAgendaEventError(
                "A valid game UUID is required."
            ) from exc
        self.archivist_id = _required_text(
            archivist_id,
            "archivist_id",
        )
        if not isinstance(guest_ids, (list, tuple, set)):
            raise ArchivistAgendaEventError(
                "guest_ids must be a list of assigned guests."
            )
        guests = [
            _required_text(item, "guest_id")
            for item in guest_ids
        ]
        if not guests or len(set(guests)) != len(guests):
            raise ArchivistAgendaEventError(
                "At least one distinct guest is required."
            )
        if self.archivist_id in guests:
            raise ArchivistAgendaEventError(
                "The Archivist cannot also be registered as a guest."
            )
        self.guest_ids = frozenset(guests)
        self._opportunities = {}
        self._accepted_obligations = {}
        self._secured_obligations = set()
        self._commitment_ids = set()
        self._events = {}
        self._sources = set()
    def _guest(self, guest_id):
        guest_id = _required_text(guest_id, "guest_id")
        if guest_id not in self.guest_ids:
            raise ArchivistAgendaEventError(
                "The guest is not assigned to this game."
            )
        return guest_id
    def _source(self, source_type, source_id):
        source_type = _required_text(source_type, "source_type")
        source_id = _required_text(source_id, "source_id")
        source = (source_type, source_id)
        if source in self._sources:
            raise ArchivistAgendaEventError(
                "This source record has already been registered."
            )
        return source_type, source_id, source
    def _record(self, event_type, source_type, source_id, metadata):
        source_type, source_id, source = self._source(
            source_type,
            source_id,
        )
        event = {
            "event_id": str(uuid4()),
            "game_id": self.game_id,
            "actor_id": self.archivist_id,
            "event_type": event_type,
            "source_type": source_type,
            "source_id": source_id,
            "occurred_at": metadata.pop("occurred_at"),
            "metadata": deepcopy(metadata),
        }
        self._sources.add(source)
        self._events[event["event_id"]] = event
        return deepcopy(event)
    def register_opportunity(
        self,
        opportunity_id,
        opportunity_type,
        available_at,
        deadline_at,
        restriction_id=None,
    ):
        """Register a pre-existing, server-defined scoring opportunity."""
        opportunity_id = _required_text(
            opportunity_id,
            "opportunity_id",
        )
        if opportunity_id in self._opportunities:
            raise ArchivistAgendaEventError(
                "This opportunity is already registered."
            )
        if opportunity_type not in OPPORTUNITY_TYPES:
            raise ArchivistAgendaEventError(
                "Unknown Archivist opportunity type."
            )
        available = _timestamp(available_at, "available_at")
        deadline = _timestamp(deadline_at, "deadline_at")
        if deadline < available:
            raise ArchivistAgendaEventError(
                "An opportunity deadline cannot precede availability."
            )
        if opportunity_type == "fair_access_restoration":
            restriction_id = _required_text(
                restriction_id,
                "restriction_id",
            )
        elif restriction_id is not None:
            raise ArchivistAgendaEventError(
                "A timely intervention cannot include a restriction_id."
            )
        self._opportunities[opportunity_id] = {
            "opportunity_id": opportunity_id,
            "opportunity_type": opportunity_type,
            "available_at": available,
            "deadline_at": deadline,
            "restriction_id": restriction_id,
            "resolved": False,
        }
        return deepcopy(self._opportunities[opportunity_id])
    def record_opportunity_resolved(
        self,
        opportunity_id,
        resolved_at,
        source_type,
        source_id,
        restriction_id=None,
    ):
        """Record a timely intervention or restoration of fair access."""
        opportunity_id = _required_text(
            opportunity_id,
            "opportunity_id",
        )
        opportunity = self._opportunities.get(opportunity_id)
        if opportunity is None:
            raise ArchivistAgendaEventError(
                "The opportunity was not registered in advance."
            )
        if opportunity["resolved"]:
            raise ArchivistAgendaEventError(
                "This opportunity has already been resolved."
            )
        resolved = _timestamp(resolved_at, "resolved_at")
        if not (
            opportunity["available_at"]
            <= resolved
            <= opportunity["deadline_at"]
        ):
            raise ArchivistAgendaEventError(
                "The opportunity was not resolved within its response window."
            )
        if opportunity["opportunity_type"] == "fair_access_restoration":
            restriction_id = _required_text(
                restriction_id,
                "restriction_id",
            )
            if restriction_id != opportunity["restriction_id"]:
                raise ArchivistAgendaEventError(
                    "The restored restriction does not match the registered one."
                )
        elif restriction_id is not None:
            raise ArchivistAgendaEventError(
                "This opportunity does not permit a restriction_id."
            )
        event = self._record(
            event_type=opportunity["opportunity_type"],
            source_type=source_type,
            source_id=source_id,
            metadata={
                "occurred_at": (
                    resolved.isoformat().replace("+00:00", "Z")
                ),
                "opportunity_id": opportunity_id,
                **(
                    {"restriction_id": restriction_id}
                    if restriction_id is not None
                    else {}
                ),
            },
        )
        opportunity["resolved"] = True
        return event
    def record_obligation_accepted(
        self,
        obligation_id,
        guest_id,
        accepted_at,
        source_type,
        source_id,
    ):
        """Record a guest's voluntary acceptance of a formal Archivist offer."""
        obligation_id = _required_text(
            obligation_id,
            "obligation_id",
        )
        guest_id = self._guest(guest_id)
        if obligation_id in self._accepted_obligations:
            raise ArchivistAgendaEventError(
                "This obligation has already been registered."
            )
        accepted = _timestamp(accepted_at, "accepted_at")
        event = self._record(
            event_type="archivist_obligation_accepted",
            source_type=source_type,
            source_id=source_id,
            metadata={
                "occurred_at": (
                    accepted.isoformat().replace("+00:00", "Z")
                ),
                "obligation_id": obligation_id,
                "guest_id": guest_id,
                "voluntary": True,
            },
        )
        self._accepted_obligations[obligation_id] = {
            "guest_id": guest_id,
            "accepted_at": accepted,
        }
        return event
    def record_commitment_secured(
        self,
        commitment_id,
        obligation_id,
        guest_id,
        committed_at,
        source_type,
        source_id,
    ):
        """Record a later voluntary gameplay commitment linked to an offer."""
        commitment_id = _required_text(
            commitment_id,
            "commitment_id",
        )
        obligation_id = _required_text(
            obligation_id,
            "obligation_id",
        )
        guest_id = self._guest(guest_id)
        accepted = self._accepted_obligations.get(obligation_id)
        if accepted is None:
            raise ArchivistAgendaEventError(
                "The commitment must reference an accepted obligation."
            )
        if obligation_id in self._secured_obligations:
            raise ArchivistAgendaEventError(
                "This obligation has already secured a commitment."
            )
        if commitment_id in self._commitment_ids:
            raise ArchivistAgendaEventError(
                "This commitment has already been registered."
            )
        if accepted["guest_id"] != guest_id:
            raise ArchivistAgendaEventError(
                "The commitment must be made by the guest who accepted the offer."
            )
        committed = _timestamp(committed_at, "committed_at")
        if committed <= accepted["accepted_at"]:
            raise ArchivistAgendaEventError(
                "The gameplay commitment must occur after acceptance."
            )
        event = self._record(
            event_type="archivist_commitment_secured",
            source_type=source_type,
            source_id=source_id,
            metadata={
                "occurred_at": (
                    committed.isoformat().replace("+00:00", "Z")
                ),
                "commitment_id": commitment_id,
                "obligation_id": obligation_id,
                "guest_id": guest_id,
                "voluntary": True,
            },
        )
        self._secured_obligations.add(obligation_id)
        self._commitment_ids.add(commitment_id)
        return event
    def get(self, event_id):
        event = self._events.get(event_id)
        if event is None:
            return None
        return deepcopy(event)
    def all_events(self):
        return deepcopy(list(self._events.values()))
    def has_source(self, source_type, source_id):
        return (source_type, source_id) in self._sources
