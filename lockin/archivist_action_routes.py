
"""Account-bound API routes for active-game Archivist actions."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from account_store import (
    list_account_archivist_games,
    parse_account_token,
)
from lockin.archivist_actions import (
    ACTION_CATALOGUE,
    ArchivistActionError,
)
from lockin.archivist_action_store import (
    ArchivistActionStoreError,
    create_archivist_action_ledger,
    load_archivist_action_ledger,
    update_archivist_action_ledger,
)


router = APIRouter()


class StartArchivistDayRequest(BaseModel):
    day: int


class ScheduleArchivistActionRequest(BaseModel):
    action_id: str
    target: str | None = None
    params: dict | None = None
    release_at: str | None = None


class UpdateArchivistPlanRequest(BaseModel):
    params: dict | None = None
    release_at: str | None = None


class ArchivistActionReasonRequest(BaseModel):
    reason: str | None = None


class OpenFinalBallotRequest(BaseModel):
    motive_keys: list[str] | None = None


class ArchivistOfferRequest(BaseModel):
    recipient_account_id: str
    offer_type: str

def _archivist_account_id(request):
    token = request.cookies.get("lockin_owner_session")

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Archivist account login required.",
        )

    try:
        account = parse_account_token(token)
    except (ValueError, KeyError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Archivist account session is invalid.",
        )

    account_id = account.get("id")

    if not isinstance(account_id, str) or not account_id:
        raise HTTPException(
            status_code=401,
            detail="Archivist account session is invalid.",
        )

    return account_id


def _authorised_game(request, game_id):
    try:
        UUID(str(game_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=404,
            detail="Game could not be found.",
        )

    account_id = _archivist_account_id(request)

    try:
        games = list_account_archivist_games(account_id)
    except (ValueError, RuntimeError):
        raise HTTPException(
            status_code=403,
            detail="Archivist game access could not be verified.",
        )

    game = next(
        (
            item for item in games
            if item.get("id") == str(game_id)
        ),
        None,
    )

    if not game:
        raise HTTPException(
            status_code=403,
            detail="This game is not assigned to your Archivist account.",
        )

    if game.get("status") != "started":
        raise HTTPException(
            status_code=409,
            detail="Archivist actions are only available during an active game.",
        )

    return game


def _load_or_create_ledger(game_id):
    try:
        return load_archivist_action_ledger(game_id)
    except ArchivistActionStoreError as error:
        if "ledger is unavailable" not in str(error).lower():
            raise

    return create_archivist_action_ledger(game_id)


def _store_error(error):
    message = str(error)

    if isinstance(error, ArchivistActionError):
        raise HTTPException(status_code=400, detail=message)

    raise HTTPException(status_code=409, detail=message)


@router.get("/api/gm/archivist/games/{game_id}/actions")
def get_archivist_actions(game_id: str, request: Request):
    _authorised_game(request, game_id)

    try:
        ledger = _load_or_create_ledger(game_id)
    except ArchivistActionStoreError as error:
        _store_error(error)

    return {
        "ok": True,
        "game_id": game_id,
        "catalogue": {
            action_id: {
                "action_id": spec.action_id,
                "name": spec.name,
                "routine_cost": spec.routine_cost,
                "influence_cost": spec.influence_cost,
                "information_release": spec.information_release,
                "daily_limit": spec.daily_limit,
            }
            for action_id, spec in ACTION_CATALOGUE.items()
        },
        "state": ledger.state(),
    }


@router.post("/api/gm/archivist/games/{game_id}/day/start")
def start_archivist_day(
    game_id: str,
    body: StartArchivistDayRequest,
    request: Request,
):
    _authorised_game(request, game_id)

    try:
        result = update_archivist_action_ledger(
            game_id,
            "start_day",
            body.day,
        )
    except (ArchivistActionError, ArchivistActionStoreError) as error:
        _store_error(error)

    return {"ok": True, **result}


@router.post("/api/gm/archivist/games/{game_id}/actions/schedule")
def schedule_archivist_action(
    game_id: str,
    body: ScheduleArchivistActionRequest,
    request: Request,
):
    _authorised_game(request, game_id)
    from lockin import archivist_effects as effects

    try:
        # With no params this is a plain resource reservation (the older
        # clients' behaviour). With params, the plan is checked first so a
        # bad request never costs resources, then stored for execution.
        wants_effect = body.params is not None or body.release_at is not None
        if wants_effect:
            effects.validate_plan(
                game_id, body.action_id, body.params, body.release_at
            )
        result = update_archivist_action_ledger(
            game_id,
            "schedule",
            body.action_id,
            body.target,
        )
        plan = None
        if wants_effect:
            plan = effects.plan_action(
                game_id,
                result["result"],
                body.params,
                body.release_at,
                actor=_archivist_account_id(request),
            )
    except effects.ArchivistEffectError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except (ArchivistActionError, ArchivistActionStoreError) as error:
        _store_error(error)

    return {"ok": True, "plan": plan, **result}


@router.patch(
    "/api/gm/archivist/games/{game_id}/actions/{reservation_id}/plan"
)
def update_archivist_plan(
    game_id: str,
    reservation_id: str,
    body: UpdateArchivistPlanRequest,
    request: Request,
):
    _authorised_game(request, game_id)
    from lockin import archivist_effects as effects

    try:
        plan = effects.update_plan(
            game_id, reservation_id, body.params, body.release_at
        )
    except effects.ArchivistEffectError as error:
        raise HTTPException(status_code=400, detail=str(error))

    return {"ok": True, "plan": plan}


@router.get("/api/gm/archivist/games/{game_id}/effects")
def get_archivist_effects(game_id: str, request: Request):
    _authorised_game(request, game_id)
    from lockin import archivist_effects as effects
    from lockin.archivist_scoring import archivist_score

    return {
        "ok": True,
        "effects": effects.effects_view(game_id),
        "help": effects.catalogue_help(),
        "options": effects.planning_options(game_id),
        "score": archivist_score(game_id),
    }


@router.post(
    "/api/gm/archivist/games/{game_id}/actions/{reservation_id}/complete"
)
def complete_archivist_action(
    game_id: str,
    reservation_id: str,
    request: Request,
):
    _authorised_game(request, game_id)
    from lockin import archivist_effects as effects

    try:
        if effects.has_plan(game_id, reservation_id):
            # Make it effective now: apply the gameplay effect, then
            # complete the reservation (or refund on a technical failure).
            status, summary = effects.execute_plan(game_id, reservation_id)
            state = load_archivist_action_ledger(game_id).state()
            return {"ok": True, "status": status, "summary": summary,
                    "state": state}
        result = update_archivist_action_ledger(
            game_id,
            "complete",
            reservation_id,
        )
    except effects.ArchivistEffectError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except (ArchivistActionError, ArchivistActionStoreError) as error:
        _store_error(error)

    return {"ok": True, **result}


@router.post(
    "/api/gm/archivist/games/{game_id}/actions/{reservation_id}/cancel"
)
def cancel_archivist_action(
    game_id: str,
    reservation_id: str,
    body: ArchivistActionReasonRequest,
    request: Request,
):
    _authorised_game(request, game_id)

    try:
        result = update_archivist_action_ledger(
            game_id,
            "cancel",
            reservation_id,
            body.reason,
        )
    except (ArchivistActionError, ArchivistActionStoreError) as error:
        _store_error(error)

    from lockin import archivist_effects as effects
    effects.drop_plan(game_id, reservation_id, "cancelled")

    return {"ok": True, **result}


@router.post(
    "/api/gm/archivist/games/{game_id}/actions/{reservation_id}/strategic-failure"
)
def fail_archivist_action(
    game_id: str,
    reservation_id: str,
    body: ArchivistActionReasonRequest,
    request: Request,
):
    _authorised_game(request, game_id)

    try:
        result = update_archivist_action_ledger(
            game_id,
            "strategic_failure",
            reservation_id,
            body.reason,
        )
    except (ArchivistActionError, ArchivistActionStoreError) as error:
        _store_error(error)

    from lockin import archivist_effects as effects
    effects.drop_plan(game_id, reservation_id, "strategic_failure")

    return {"ok": True, **result}


@router.post(
    "/api/gm/archivist/games/{game_id}/actions/{reservation_id}/technical-failure"
)
def record_archivist_technical_failure(
    game_id: str,
    reservation_id: str,
    body: ArchivistActionReasonRequest,
    request: Request,
):
    _authorised_game(request, game_id)

    try:
        result = update_archivist_action_ledger(
            game_id,
            "technical_failure",
            reservation_id,
            body.reason,
        )
    except (ArchivistActionError, ArchivistActionStoreError) as error:
        _store_error(error)

    from lockin import archivist_effects as effects
    effects.drop_plan(game_id, reservation_id, "technical_failure")

    return {"ok": True, **result}

@router.get("/api/gm/archivist/games/{game_id}/offers")
def get_archivist_offers(game_id: str, request: Request):
    _authorised_game(request, game_id)
    archivist_account_id = _archivist_account_id(request)

    from lockin.archivist_interaction_store import (
        list_archivist_offers,
    )

    try:
        offers = list_archivist_offers(
            game_id,
            archivist_account_id,
        )
    except (ValueError, KeyError) as error:
        raise HTTPException(409, str(error))

    return {
        "ok": True,
        "game_id": game_id,
        "offers": offers,
    }


@router.post("/api/gm/archivist/games/{game_id}/offers")
def create_archivist_offer_route(
    game_id: str,
    body: ArchivistOfferRequest,
    request: Request,
):
    _authorised_game(request, game_id)
    archivist_account_id = _archivist_account_id(request)

    from lockin.archivist_interaction_store import (
        create_archivist_offer,
    )

    try:
        offer = create_archivist_offer(
            game_id,
            archivist_account_id,
            body.recipient_account_id,
            body.offer_type,
        )
    except (ValueError, KeyError) as error:
        raise HTTPException(400, str(error))

    return {
        "ok": True,
        "offer": offer,
    }


# ---------------------------------------------------------------- final ballot

def _ballot_error(error):
    from lockin import membership
    if isinstance(error, membership.NotFound):
        return HTTPException(status_code=403, detail="This game is not assigned to your Archivist account.")
    return HTTPException(status_code=409, detail=str(error))


@router.get("/api/gm/archivist/games/{game_id}/final-ballot")
def get_final_ballot(game_id: str, request: Request):
    """How many ballots are locked. While sealed, never who voted for whom,
    and never any guess about the Archivist's stake."""
    _authorised_game(request, game_id)
    from lockin.ballot_store import final_ballot_status
    from lockin.motive_catalogue import MOTIVES
    try:
        status = final_ballot_status(game_id, _archivist_account_id(request))
    except Exception as error:
        raise _ballot_error(error)
    status["catalogue"] = [dict(key=k, label=v[0]) for k, v in MOTIVES.items()]
    return {"ok": True, "ballot": status}


