"""Write api/main.py from compressed PART shards (run at process start)."""
from pathlib import Path
import base64
import sys
import zlib


def restore_main():
    parts = []
    root = Path(__file__).resolve().parent
    for i in range(6):
        path = root / f"mainz_{i}.py"
        if not path.exists():
            raise FileNotFoundError(f"missing shard {path.name} — cannot restore api/main.py")
        ns = {}
        exec(path.read_text(encoding="utf-8"), ns)
        if "PART" not in ns:
            raise RuntimeError(f"{path.name} has no PART")
        parts.append("".join(ns["PART"]))
    try:
        code = zlib.decompress(base64.b64decode("".join(parts)))
    except Exception as e:
        raise RuntimeError(
            "mainz_* shards failed to decompress — api/main.py not restored"
        ) from e
    target = root / "api" / "main.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.read_bytes() != code:
        target.write_bytes(code)
        print(f"restore_main: wrote {target} ({len(code)} bytes)", file=sys.stderr)
    return str(target)


if __name__ == "__main__":
    print(restore_main())
