"""Assembler for player_routes (multi-line b64, 8-part)."""
from player_routes_p0 import PART as _P0
from player_routes_p1 import PART as _P1
from player_routes_p2 import PART as _P2
from player_routes_p3 import PART as _P3
from player_routes_p4 import PART as _P4
from player_routes_p5 import PART as _P5
from player_routes_p6 import PART as _P6
from player_routes_p7 import PART as _P7
import base64, types
_CODE = base64.b64decode("".join(_P0) + "".join(_P1) + "".join(_P2) + "".join(_P3) + "".join(_P4) + "".join(_P5) + "".join(_P6) + "".join(_P7)).decode()
_mod = types.ModuleType("_impl")
exec(compile(_CODE, "player_routes_full.py", "exec"), _mod.__dict__)
register_player_routes = _mod.register_player_routes
message_catalog = getattr(_mod, "message_catalog", None)
