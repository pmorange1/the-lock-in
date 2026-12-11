"""Assembler for compressed abilities module."""
from abilities_p0 import PART as _P0
from abilities_p1 import PART as _P1
import zlib, base64, types
_CODE = zlib.decompress(base64.b64decode(_P0 + _P1))
_mod = types.ModuleType("_impl")
exec(compile(_CODE, "abilities_restore.py", "exec"), _mod.__dict__)
for _k,_v in list(_mod.__dict__.items()):
    if not _k.startswith("_"):
        globals()[_k]=_v
