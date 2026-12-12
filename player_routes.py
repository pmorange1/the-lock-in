"""Assembler for player_routes (base64 zlib, multi-line)."""
from player_routes_p0 import PART as _P0
from player_routes_p1 import PART as _P1
import zlib, base64, types
def _join(p):
    return "".join(p) if isinstance(p, (tuple, list)) else p
_CODE = zlib.decompress(base64.b64decode(_join(_P0) + _join(_P1)))
_mod = types.ModuleType("_impl")
exec(compile(_CODE, "player_routes_full.py", "exec"), _mod.__dict__)
register_player_routes = _mod.register_player_routes
