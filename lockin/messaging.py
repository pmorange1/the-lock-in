
"""Private correspondence rules (Game Bible 7.5, 10.4, 13; Design Standard 9).

Membership model only, no storage. One-to-one and group conversations are private
to their members. The Archivist and House have no automatic access.

New group members need every current member's approval. They cannot see history
from before joining. Rejoining does not restore history from an earlier membership.

A direct conversation closes when either participant leaves. Sent messages are
never edited.
"""

from .access import AccessPolicy



class MessagingError(PermissionError):
    pass


class Conversation:
    def __init__(self, cid, kind, members, at):
        if kind not in ("direct", "group"):
            raise ValueError("kind must be direct or group")

        if kind == "direct" and len(set(members)) != 2:
            raise ValueError("A direct conversation has exactly two people.")

        self.id = cid
        self.kind = kind
        self.closed = False
        self.intervals = {
            member: [[at, None]]
            for member in members
        }
        self.messages = []
        self.pending = {}

    def is_member(self, who):
        spans = self.intervals.get(who)
        return bool(spans) and spans[-1][1] is None

    def _current_span(self, who):
        return self.intervals[who][-1]

    def members(self):
        return {
            member for member in self.intervals
            if self.is_member(member)
        }


class PostOffice:
    def __init__(self, archivist=None):
        self.archivist = archivist
        self.access = AccessPolicy(archivist)
        self.conversations = {}
        self.blocks = set()
        self.next_id = 1

    def _new(self, kind, members, at):
        conversation = Conversation(self.next_id, kind, members, at)
        self.next_id += 1
        self.conversations[conversation.id] = conversation
        return conversation.id

    def _get(self, cid):
        conversation = self.conversations.get(cid)
        if conversation is None:
            raise MessagingError("Conversation not found.")
        return conversation

    def open_direct(self, a, b, at):
        if (b, a) in self.blocks or (a, b) in self.blocks:
            raise MessagingError(
                "You can't start a conversation with this person."
            )

        return self._new("direct", [a, b], at)

    def open_group(self, creator, at):
        return self._new("group", [creator], at)

    def invite(self, cid, inviter, invitee):
        conversation = self._get(cid)

        if conversation.closed:
            raise MessagingError("This conversation has closed.")

        if (
            conversation.kind != "group"
            or not conversation.is_member(inviter)
        ):
            raise MessagingError("Only a current group member can invite someone.")

        if any(
            (member, invitee) in self.blocks
            for member in conversation.members()
        ):
            raise MessagingError("This person can't be invited.")

        if conversation.is_member(invitee):
            raise MessagingError("This person is already in the conversation.")

        conversation.pending[invitee] = {inviter}

    def approve(self, cid, member, invitee, at):
        conversation = self._get(cid)

        if conversation.closed:
            raise MessagingError("This conversation has closed.")

        if (
            not conversation.is_member(member)
            or invitee not in conversation.pending
        ):
            raise MessagingError("Nothing to approve.")

        conversation.pending[invitee].add(member)

        if conversation.members() <= conversation.pending[invitee]:
            del conversation.pending[invitee]
            conversation.intervals.setdefault(invitee, []).append([at, None])
            return True

        return False

    def leave(self, cid, who, at):
        conversation = self._get(cid)

        if not conversation.is_member(who):
            return

        conversation._current_span(who)[1] = at

        # A direct conversation belongs to exactly two people. Once either
        # leaves, it closes for both; a new conversation must be opened.
        if conversation.kind == "direct":
            conversation.closed = True

        # Pending group invitations must be recalculated against the
        # remaining membership. A departed member's approval no longer counts.
        if conversation.kind == "group":
            current_members = conversation.members()
            for invitee in list(conversation.pending):
                conversation.pending[invitee].intersection_update(
                    current_members
                )
                if not conversation.pending[invitee]:
                    del conversation.pending[invitee]

    def send(self, cid, sender, text, at, carries=None):
        """carries may identify original, copy, extract, summary or claim."""
        conversation = self._get(cid)

        if conversation.closed:
            raise MessagingError("This conversation has closed.")

        if not conversation.is_member(sender):
            raise MessagingError("You are not in this conversation.")

        if conversation.kind == "direct":
            other_members = conversation.members() - {sender}
            if any(
                (other, sender) in self.blocks
                or (sender, other) in self.blocks
                for other in other_members
            ):
                raise MessagingError("You can't message this person.")

        if carries and carries.get("kind") not in (
            "original", "copy", "extract", "summary", "claim"
        ):
            raise ValueError(
                "Shared material must say whether it is an original, copy, "
                "extract, summary or claim."
            )

        message = dict(
            id=len(conversation.messages) + 1,
            sender=sender,
            text=text,
            at=at,
            carries=carries,
        )
        conversation.messages.append(message)
        return message["id"]

    def read(self, cid, viewer):
        """Return messages from the viewer's latest membership only."""
        conversation = self._get(cid)
        spans = conversation.intervals.get(viewer)

        if not spans:
            raise MessagingError("Conversation not found.")

        if not self.access.can_read_conversation(
            viewer, conversation.intervals.keys()
        ):
            raise MessagingError(
                "You are not authorised to read this conversation."
            )

        joined, left = spans[-1]

        return [
            message
            for message in conversation.messages
            if joined <= message["at"]
            and (left is None or message["at"] < left)
        ]

    def block(self, blocker, blocked):
        self.blocks.add((blocker, blocked))

    def close_all(self):
        for conversation in self.conversations.values():
            conversation.closed = True