@router.post("/api/gm/archivist/games/{game_id}/final-ballot/open")
def open_final_ballot_route(game_id: str, body: OpenFinalBallotRequest, request: Request):
    _authorised_game(request, game_id)
    from lockin.ballot_store import open_final_ballot
    from lockin.motive_catalogue import MOTIVES
    keys = body.motive_keys or list(MOTIVES)
    try:
        options = open_final_ballot(game_id, _archivist_account_id(request), keys)
    except Exception as error:
        raise _ballot_error(error)
    return {"ok": True, "options": options}


@router.post("/api/gm/archivist/games/{game_id}/final-ballot/unseal")
def unseal_final_ballot_route(game_id: str, request: Request):
    """Reveal the ballot against the sealed truth. The truth is read on the
    server; nothing the Archivist sends can change it."""
    _authorised_game(request, game_id)
    from game_store import read_game_json
    from lockin.archivist_scoring import killer_account
    from lockin.ballot_store import unseal_final_ballot
    truth = (read_game_json(game_id, "mystery.json", {}) or {}).get("truth") or {}
    try:
        result = unseal_final_ballot(
            game_id, _archivist_account_id(request),
            killer_account(game_id, truth.get("killer_id")), truth.get("motive"))
    except Exception as error:
        raise _ballot_error(error)
    return {"ok": True, "result": result}
