
"""Persistent private correspondence for one game (Game Bible 10.4, 13).

Every call names the signed-in account; membership comes from the game's
assignments, never the client. Only guests use player correspondence: the
Archivist has no route in here at all. A conversation the caller has never
belonged to answers exactly like one that does not exist.
"""

from datetime import datetime, timezone

from lockin import membership
from lockin.game_state_store import game_state
from lockin.messaging import Conversation, MessagingError, PostOffice

FILENAME = "conversations.json"
VERSION = 1
EMPTY = dict(next_id=1, conversations=[], blocks=[])


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _load(state):
    office = PostOffice()
    office.next_id = state["next_id"]
    office.blocks = {tuple(pair) for pair in state["blocks"]}
    for saved in state["conversations"]:
        conversation = Conversation.__new__(Conversation)
        conversation.id = saved["id"]
        conversation.kind = saved["kind"]
        conversation.closed = saved["closed"]
        conversation.intervals = {who: [list(s) for s in spans]
                                  for who, spans in saved["intervals"].items()}
        conversation.messages = list(saved["messages"])
        conversation.pending = {who: set(by) for who, by in saved["pending"].items()}
        office.conversations[conversation.id] = conversation
    return office


def _dump(office, state):
    state["next_id"] = office.next_id
    state["blocks"] = sorted([list(pair) for pair in office.blocks])
    state["conversations"] = [
        dict(id=c.id, kind=c.kind, closed=c.closed, intervals=c.intervals,
             messages=c.messages,
             pending={who: sorted(by) for who, by in c.pending.items()})
        for c in office.conversations.values()
    ]


def _guest(game_id, account_id, write):
    found = (membership.guest_writer if write else membership.reader)(game_id, account_id)
    if found.is_archivist:
        raise membership.NotFound()
    return found


def _other_guest(game_id, account_id):
    if account_id not in membership.guest_accounts(game_id):
        raise membership.NotFound()
    membership.guest_writer(game_id, account_id)


def _visible(office, cid, account_id):
    conversation = office.conversations.get(cid)
    if conversation is None or account_id not in conversation.intervals:
        raise membership.NotFound("Conversation not found.")
    return conversation


def _run(game_id, action):
    with game_state(game_id, FILENAME, VERSION, EMPTY) as state:
        office = _load(state)
        result = action(office)
        _dump(office, state)
        return result


def open_direct(game_id, account_id, other_account_id):
    _guest(game_id, account_id, write=True)
    _other_guest(game_id, other_account_id)
    return _run(game_id, lambda o: o.open_direct(account_id, other_account_id, _now()))


def open_group(game_id, account_id):
    _guest(game_id, account_id, write=True)
    return _run(game_id, lambda o: o.open_group(account_id, _now()))


def invite(game_id, account_id, cid, invitee):
    _guest(game_id, account_id, write=True)
    _other_guest(game_id, invitee)

    def action(office):
        _visible(office, cid, account_id)
        office.invite(cid, account_id, invitee)
    return _run(game_id, action)


def approve(game_id, account_id, cid, invitee):
    _guest(game_id, account_id, write=True)

    def action(office):
        _visible(office, cid, account_id)
        return office.approve(cid, account_id, invitee, _now())
    return _run(game_id, action)


def leave(game_id, account_id, cid):
    _guest(game_id, account_id, write=False)

    def action(office):
        _visible(office, cid, account_id)
        office.leave(cid, account_id, _now())
    return _run(game_id, action)


def send(game_id, account_id, cid, text, carries=None):
    _guest(game_id, account_id, write=True)
    if not isinstance(text, str) or not text.strip():
        raise MessagingError("A message needs some text.")

    def action(office):
        _visible(office, cid, account_id)
        return office.send(cid, account_id, text, _now(), carries=carries)
    return _run(game_id, action)


def read(game_id, account_id, cid):
    _guest(game_id, account_id, write=False)

    def action(office):
        _visible(office, cid, account_id)
        return office.read(cid, account_id)
    return _run(game_id, action)


def my_conversations(game_id, account_id):
    """The caller's conversations; members listed only to fellow members."""
    _guest(game_id, account_id, write=False)

    def action(office):
        return [
            dict(id=c.id, kind=c.kind, closed=c.closed,
                 member=c.is_member(account_id), members=sorted(c.members()))
            for c in office.conversations.values()
            if account_id in c.intervals
        ]
    return _run(game_id, action)


def block(game_id, account_id, other_account_id):
    _guest(game_id, account_id, write=False)
    if other_account_id not in membership.guest_accounts(game_id):
        raise membership.NotFound()
    return _run(game_id, lambda o: o.block(account_id, other_account_id))


def close_game_conversations(game_id, account_id):
    """Archivist closes every conversation at game end without reading any."""
    membership.archivist(game_id, account_id, allowed_lifecycles=("active", "closed", "void"))
    return _run(game_id, lambda o: o.close_all())
