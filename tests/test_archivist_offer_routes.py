import unittest
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import FastAPI, HTTPException
from player_routes import (
    ArchivistOfferResponseRequest,
    register_player_routes,
)
from lockin import archivist_action_routes
from lockin.archivist_action_routes import ArchivistOfferRequest
GAME_ID = "11111111-1111-4111-8111-111111111111"
def find_endpoint(app, path, method):
    for route in app.routes:
        if getattr(route, "path", None) == path:
            if method in getattr(route, "methods", set()):
                return route.endpoint
    raise AssertionError(
        f"Route not found: {method} {path}"
    )
class ArchivistOfferRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        register_player_routes(
            self.app,
            lambda name: {},
            lambda: None,
        )
        self.guest_list = find_endpoint(
            self.app,
            "/api/account/games/{game_id}/archivist-offers",
            "GET",
        )
        self.guest_respond = find_endpoint(
            self.app,
            "/api/account/games/{game_id}/archivist-offers/{offer_id}/respond",
            "POST",
        )
        self.archivist_list = find_endpoint(
            archivist_action_routes.router,
            "/api/gm/archivist/games/{game_id}/offers",
            "GET",
        )
        self.archivist_create = find_endpoint(
            archivist_action_routes.router,
            "/api/gm/archivist/games/{game_id}/offers",
            "POST",
        )
    def _request(self, token="valid-session"):
        cookies = {}
        if token is not None:
            cookies["lockin_owner_session"] = token
        return SimpleNamespace(cookies=cookies)
    def _guest_patches(self, account_id="guest-1"):
        return (
            patch(
                "account_store.parse_account_token",
                return_value={"id": account_id},
            ),
            patch(
                "account_store.list_upcoming_games",
                return_value=[
                    {
                        "id": GAME_ID,
                        "status": "started",
                        "title": "Test game",
                        "start_date": "2027-01-01",
                    }
                ],
            ),
            patch(
                "account_store.list_account_upcoming_game_enrolments",
                return_value=[
                    {"upcoming_game_id": GAME_ID}
                ],
            ),
            patch(
                "game_store.load_account_player_record",
                return_value={
                    "game": {},
                    "player": {},
                },
            ),
        )
    def test_guest_offer_list_uses_authenticated_account(self):
        patches = self._guest_patches()
        with patches[0], patches[1], patches[2], patches[3]:
            with patch(
                "lockin.archivist_interaction_store.list_guest_offers",
                return_value=[{"id": "offer-1"}],
            ) as list_offers:
                result = self.guest_list(
                    GAME_ID,
                    authorization="Bearer valid-session",
                )
        self.assertTrue(result["ok"])
        self.assertEqual(
            result["offers"],
            [{"id": "offer-1"}],
        )
        list_offers.assert_called_once_with(
            GAME_ID,
            "guest-1",
        )
    def test_guest_cannot_read_offers_without_login(self):
        with self.assertRaises(HTTPException) as caught:
            self.guest_list(
                GAME_ID,
                authorization=None,
            )
        self.assertEqual(caught.exception.status_code, 401)
    def test_guest_cannot_read_another_games_offers(self):
        patches = self._guest_patches()
        with patches[0], patches[1], patch(
            "account_store.list_account_upcoming_game_enrolments",
            return_value=[],
        ):
            with self.assertRaises(HTTPException) as caught:
                self.guest_list(
                    GAME_ID,
                    authorization="Bearer valid-session",
                )
        self.assertEqual(caught.exception.status_code, 403)
    def test_guest_response_uses_authenticated_account(self):
        patches = self._guest_patches()
        with patches[0], patches[1], patches[2], patches[3]:
            with patch(
                "lockin.archivist_interaction_store.respond_to_archivist_offer",
                return_value={
                    "id": "offer-1",
                    "status": "accepted",
                },
            ) as respond:
                result = self.guest_respond(
                    GAME_ID,
                    "offer-1",
                    ArchivistOfferResponseRequest(
                        accepted=True
                    ),
                    authorization="Bearer valid-session",
                )
        self.assertTrue(result["ok"])
        self.assertEqual(
            result["offer"]["status"],
            "accepted",
        )
        respond.assert_called_once_with(
            GAME_ID,
            "offer-1",
            "guest-1",
            True,
        )
    def test_archivist_cannot_list_offers_without_login(self):
        with self.assertRaises(HTTPException) as caught:
            self.archivist_list(
                GAME_ID,
                self._request(token=None),
            )
        self.assertEqual(caught.exception.status_code, 401)
    def test_unassigned_account_cannot_access_archivist_offers(self):
        with patch(
            "lockin.archivist_action_routes.parse_account_token",
            return_value={"id": "other-account"},
        ), patch(
            "lockin.archivist_action_routes.list_account_archivist_games",
            return_value=[],
        ):
            with self.assertRaises(HTTPException) as caught:
                self.archivist_list(
                    GAME_ID,
                    self._request(),
                )
        self.assertEqual(caught.exception.status_code, 403)
    def test_archivist_can_list_assigned_game_offers(self):
        with patch(
            "lockin.archivist_action_routes.parse_account_token",
            return_value={"id": "archivist-1"},
        ), patch(
            "lockin.archivist_action_routes.list_account_archivist_games",
            return_value=[
                {
                    "id": GAME_ID,
                    "status": "started",
                }
            ],
        ), patch(
            "lockin.archivist_interaction_store.list_archivist_offers",
            return_value=[{"id": "offer-1"}],
        ) as list_offers:
            result = self.archivist_list(
                GAME_ID,
                self._request(),
            )
        self.assertTrue(result["ok"])
        self.assertEqual(
            result["offers"],
            [{"id": "offer-1"}],
        )
        list_offers.assert_called_once_with(
            GAME_ID,
            "archivist-1",
        )
    def test_archivist_can_create_offer_for_assigned_game(self):
        with patch(
            "lockin.archivist_action_routes.parse_account_token",
            return_value={"id": "archivist-1"},
        ), patch(
            "lockin.archivist_action_routes.list_account_archivist_games",
            return_value=[
                {
                    "id": GAME_ID,
                    "status": "started",
                }
            ],
        ), patch(
            "lockin.archivist_interaction_store.create_archivist_offer",
            return_value={"id": "offer-1"},
        ) as create_offer:
            result = self.archivist_create(
                GAME_ID,
                ArchivistOfferRequest(
                    recipient_account_id="guest-1",
                    offer_type="gameplay_opportunity",
                ),
                self._request(),
            )
        self.assertTrue(result["ok"])
        self.assertEqual(
            result["offer"],
            {"id": "offer-1"},
        )
        create_offer.assert_called_once_with(
            GAME_ID,
            "archivist-1",
            "guest-1",
            "gameplay_opportunity",
        )
if __name__ == "__main__":
    unittest.main()
