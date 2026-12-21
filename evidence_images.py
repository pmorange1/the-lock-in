"""Pick the photo for each clue on the player Evidence board.

Each clue type (evidence.py key) has its own image. Drop a file into
web/player/images/evidence/ named after the key (door1.jpg, tox.png, ...)
or with one of the descriptive names below, and it is used automatically.
Until then the clue falls back to the closest existing stock photo.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

EVIDENCE_DIR = Path(__file__).resolve().parent / "web" / "player" / "images" / "evidence"
URL = "/player/images/evidence/"
EXTS = (".jpg", ".jpeg", ".png", ".webp")

# clue key -> (preferred file names, stock fallback)
CLUE_IMAGES: dict[str, tuple[tuple[str, ...], str]] = {
    "door1":    (("door1", "Door-1-logs", "Lock-in-log"), "Access-logs.jpg"),
    "door2":    (("door2", "Door-2-blackout"), "Corridor.jpg"),
    "tox":      (("tox", "Toxicology"), "Pocket-notebook.jpg"),
    "coaster":  (("coaster", "Silicone-coaster"), "Brass-key.jpg"),
    "glove":    (("glove", "Torn-glove"), "Brass-key.jpg"),
    "envelope": (("envelope", "Cash-envelope"), "Handwritten-letter.jpg"),
    "pins":     (("pins", "PIN-cards"), "Access-logs.jpg"),
    "twist":    (("twist", "Twist-clue"), "Garden-path.jpg"),
    "wifi":     (("wifi", "Wifi-logs"), "Desk-telephone.jpg"),
    "draft":    (("draft", "Unsent-draft"), "Handwritten-letter.jpg"),
    "herring":  (("herring", "Red-herring"), "Garden-path.jpg"),
    # rotating clue pool (clue_pool.py)
    "motion":     (("motion", "Motion-sensor"), "Corridor.jpg"),
    "campower":   (("campower", "Camera-log"), "Access-logs.jpg"),
    "calllog":    (("calllog", "Call-log"), "Desk-telephone.jpg"),
    "bartab":     (("bartab", "Bar-tablet"), "Access-logs.jpg"),
    "giftphotos": (("giftphotos", "Gift-photos"), "Handwritten-letter.jpg"),
}
KIND_FALLBACK = {
    "log": "Access-logs.jpg",
    "photo": "Corridor.jpg",
    "note": "Handwritten-letter.jpg",
    "object": "Brass-key.jpg",
    "print": "Pocket-notebook.jpg",
}
SECRET_NAMES = ("top-secret", "Top-secret", "private")


@lru_cache(maxsize=256)
def _find(name: str) -> str | None:
    for ext in EXTS:
        if (EVIDENCE_DIR / f"{name}{ext}").exists():
            return URL + f"{name}{ext}"
    return None


def secret_image() -> str | None:
    """Cover image for sealed private files, if one has been added."""
    for n in SECRET_NAMES:
        hit = _find(n)
        if hit:
            return hit
    return None


def resolve_evidence_image(key: str, kind: str, explicit: str | None = None) -> str | None:
    if explicit:
        return explicit
    names, stock = CLUE_IMAGES.get(key or "", ((), None))
    for n in names:
        hit = _find(n)
        if hit:
            return hit
    pick = stock or KIND_FALLBACK.get(kind)
    return URL + pick if pick and (EVIDENCE_DIR / pick).exists() else None
