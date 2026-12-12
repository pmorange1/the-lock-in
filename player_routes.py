"""player_routes restored from base64 chunks."""
from player_routes_c0 import PARTS as _0
from player_routes_c1 import PARTS as _1
from player_routes_c2 import PARTS as _2
from player_routes_c3 import PARTS as _3
import base64, types
_CODE = base64.b64decode("".join(_0 + _1 + _2 + _3)).decode("utf-8")
_mod = types.ModuleType("_impl")
exec(compile(_CODE, "player_routes.py", "exec"), _mod.__dict__)
register_player_routes = _mod.register_player_routes
