"""Assemble compressed player app.js source."""
from paz_p0 import PART as _P0
from paz_p1 import PART as _P1
from paz_p2 import PART as _P2
from paz_p3 import PART as _P3
import base64, zlib
_CODE = zlib.decompress(base64.b64decode("".join(_P0)+"".join(_P1)+"".join(_P2)+"".join(_P3))).decode()
def get_player_app_js() -> str:
    return _CODE
