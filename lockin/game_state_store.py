
"""Locked, versioned JSON state for one game (shared by the v2 stores)."""

from contextlib import contextmanager
from copy import deepcopy
import fcntl
from threading import RLock

from game_store import game_file, read_game_json, write_game_json

_LOCK = RLock()


class StateStoreError(ValueError):
    pass


@contextmanager
def game_state(game_id, filename, version, empty):
    """Yield one game's state; save it if the block changed it.

    The file lock serialises processes, the RLock serialises threads. A state
    file from another game or schema version is refused rather than guessed.
    """
    with _LOCK:
        lock_path = game_file(game_id, filename + ".lock")
        with lock_path.open("a", encoding="utf-8") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                state = read_game_json(game_id, filename)
                if state is None:
                    state = dict(deepcopy(empty), version=version, game_id=str(game_id))
                if (
                    not isinstance(state, dict)
                    or state.get("game_id") != str(game_id)
                    or state.get("version") != version
                ):
                    raise StateStoreError(f"{filename} is invalid for this game.")
                before = deepcopy(state)
                yield state
                if state != before:
                    write_game_json(game_id, filename, state)
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
