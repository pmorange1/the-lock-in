
"""Shared deny-by-default access rules for The Lock-In v2."""

VALID_VISIBILITY = {"private", "participants", "house"}


class AccessPolicy:
    def __init__(self, archivist_id=None):
        self.archivist_id = archivist_id

    @staticmethod
    def _valid_viewer(viewer):
        return isinstance(viewer, str) and bool(viewer.strip())

    def is_archivist(self, viewer):
        return (
            self.archivist_id is not None
            and self._valid_viewer(viewer)
            and viewer == self.archivist_id
        )

    def can_view_consequence(
        self, viewer, visibility, participants=(), house_record_only=False
    ):
        if not self._valid_viewer(viewer):
            return False

        if visibility not in VALID_VISIBILITY:
            return False

        if house_record_only:
            return visibility == "house"

        if self.is_archivist(viewer):
            return True

        if visibility == "house":
            return True

        return viewer in set(participants)

    def can_read_conversation(self, viewer, members):
        if not self._valid_viewer(viewer):
            return False

        # The Archivist is never granted correspondence access by role.
        if self.is_archivist(viewer):
            return False

        return viewer in set(members)
