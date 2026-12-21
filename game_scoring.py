
"""Account-based final scoring for isolated Lock-In games."""

from account_store import (
    get_game_final_score_state,
    get_game_final_vote_overview,
    get_game_soft_pressure_state,
    list_game_final_votes,
)
from game_store import read_game_json
from score import BLANK, compute_scores, scoreboard


def calculate_game_final_scores(game_id):
    """Calculate final scores using only this game's saved data."""

    overview = get_game_final_vote_overview(game_id)

    if not overview["locked"]:
        raise ValueError("Final voting must be closed before scoring.")

    scenario = read_game_json(
        game_id,
        "scenario.json",
        default=None,
    )

    if not isinstance(scenario, dict):
        raise ValueError("The game scenario is unavailable.")

    players = scenario.get("players")
    ids = scenario.get("ids")
    archivist = scenario.get("archivist")

    if not isinstance(players, dict) or not isinstance(ids, dict):
        raise ValueError("The game roster is invalid.")

    if not isinstance(archivist, dict):
        raise ValueError("The Archivist details are unavailable.")

    archivist_role = archivist.get("role")

    if archivist_role not in ids:
        raise ValueError("The Archivist role is invalid.")

    voter_names = []

    for role in ids:
        if role == archivist_role:
            continue

        player = players.get(role)

        if not isinstance(player, dict):
            raise ValueError("A player record is missing.")

        name = player.get("name")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("A player name is invalid.")

        voter_names.append(name)

    if len(voter_names) != len(set(voter_names)):
        raise ValueError("Player names are not unique.")

    submissions = {
        name: dict(BLANK)
        for name in voter_names
    }

    saved_votes = list_game_final_votes(game_id)
    valid_names = set(voter_names)

    for ballot in saved_votes:
        name = ballot.get("player_name")
        payload = ballot.get("payload")

        if name not in valid_names:
            raise ValueError("A ballot belongs to an unknown player.")

        if not isinstance(payload, dict):
            raise ValueError("A saved ballot is invalid.")

        submissions[name].update(payload)

    soft_pressure = get_game_soft_pressure_state(game_id)
    commitments = soft_pressure.get("commitments", {})

    role_by_name = {
        player["name"]: role
        for role, player in players.items()
        if isinstance(player, dict)
        and isinstance(player.get("name"), str)
    }

    for name, choices in commitments.items():
        if name not in submissions or not isinstance(choices, dict):
            continue

        role = role_by_name.get(name)

        if role == "lookout" and choices.get("lookout_path"):
            submissions[name]["lookout_path"] = choices["lookout_path"]

        if role == "double_dealer" and choices.get("double_dealer"):
            submissions[name]["choice"] = choices["double_dealer"].upper()

    score_state = get_game_final_score_state(game_id)

    sheet = {
        "submissions": submissions,
        "group": score_state["group"],
        "overrides": score_state["overrides"],
    }

    from challenges import shields_for_game  # empty unless the game has challenges on
    results, meta = compute_scores(scenario, sheet, shields=shields_for_game(scenario, game_id))
    score_text = scoreboard(scenario, results, meta)

    return {
        "ok": True,
        "game_id": game_id,
        "submitted_ballots": overview["submitted"],
        "total_voters": len(voter_names),
        "scores": results,
        "meta": meta,
        "score_text": score_text,
    }
