"""Assemble compressed player app.js (10-part)."""
from paz10_0 import PART as _P0
from paz10_1 import PART as _P1
from paz10_2 import PART as _P2
from paz10_3 import PART as _P3
from paz10_4 import PART as _P4
from paz10_5 import PART as _P5
from paz10_6 import PART as _P6
from paz10_7 import PART as _P7
from paz10_8 import PART as _P8
from paz10_9 import PART as _P9
import base64, zlib
_CODE = zlib.decompress(base64.b64decode("".join(_P0)+"".join(_P1)+"".join(_P2)+"".join(_P3)+"".join(_P4)+"".join(_P5)+"".join(_P6)+"".join(_P7)+"".join(_P8)+"".join(_P9))).decode()
def get_player_app_js() -> str:
    return _CODE
