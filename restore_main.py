"""Write api/main.py from compressed PART shards (run at process start)."""
from pathlib import Path
import base64, zlib

def restore_main():
    parts = []
    root = Path(__file__).resolve().parent
    for i in range(6):
        ns = {}
        exec((root / f"mainz_{i}.py").read_text(encoding="utf-8"), ns)
        parts.append("".join(ns["PART"]))
    code = zlib.decompress(base64.b64decode("".join(parts)))
    target = root / "api" / "main.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.read_bytes() != code:
        target.write_bytes(code)
    return str(target)

if __name__ == "__main__":
    print(restore_main())
