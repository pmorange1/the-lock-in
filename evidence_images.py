"""Evidence exhibit image paths for the player board."""
KEY_IMAGE = {
    "door1": "/player/images/evidence/Door-1-logs.jpg",
    "door2": "/player/images/evidence/Door-2-blackout.jpg",
    "tox": "/player/images/evidence/Toxicology.jpg",
    "coaster": "/player/images/evidence/Silicone-coaster.jpg",
    "glove": "/player/images/evidence/Torn-glove.jpg",
    "envelope": "/player/images/evidence/Cash-envelope.jpg",
    "pins": "/player/images/evidence/PIN-cards.jpg",
    "twist": "/player/images/evidence/Twist-clue.jpg",
    "wifi": "/player/images/evidence/Wifi-logs.jpg",
    "draft": "/player/images/evidence/Unsent-draft.jpg",
    "access": "/player/images/evidence/Access-logs.jpg",
    "phone": "/player/images/evidence/Desk-telephone.jpg",
    "log": "/player/images/evidence/Lock-in-log.jpg",
}
NUM_IMAGE = {
    1: KEY_IMAGE["door1"],
    2: KEY_IMAGE["door2"],
    3: KEY_IMAGE["tox"],
    4: KEY_IMAGE["coaster"],
    5: KEY_IMAGE["glove"],
    6: KEY_IMAGE["envelope"],
    7: KEY_IMAGE["pins"],
    8: KEY_IMAGE["twist"],
    9: KEY_IMAGE["wifi"],
    10: KEY_IMAGE["draft"],
}
KIND_IMAGE = {
    "log": "/player/images/evidence/Access-logs.jpg",
    "photo": "/player/images/evidence/Corridor.jpg",
    "note": "/player/images/evidence/Handwritten-letter.jpg",
    "object": "/player/images/evidence/Brass-key.jpg",
    "print": "/player/images/evidence/Pocket-notebook.jpg",
    "private": "/player/images/evidence/top-secret.jpg",
    "find": "/player/images/evidence/top-secret.jpg",
}
PRIVATE_IMAGE = "/player/images/evidence/top-secret.jpg"

def resolve_evidence_image(e: dict, kind: str):
    if e.get("image"):
        return e["image"]
    key = (e.get("key") or e.get("id") or "").split("-")[0]
    if key in KEY_IMAGE:
        return KEY_IMAGE[key]
    src = (e.get("source") or e.get("reliability") or "").lower()
    if src in ("private", "find"):
        return PRIVATE_IMAGE
    title = (e.get("title") or "").lower()
    if "access" in title or "door 1" in title or "smart-lock" in title:
        return KEY_IMAGE["door1"]
    if "telephone" in title or "phone" in title:
        return KEY_IMAGE["phone"]
    if "lock-in log" in title or "clipboard" in title:
        return KEY_IMAGE["log"]
    if e.get("no") in NUM_IMAGE:
        return NUM_IMAGE[e["no"]]
    return KIND_IMAGE.get(kind)
