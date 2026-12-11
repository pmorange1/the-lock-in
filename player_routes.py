"""Assembler for compressed module."""
from player_routes_p0 import PART as _P0
from player_routes_p1 import PART as _P1
from player_routes_p2 import PART as _P2
import zlib, base64, types
_CODE = zlib.decompress(base64.b64decode(_P0 + _P1 + _P2))
_mod = types.ModuleType("_impl")
exec(compile(_CODE, "player_routes_restore.py", "exec"), _mod.__dict__)
register_player_routes = _mod.register_player_routes
