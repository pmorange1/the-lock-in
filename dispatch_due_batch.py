"""Pulls due drops into a copy-paste file. You send them by hand (WhatsApp has no safe automation)."""
import argparse
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import quote


def load_sent_ids(state_path="sent_drops.json"):
    p = Path(state_path)
    if not p.exists():
        return set()
    data = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return {str(x) for x in data}
    if isinstance(data, dict) and isinstance(data.get("sent_ids"), list):
        return {str(x) for x in data["sent_ids"]}
    return set()


def record_sent_ids(drop_ids, state_path="sent_drops.json"):
    updated = load_sent_ids(state_path) | {str(x) for x in drop_ids if x}
    Path(state_path).write_text(json.dumps({"updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                                            "sent_ids": sorted(updated)}, indent=2), encoding="utf-8")
    return updated


def _parse(cutoff):
    if isinstance(cutoff, datetime):
        return cutoff
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(cutoff.strip(), fmt)
        except ValueError:
            pass
    raise ValueError(f"Invalid cutoff {cutoff!r}. Use 'YYYY-MM-DD HH:MM'.")


def get_due_drops(cutoff, schedule_path="master_schedule.json", sent_ids=None):
    cut, sent = _parse(cutoff), sent_ids or set()
    schedule = json.loads(Path(schedule_path).read_text(encoding="utf-8"))
    due = [e for e in schedule if e.get("send_at") and e.get("id") not in sent
           and datetime.strptime(e["send_at"].strip(), "%Y-%m-%d %H:%M") <= cut]
    return sorted(due, key=lambda e: e["send_at"])


def wa_link(phone, message):
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    return f"https://wa.me/{digits}?text={quote(message)}" if digits else ""


def format_due_drops_text(due_path="due_now.json", out_path="due_now_formatted.txt"):
    drops = json.loads(Path(due_path).read_text(encoding="utf-8"))
    for d in drops:
        if d.get("dynamic"):
            from soft_pressure import dynamic_message
            d["message"] = dynamic_message(d["dynamic"], json.loads(Path("scenario.json").read_text(encoding="utf-8")))
    if not drops:
        Path(out_path).write_text("No due drops to send.", encoding="utf-8")
        return "No due drops to send."
    blocks = []
    for i, d in enumerate(drops, 1):
        msg = d.get("message", "").strip()
        if d.get("target_type") == "dm":
            target = f"DM -> {d.get('recipient_name', '')}" + (f" ({d['phone']})" if d.get("phone") else " (add phone in game_config.py)")
            link = wa_link(d.get("phone"), msg)
            extra = f"\nTap-to-send: {link}" if link else ""
        else:
            target, extra = "GROUP CHAT", ""
        blocks.append(f"=== DROP {i}  [ ] sent ===\nTime: {d.get('send_at')}\nTarget: {target}{extra}\n\n{msg}")
    text = "\n\n----------------------------------------\n\n".join(blocks)
    Path(out_path).write_text(text, encoding="utf-8")
    return text


def dispatch_due_batch(cutoff=None, schedule_path="master_schedule.json", state_path="sent_drops.json",
                       due_json_path="due_now.json", formatted_txt_path="due_now_formatted.txt", mark_as_sent=True):
    due = get_due_drops(cutoff if cutoff is not None else datetime.now(), schedule_path, load_sent_ids(state_path))
    Path(due_json_path).write_text(json.dumps(due, indent=2), encoding="utf-8")
    if mark_as_sent and due:
        record_sent_ids([d["id"] for d in due if d.get("id")], state_path)
    return due, format_due_drops_text(due_json_path, formatted_txt_path)


def upcoming(schedule_path="master_schedule.json", state_path="sent_drops.json", n=5):
    sent = load_sent_ids(state_path)
    sched = json.loads(Path(schedule_path).read_text(encoding="utf-8"))
    return [e for e in sched if e["id"] not in sent][:n]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Collect due drops for manual sending.")
    ap.add_argument("--cutoff", help="YYYY-MM-DD HH:MM (default: now)")
    ap.add_argument("--preview", action="store_true", help="Write the file but do NOT mark drops as sent")
    ap.add_argument("--next", action="store_true", help="List the next 5 unsent drops and exit")
    a = ap.parse_args()
    if a.next:
        for e in upcoming():
            print(f"{e['send_at']}  {e['target_type']:5} {e.get('recipient_name', 'GROUP'):15} {e['id']}")
    else:
        batch, _ = dispatch_due_batch(cutoff=a.cutoff, mark_as_sent=not a.preview)
        print(f"{len(batch)} drop(s) in due_now_formatted.txt" + (" (preview, not marked sent)." if a.preview else "; marked sent."))
