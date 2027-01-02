
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from lockin import archivist_action_routes
from lockin.archivist_action_routes import (
    ArchivistActionReasonRequest,
    ScheduleArchivistActionRequest,
    StartArchivistDayRequest,
)
from lockin.archivist_actions import ArchivistActionError
from lockin.archivist_action_store import ArchivistActionStoreError


GAME_ID = "11111111-1111-4111-8111-111111111111"


def find_endpoint(path, method):
    for route in archivist_action_routes.router.routes:
        if getattr(route, "path", None) == path:
            if method in getattr(route, "methods", set()):
                return route.endpoint

    raise AssertionError(f"Route not found: {method} {path}")


class ArchivistActionRouteTests(unittest.TestCase):

    def setUp(self):
        self.request = SimpleNamespace(
            cookies={"lockin_owner_session": "valid-session"}
        )

        self.get_actions = find_endpoint(
            "/api/gm/archivist/games/{game_id}/actions",
            "GET",
        )
        self.start_day = find_endpoint(
            "/api/gm/archivist/games/{game_id}/day/start",
            "POST",
        )
        self.schedule = find_endpoint(
            "/api/gm/archivist/games/{game_id}/actions/schedule",
            "POST",
        )
        self.complete = find_endpoint(
            "/api/gm/archivist/games/{game_id}/actions/{reservation_id}/complete",
            "POST",
        )
        self.cancel = find_endpoint(
            "/api/gm/archivist/games/{game_id}/actions/{reservation_id}/cancel",
            "POST",
        )
        self.strategic_failure = find_endpoint(
            "/api/gm/archivist/games/{game_id}/actions/{reservation_id}/strategic-failure",
            "POST",
        )
        self.technical_failure = find_endpoint(
            "/api/gm/archivist/games/{game_id}/actions/{reservation_id}/technical-failure",
            "POST",
        )

    def _authorisation_patches(
        self,
        games=None,
        account_id="archivist-1",
    ):
        return (
            patch(
                "lockin.archivist_action_routes.parse_account_token",
                return_value={"id": account_id},
            ),
            patch(
                "lockin.archivist_action_routes.list_account_archivist_games",
                return_value=games if games is not None else [
                    {
                        "id": GAME_ID,
                        "status": "started",
                    }
                ],
            ),
        )

    def test_actions_require_login(self):
        request = SimpleNamespace(cookies={})

        with self.assertRaises(HTTPException) as caught:
            self.get_actions(GAME_ID, request)

        self.assertEqual(caught.exception.status_code, 401)

    def test_unassigned_account_cannot_access_actions(self):
        patches = self._authorisation_patches(games=[])

        with patches[0], patches[1]:
            with self.assertRaises(HTTPException) as caught:
                self.get_actions(GAME_ID, self.request)

        self.assertEqual(caught.exception.status_code, 403)

    def test_actions_are_rejected_before_game_starts(self):
        patches = self._authorisation_patches(
            games=[
                {
                    "id": GAME_ID,
                    "status": "starting",
                }
            ]
        )

        with patches[0], patches[1]:
            with self.assertRaises(HTTPException) as caught:
                self.get_actions(GAME_ID, self.request)

        self.assertEqual(caught.exception.status_code, 409)

    def test_invalid_game_id_is_rejected(self):
        patches = self._authorisation_patches()

        with patches[0], patches[1]:
            with self.assertRaises(HTTPException) as caught:
                self.get_actions("not-a-uuid", self.request)

        self.assertEqual(caught.exception.status_code, 404)

    def test_get_actions_returns_catalogue_and_ledger(self):
        ledger = SimpleNamespace(
            state=lambda: {
                "game_id": GAME_ID,
                "current_day": 1,
                "routine_remaining": 2,
                "influence": 3,
            }
        )

        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.load_archivist_action_ledger",
            return_value=ledger,
        ):
            result = self.get_actions(GAME_ID, self.request)

        self.assertTrue(result["ok"])
        self.assertEqual(result["game_id"], GAME_ID)
        self.assertIn("information_release", result["catalogue"])
        self.assertEqual(result["state"]["current_day"], 1)

    def test_get_actions_creates_missing_ledger(self):
        ledger = SimpleNamespace(
            state=lambda: {"current_day": 0}
        )

        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.load_archivist_action_ledger",
            side_effect=ArchivistActionStoreError(
                "Archivist action ledger is unavailable."
            ),
        ), patch(
            "lockin.archivist_action_routes.create_archivist_action_ledger",
            return_value=ledger,
        ) as create_ledger:
            result = self.get_actions(GAME_ID, self.request)

        self.assertTrue(result["ok"])
        create_ledger.assert_called_once_with(GAME_ID)

    def test_start_day_updates_ledger(self):
        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.update_archivist_action_ledger",
            return_value={
                "current_day": 1,
                "routine_remaining": 2,
                "influence": 3,
            },
        ) as update:
            result = self.start_day(
                GAME_ID,
                StartArchivistDayRequest(day=1),
                self.request,
            )

        self.assertTrue(result["ok"])
        self.assertEqual(result["current_day"], 1)
        update.assert_called_once_with(
            GAME_ID,
            "start_day",
            1,
        )

    def test_schedule_action_updates_ledger(self):
        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.update_archivist_action_ledger",
            return_value={
                "result": {
                    "reservation_id": "arch-1",
                    "status": "reserved",
                }
            },
        ) as update:
            result = self.schedule(
                GAME_ID,
                ScheduleArchivistActionRequest(
                    action_id="information_release",
                    target="House discovery",
                ),
                self.request,
            )

        self.assertTrue(result["ok"])
        self.assertEqual(
            result["result"]["reservation_id"],
            "arch-1",
        )
        update.assert_called_once_with(
            GAME_ID,
            "schedule",
            "information_release",
            "House discovery",
        )

    def test_complete_action_updates_ledger(self):
        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.update_archivist_action_ledger",
            return_value={
                "result": {"status": "completed"}
            },
        ) as update:
            result = self.complete(
                GAME_ID,
                "arch-1",
                self.request,
            )

        self.assertTrue(result["ok"])
        update.assert_called_once_with(
            GAME_ID,
            "complete",
            "arch-1",
        )

    def test_cancel_action_updates_ledger(self):
        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.update_archivist_action_ledger",
            return_value={
                "result": {"status": "cancelled"}
            },
        ) as update:
            result = self.cancel(
                GAME_ID,
                "arch-1",
                ArchivistActionReasonRequest(
                    reason="No longer required"
                ),
                self.request,
            )

        self.assertTrue(result["ok"])
        update.assert_called_once_with(
            GAME_ID,
            "cancel",
            "arch-1",
            "No longer required",
        )

    def test_strategic_failure_updates_ledger(self):
        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.update_archivist_action_ledger",
            return_value={
                "result": {
                    "status": "strategic_failure"
                }
            },
        ) as update:
            result = self.strategic_failure(
                GAME_ID,
                "arch-1",
                ArchivistActionReasonRequest(
                    reason="The opportunity failed"
                ),
                self.request,
            )

        self.assertTrue(result["ok"])
        update.assert_called_once_with(
            GAME_ID,
            "strategic_failure",
            "arch-1",
            "The opportunity failed",
        )

    def test_technical_failure_updates_ledger(self):
        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.update_archivist_action_ledger",
            return_value={
                "result": {
                    "status": "technical_failure"
                }
            },
        ) as update:
            result = self.technical_failure(
                GAME_ID,
                "arch-1",
                ArchivistActionReasonRequest(
                    reason="Execution unavailable"
                ),
                self.request,
            )

        self.assertTrue(result["ok"])
        update.assert_called_once_with(
            GAME_ID,
            "technical_failure",
            "arch-1",
            "Execution unavailable",
        )

    def test_invalid_action_returns_bad_request(self):
        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.update_archivist_action_ledger",
            side_effect=ArchivistActionError(
                "Unknown Archivist action."
            ),
        ):
            with self.assertRaises(HTTPException) as caught:
                self.schedule(
                    GAME_ID,
                    ScheduleArchivistActionRequest(
                        action_id="unknown_action"
                    ),
                    self.request,
                )

        self.assertEqual(caught.exception.status_code, 400)

    def test_store_error_returns_conflict(self):
        patches = self._authorisation_patches()

        with patches[0], patches[1], patch(
            "lockin.archivist_action_routes.update_archivist_action_ledger",
            side_effect=ArchivistActionStoreError(
                "Ledger is invalid."
            ),
        ):
            with self.assertRaises(HTTPException) as caught:
                self.start_day(
                    GAME_ID,
                    StartArchivistDayRequest(day=1),
                    self.request,
                )

        self.assertEqual(caught.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
