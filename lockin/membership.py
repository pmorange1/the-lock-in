
"""Server-side game membership checks shared by every v2 store.

Every read and write names the authenticated account and the game. Nothing a
client sends (role, membership, character) is trusted: membership comes only
from the game's saved assignments. Any failure for a non-member looks the same
as a missing game, so errors never reveal whether a private record exists.

Member status (assignment "status", default "active"):
    active     read and write
    paused     read only (Game Bible 14: pause stops interaction)
    withdrawn  read only (Game Bible 9: the character is non-interactive)
    removed    no access
Game lifecycle (manifest "lifecycle", default "active"):
    active     normal play
    paused     read only for everyone
    closed     read only; the interactive game has ended
    void       read only
"""

from dataclasses import dataclass

from game_store import read_game_json

MEMBER_STATUSES = {"active", "paused", "withdrawn", "removed"}
GAME_LIFECYCLES = {"active", "paused", "closed", "void"}
READABLE = {"active", "paused", "withdrawn"}


class NotFound(LookupError):
    """Uniform answer for missing games, non-members and hidden records."""

    def __init__(self, message="Not found."):
        super().__init__(message)


class NotAllowed(PermissionError):
    """The member is known but may not do this now."""


@dataclass(frozen=True)
class Member:
    game_id: str
    account_id: str
    kind: str
    status: str
    lifecycle: str

    @property
    def is_archivist(self):
        return self.kind == "archivist"


def _manifest(game_id):
    try:
        manifest = read_game_json(game_id, "game_manifest.json")
    except ValueError:
        raise NotFound()
    if not isinstance(manifest, dict) or manifest.get("game_id") != str(game_id):
        raise NotFound()
    lifecycle = manifest.get("lifecycle", "active")
    if lifecycle not in GAME_LIFECYCLES:
        raise NotFound()
    return lifecycle


def _assignments(game_id):
    assignments = read_game_json(game_id, "player_assignments.json")
    if not isinstance(assignments, list):
        raise NotFound()
    return [item for item in assignments if isinstance(item, dict)]


def guest_accounts(game_id):
    """All guest accounts in the game, whatever their status."""
    _manifest(game_id)
    return {
        str(item.get("account_id")).strip()
        for item in _assignments(game_id)
        if not item.get("is_archivist") and str(item.get("account_id") or "").strip()
    }


def member(game_id, account_id):
    """Return the caller's membership or raise NotFound."""
    account_id = str(account_id or "").strip()
    if not account_id:
        raise NotFound()
    lifecycle = _manifest(game_id)
    matches = [
        item for item in _assignments(game_id)
        if str(item.get("account_id") or "").strip() == account_id
    ]
    if len(matches) != 1:
        raise NotFound()
    status = matches[0].get("status", "active")
    if status not in MEMBER_STATUSES or status == "removed":
        raise NotFound()
    kind = "archivist" if matches[0].get("is_archivist") else "guest"
    return Member(str(game_id), account_id, kind, status, lifecycle)


def reader(game_id, account_id):
    found = member(game_id, account_id)
    if found.status not in READABLE:
        raise NotFound()
    return found


def guest_writer(game_id, account_id):
    """An active guest in an active game."""
    found = member(game_id, account_id)
    if found.is_archivist:
        raise NotFound()
    if found.status != "active":
        raise NotAllowed("You can't take part in the game right now.")
    if found.lifecycle != "active":
        raise NotAllowed("The House is not open for this right now.")
    return found


def archivist(game_id, account_id, allowed_lifecycles=("active",)):
    """The Archivist; actions run only in the listed game lifecycles."""
    found = member(game_id, account_id)
    if not found.is_archivist:
        raise NotFound()
    if found.lifecycle not in allowed_lifecycles:
        raise NotAllowed("This can't be done while the game is " + found.lifecycle + ".")
    return found
