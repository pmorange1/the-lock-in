"""Assemble player_routes from zlib+b64 PART shards."""
from prz_0 import PART as _P0
from prz_1 import PART as _P1
from prz_2 import PART as _P2
from prz_3 import PART as _P3
import base64, zlib, types
_CODE = zlib.decompress(base64.b64decode("".join(_P0)+"".join(_P1)+"".join(_P2)+"".join(_P3))).decode()
_mod = types.ModuleType("_impl")
exec(compile(_CODE, "player_routes_full.py", "exec"), _mod.__dict__)
register_player_routes = _mod.register_player_routes
message_catalog = getattr(_mod, "message_catalog", None)
