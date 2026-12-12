"""Player routes — load full implementation from player_routes_full.py."""
from pathlib import Path
import types

_code = (Path(__file__).resolve().parent / "player_routes_full.py").read_text(encoding="utf-8")
_mod = types.ModuleType("_player_routes_impl")
exec(compile(_code, "player_routes_full.py", "exec"), _mod.__dict__)
register_player_routes = _mod.register_player_routes
message_catalog = getattr(_mod, "message_catalog", None)
