"""Assembler for player_routes (hex zlib, 4-part)."""
from player_routes_p0 import PART as _P0
from player_routes_p1 import PART as _P1
from player_routes_p2 import PART as _P2
from player_routes_p3 import PART as _P3
import zlib, types
_CODE = zlib.decompress(bytes.fromhex(_P0 + _P1 + _P2 + _P3))
_mod = types.ModuleType("_impl")
exec(compile(_CODE, "player_routes_full.py", "exec"), _mod.__dict__)
register_player_routes = _mod.register_player_routes
