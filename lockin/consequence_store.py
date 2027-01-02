
"""Persistent Social Consequence records for one game (Game Bible 10).

The acting account is always the signed-in one; parties must be guests of the
same game. Reads go through the Ledger's visibility rules. The Archivist may
read the consequential record (never messages or notebooks) but cannot create
or change a player's commitments, accusations or disclosures.
"""

from copy import deepcopy

from lockin import membership
from lockin.consequences import Ledger
from lockin.game_state_store import game_state

FILENAME = "consequences.json"
VERSION = 1
EMPTY = dict(next_id=1, records=[])
_SET_FIELDS = ("parties", "confirmed")


def _archivist_id(game_id):
    for item in membership._assignments(game_id):
        if item.get("is_archivist"):
            return str(item.get("account_id") or "").strip() or None
    return None


def _load(game_id, state):
    ledger = Ledger(archivist=_archivist_id(game_id))
    ledger.next_id = state["next_id"]
    for saved in state["records"]:
        record = deepcopy(saved)
        for field in _SET_FIELDS:
            if field in record:
                record[field] = set(record[field])
        ledger.records[record["id"]] = record
    return ledger


def _dump(ledger, state):
    state["next_id"] = ledger.next_id
    records = []
    for record in ledger.records.values():
        saved = deepcopy(record)
        for field in _SET_FIELDS:
            if field in saved:
                saved[field] = sorted(saved[field])
        records.append(saved)
    state["records"] = records


def _public(record):
    saved = deepcopy(record)
    for field in _SET_FIELDS:
        if field in saved:
            saved[field] = sorted(saved[field])
    return saved


def _guests_only(game_id, people):
    if not set(people) <= membership.guest_accounts(game_id):
        raise membership.NotFound()


def _run(game_id, action):
    with game_state(game_id, FILENAME, VERSION, EMPTY) as state:
        ledger = _load(game_id, state)
        result = action(ledger)
        _dump(ledger, state)
        return result


def _visible_record(ledger, account_id, record_id):
    record = ledger.records.get(record_id)
    if record is None or record not in ledger.visible_to(account_id):
        raise membership.NotFound()
    return record


def propose_commitment(game_id, account_id, parties, terms, visibility="participants"):
    membership.guest_writer(game_id, account_id)
    _guests_only(game_id, parties)
    return _run(game_id, lambda l: _public(
        l.propose_commitment(account_id, parties, terms, visibility)))


def confirm_commitment(game_id, account_id, record_id):
    membership.guest_writer(game_id, account_id)

    def action(ledger):
        _visible_record(ledger, account_id, record_id)
        return ledger.confirm(record_id, account_id)
    return _run(game_id, action)


def renegotiate_commitment(game_id, account_id, record_id, new_terms):
    membership.guest_writer(game_id, account_id)

    def action(ledger):
        _visible_record(ledger, account_id, record_id)
        return _public(ledger.renegotiate(record_id, account_id, new_terms))
    return _run(game_id, action)


def record_breach(game_id, account_id, record_id):
    membership.guest_writer(game_id, account_id)

    def action(ledger):
        _visible_record(ledger, account_id, record_id)
        return _public(ledger.breach(record_id, account_id))
    return _run(game_id, action)


def accuse(game_id, account_id, accused, allegation, support, visibility="house"):
    membership.guest_writer(game_id, account_id)
    _guests_only(game_id, [accused])
    return _run(game_id, lambda l: _public(
        l.accuse(account_id, accused, allegation, support, visibility)))


def reply(game_id, account_id, record_id, text):
    membership.guest_writer(game_id, account_id)

    def action(ledger):
        _visible_record(ledger, account_id, record_id)
        return _public(ledger.reply(record_id, account_id, text))
    return _run(game_id, action)


def disclose(game_id, account_id, subject, scope, content, visibility):
    membership.guest_writer(game_id, account_id)
    return _run(game_id, lambda l: _public(
        l.disclose(account_id, subject, scope, content, visibility)))


def correct_disclosure(game_id, account_id, record_id, note, kind="correction"):
    membership.guest_writer(game_id, account_id)

    def action(ledger):
        _visible_record(ledger, account_id, record_id)
        return _public(ledger.correct(record_id, account_id, note, kind))
    return _run(game_id, action)


def visible_records(game_id, account_id, day=None):
    membership.reader(game_id, account_id)
    return _run(game_id, lambda l: [_public(r) for r in l.visible_to(account_id, day=day)])
