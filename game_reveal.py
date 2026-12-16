
"""Day 5 reveal generation for isolated account-based games."""

from build_day5_reveal import render_reveal
from game_scoring import calculate_game_final_scores
from game_store import read_game_json


def build_game_day5_reveal(game_id, soft_pressure_state=None):
    """Build a final reveal from this game's own data without publishing it."""

    if soft_pressure_state is None:
        soft_pressure_state = {}

    if not isinstance(soft_pressure_state, dict):
        raise ValueError("The game's soft-pressure state is invalid.")

    scenario = read_game_json(
        game_id,
        "scenario.json",
        default=None,
    )

    if not isinstance(scenario, dict):
        raise ValueError("The game scenario is unavailable.")

    # Explicit state prevents reading the shared legacy soft_pressure.json.
    reveal_text = render_reveal(
        scenario,
        soft_pressure_state=soft_pressure_state,
    )

    scoring = calculate_game_final_scores(game_id)
    score_text = scoring.get("score_text")

    if not isinstance(score_text, str) or not score_text.strip():
        raise ValueError("The final scorecard could not be generated.")

    published_message = (
        reveal_text.rstrip()
        + "\n\n*FINAL SCORES*\n\n"
        + score_text.strip()
    )

    return {
        "ok": True,
        "game_id": game_id,
        "submitted_ballots": scoring["submitted_ballots"],
        "total_voters": scoring["total_voters"],
        "scores": scoring["scores"],
        "meta": scoring["meta"],
        "reveal_text": reveal_text,
        "score_text": score_text,
        "published_message": published_message,
    }
