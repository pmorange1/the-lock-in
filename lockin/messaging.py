"""Private correspondence rules (Game Bible 7.5, 10.4, 13; Design Standard 9).

Membership model only, no storage. One-to-one and group conversations are private to
their members. The Archivist and House have no automatic access. New group members
need every current member's approval and never see history from before they joined;
rejoining does not restore old history. Sent messages are never edited.
"""
import itertools

_ids = itertools.count(1)


class MessagingError(PermissionError):
    pass


class Conversation:
    def __init__(self, kind, members, at):
        if kind not in ("direct", "group"):
            raise ValueError("kind must be direct or group")
        if kind == "direct" and len(set(members)) != 2:
            raise ValueError("A direct conversation has exactly two people.")
        self.id, self.kind, self.closed = next(_ids), kind, False
        self.intervals = {m: [[at, None]] for m in members}  # member -> [[joined, left], ...]
        self.messages = []
        self.pending = {}  # invitee -> set of approvals

    def is_member(self, who):
        spans = self.intervals.get(who)
        return bool(spans) and spans[-1][1] is None

    def _current_span(self, who):
        return self.intervals[who][-1]

    def members(self):
        return {m for m in self.intervals if self.is_member(m)}


class PostOffice:
    def __init__(self, archivist=None):
        self.archivist = archivist
        self.conversations = {}
        self.blocks = set()  # (blocker, blocked)

    def _get(self, cid):
        return self.conversations[cid]

    def open_direct(self, a, b, at):
        if (b, a) in self.blocks or (a, b) in self.blocks:
            raise MessagingError("You can't start a conversation with this person.")
        c = Conversation("direct", [a, b], at)
        self.conversations[c.id] = c
        return c.id

    def open_group(self, creator, at):
        c = Conversation("group", [creator], at)
        self.conversations[c.id] = c
        return c.id

    def invite(self, cid, inviter, invitee):
        c = self._get(cid)
        if c.kind != "group" or not c.is_member(inviter):
            raise MessagingError("Only a member can invite to a group.")
        if any((m, invitee) in self.blocks for m in c.members()):
            raise MessagingError("This person can't be invited.")
        c.pending[invitee] = {inviter}

    def approve(self, cid, member, invitee, at):
        c = self._get(cid)
        if not c.is_member(member) or invitee not in c.pending:
            raise MessagingError("Nothing to approve.")
        c.pending[invitee].add(member)
        if c.members() <= c.pending[invitee]:  # every current member approved
            del c.pending[invitee]
            c.intervals.setdefault(invitee, []).append([at, None])
            return True
        return False

    def leave(self, cid, who, at):
        c = self._get(cid)
        if c.is_member(who):
            c._current_span(who)[1] = at

    def send(self, cid, sender, text, at, carries=None):
        """carries: optional dict(kind='original'|'copy'|'extract'|'summary'|'claim', ref=...)."""
        c = self._get(cid)
        if c.closed:
            raise MessagingError("This conversation has closed.")
        if not c.is_member(sender):
            raise MessagingError("You are not in this conversation.")
        if c.kind == "direct" and any((o, sender) in self.blocks for o in c.members() - {sender}):
            raise MessagingError("You can't message this person.")
        if carries and carries.get("kind") not in ("original", "copy", "extract", "summary", "claim"):
            raise ValueError("Shared material must say whether it is an original, copy, extract, summary or claim.")
        m = dict(id=len(c.messages) + 1, sender=sender, text=text, at=at, carries=carries)
        c.messages.append(m)
        return m["id"]

    def read(self, cid, viewer):
        """Messages the viewer may see: only those sent while they were a member."""
        c = self._get(cid)
        if viewer == self.archivist and viewer not in c.intervals:
            raise MessagingError("The Archivist has no access to private conversations.")
        spans = c.intervals.get(viewer)
        if not spans:
            raise MessagingError("Conversation not found.")  # don't reveal that it exists
        return [m for m in c.messages
                if any(s <= m["at"] and (e is None or m["at"] < e) for s, e in spans)]

    def block(self, blocker, blocked):
        self.blocks.add((blocker, blocked))  # history stays; no one is told

    def close_all(self):
        for c in self.conversations.values():
            c.closed = True
