"""Private dossiers, private knowledge and intel leads for every role, built from one scenario."""
from abilities import ability_lines
from evidence import WIFI_WINDOWS, nest_counts, zero_tap_roles
from roles import CATEGORY, ROLE
from skin import sk

WIFI_REASON = {
    "killer": "switched phone to airplane mode while downstairs",
    "lock_specialist": "toggled Wi-Fi off because the <<camera_app>> kept pinging while checking the camera",
    "skimmer": "airplane mode so the <<stash>> trip left no phone trace",
    "kitty_thief": "airplane mode to stay silent behind the <<hide>>",
    "router": "joined <<victim>>'s laptop hotspot for the file transfer",
}
SCORE_LINE = ("*HOW YOU SCORE:* +2 you vote for the correct Killer | +1 your secret stays hidden | +1 the majority names the Killer | "
              "+2 your special objective | +1 scenario bonus.")
SCORE_KILLER = ("*HOW YOU SCORE:* +3 you are not named by the majority | +2 the group never works out how you got in | "
                "+1 your motive stays hidden | +1 scenario bonus.")
EXCUSE = "a banging pipe and a damp/burning smell"


def wifi_window(s):
    return WIFI_WINDOWS[s["variants"]["wifi_owner"]]


def _wifi(role, s):
    v = s["variants"]
    a, b = WIFI_WINDOWS[role]
    if v["wifi_owner"] != role:
        return "• Your phone stayed on Wi-Fi the whole time (the <<inner_short>> mesh extender kept it connected)." if role == "killer" else None
    return {
        "killer": f"• You switched your phone to airplane mode at {a} and back on at {b}.",
        "lock_specialist": f"• Your phone dropped off the upstairs Wi-Fi from {a} to {b}: you toggled Wi-Fi off because the <<camera_app>> kept pinging while you checked the camera.",
        "skimmer": f"• Your phone was in airplane mode from {a} to {b} so the <<stash>> trip left no phone trace.",
        "kitty_thief": f"• Your phone was in airplane mode from {a} to {b} to stay silent behind the <<hide>>.",
        "router": f"• Your phone left the upstairs Wi-Fi from {a} to {b} because you joined <<victim>>'s laptop hotspot for the transfer.",
    }[role]


def secret_text(role, s):
    """A role's personal secret, without computing its clues (so targets can refer to each other)."""
    sec = ROLE[role]["secret"]
    if role == "killer":
        sec = s["motive"]["secret"]
    elif role == "keyholder":
        sec = ("You traded <<pin_host>> (<<pin_host_code>>) to delete a <<leverage>>." if s["variants"]["door2_method"] == "pin"
               else "You handed your <<pin_host>> (<<pin_host_code>>) to someone who should not have had it.")
    if "{target}" in sec:
        sec = sec.replace("{target}", s["extras"][role]["target"])
    return sec


def _third(sec):
    return sec.replace("You ", "they ", 1).replace(" your ", " their ").replace("You", "they")


def coaster_witness(s):
    I, v, pr = s["ids"], s["variants"], set(s["ids"])
    o = v["coaster_owner"]
    upstairs = next((r for r in ("lookout", "witness", "keyholder", "record_keeper") if r in pr), None)
    if o == "killer":
        if "skimmer" in pr and v["cue_role"] != "skimmer":
            return "skimmer", ("• Spotted a folded black silicone coaster wedged under Door 1's bottom hinge as you left at " + v["skimmer_out"] +
                               "; it was not there when you came in at 23:06.")
        return upstairs, f"• You noticed a folded black silicone coaster wedged under Door 1's bottom hinge around {v['entry_time']}; it was not there earlier."
    if o == "kitty_thief":
        return upstairs, f"• At 23:20 you saw {I['kitty_thief']} crouch by Door 1's frame on the way up the stairs, but not what they left there."
    if o == "lock_specialist":
        return v["opener2"], f"• At 23:08 you saw {I['lock_specialist']} prop Door 1 with a folded black silicone coaster; it was kicked aside by 23:11."
    w = next((r for r in ("lock_specialist", "kitty_thief") if r in pr), None)
    if w == "lock_specialist":
        return w, f"• At 23:07 a folded black silicone coaster was propping Door 1 open and {I['skimmer']} was just ahead of you."
    return w, f"• At 23:06 you saw {I['skimmer']} propping Door 1 with a folded black silicone coaster."


def role_parts(role, s):
    """Return (timeline, secret, clues) bullet lists for one role."""
    I, v, pr, X = s["ids"], s["variants"], set(s["ids"]), s["extras"]
    has = pr.__contains__
    pin = v["door2_method"] == "pin"
    scout = v["opener2"] == "killer"
    tl, clues = [], []
    case_switch = bool(s["case"].get("vessel_switch"))

    if role == "killer":
        out = f"; {I['keyholder']} walked out on your tap" if (has("keyholder") and pin and v["decoy"] == "keyholder") else ""
        if pin and has("keyholder"):
            tl.append(f"• You hold <<pin_inner>> (<<pin_inner_code>>) and got <<pin_host>> (<<pin_host_code>>) from {I['keyholder']} at 23:03 in the <<hall_short>> (Door 1 tap in 23:01, out 23:04{out}).")
        else:
            tl.append("• You tapped Door 1 at 23:01 and out at 23:04 after checking the <<hall_short>> and Door 2's keypad. You hold <<pin_inner>> (<<pin_inner_code>>)" + (" but never needed it." if not pin else "."))
        tl.append(_wifi("killer", s))
        cr = v["cue_role"]
        if cr == "lock_specialist":
            cue = f"{I['lock_specialist']} tapped {'into' if scout else 'out of'} Door 1 at {'23:07' if scout else '23:12'}"
        elif cr == "skimmer":
            cue = f"{I['skimmer']} tapped out of Door 1 at 23:13"
        else:
            cue = None
        if cue is None:
            tl.append("• As you left at 23:04 you wedged Door 1 with a folded black silicone coaster, so you could slip back in at 23:12 untapped. You left it behind when you rushed out.")
        else:
            tl.append(f"• After {cue}, you " + ("wedged Door 1 with a folded black silicone coaster for a zero-tap entry, and left it behind when you rushed out."
                      if v["entry_method"] == "coaster" else "caught the door by hand before its 3-second auto-lock and slipped in behind them: zero-tap entry, no tool, no trace."))
        if scout:
            tl.append(f"• You hid in the <<hall_short>>. At 23:10 you joined {I['lock_specialist']} with a false banging-pipe excuse and typed <<pin_inner>> (<<pin_inner_code>>) beside their <<pin_host>> (<<pin_host_code>>) to scout the <<inner_short>>. <<victim>>, still on <<his>> call, waved you both off. You stayed hidden when they tapped out at 23:12.")
        tl.append("• You unlocked Door 2 at 23:14 using both PINs." if pin else
                  "• At 23:14 you found Door 2 ajar (its latch had not re-seated after the 23:10 opening) and walked in without touching the keypad.")
        tl.append("• You swapped <<victim>>'s <<drink>> for an identical glass you had already dosed with concentrated <<poison>>, and took the original away." if case_switch else
                  "• You dosed <<victim>>'s <<drink>> glass with concentrated <<poison>> (the clean 22:58 <<vessel>> was never touched).")
        if v["exit_mode"] == "tailgate_kitty":
            tl.append(f"• You exited Door 1 behind {I['kitty_thief']} at 23:20.")
        elif v["exit_mode"] == "wedge":
            tl.append("• You left through the still-wedged door at 23:20.")
        else:
            tl.append(f"• You slipped out behind {I['skimmer']}'s tap at 23:20.")
        if has("kitty_thief"):
            tl.append(f"• You wore black nitrile gloves lifted from {I['kitty_thief']}'s coat at 22:35 and left a torn finger under the <<sofa>> on purpose to frame them." if v["glove_by"] == "killer"
                      else "• You wore your own black nitrile gloves for the dosing and took them away with you.")
        k = X["killer"]["knows"]
        clues.append(f"• <<victim>> kept private notes about {I[k]}: {_third(secret_text(k, s))}")
        if has("kitty_thief") and v["glove_by"] != "killer":
            clues.append(f"• A torn black nitrile glove finger matching {I['kitty_thief']}'s gloves was left under the <<sofa>>. You did not leave it.")
        if v["coaster_owner"] != "killer":
            clues.append("• The silicone coaster found near Door 1 is not yours.")

    elif role == "router":
        tl += ["• Zero Door 1 taps; upstairs 22:30–23:40.",
               "• At 23:05 you pressed the router reset pinhole with a paperclip to blind the <<camera>> while transferring files from <<victim>>'s laptop."]
        tl.append(_wifi("router", s))
        if has("kitty_thief"):
            tl.append(f"• At 22:40 you slipped a small brown dropper bottle into {I['kitty_thief']}'s coat pocket in the <<coat_room>> as a prank.")
            if v["glove_by"] == "router":
                tl.append(f"• At 21:40, before the <<lockin>>, you lifted a spare nitrile glove from {I['kitty_thief']}'s coat, tore off a finger and tucked it under the <<sofa>> while helping set up.")
        if has("lock_specialist"):
            clues.append(("• Door 2 keystrokes were slow (two typists) at 23:10 vs. rapid (0.35s apart, one person) at 23:14." if pin
                          else "• Door 2 keystrokes were slow (two typists) at 23:10, and there were no keystrokes at all at 23:14.")
                         if v["opener2"] else "• Door 2 keystrokes at 23:10 were slow (one typist)" + (" and rapid (0.35s apart) at 23:14." if pin else ", and there were none at 23:14."))
        elif pin:
            clues.append("• Door 2 keystrokes at 23:14 were rapid (0.35s apart, one person).")
        n, t = nest_counts(s)
        clues.append(f"• <<sensor_name>> detected {n} people in the <<hall_noun>> between 23:10 and 23:15 despite only {t} matching Door 1 entry taps.")

    elif role == "lock_specialist":
        tl.append("• You hold <<pin_host>> (<<pin_host_code>>) as the house technician.")
        tl.append(f"• You followed {I['skimmer']} through Door 1 at 23:06 on their tap, so your only tap is the 23:12 exit. You went down to check the offline camera."
                  if v["decoy"] == "lock_specialist" else "• You tapped Door 1 at 23:07 during the blackout to check the offline camera.")
        o = v["opener2"]
        if o:
            tl.append(f"• {I[o]} reported {EXCUSE}. You typed <<pin_host>> (<<pin_host_code>>) while {I[o]} typed <<pin_inner>> (<<pin_inner_code>>) to open Door 2 at 23:10. <<victim>>, on a call, waved you off; you tapped out at 23:12.")
        else:
            tl.append(f"• You reported {EXCUSE} to yourself and typed both PINs yourself (you also hold the inner override) to open Door 2 at 23:10. <<victim>>, on a call, waved you off; you tapped out at 23:12.")
        if not pin:
            tl[-1] += " As you left, Door 2's latch caught on its strike plate and did not fully re-seat; you did not notice."
        tl.append(_wifi("lock_specialist", s))
        if v["coaster_owner"] == "lock_specialist":
            tl.append("• At 23:08 you propped Door 1 open with your folded black silicone coaster to listen for the pipe noise, kicked it aside at 23:11 and forgot it.")
        clues.append("• Door 2 logged two blackout unlocks: 23:10 (6s) and 23:14 (9s)." if pin else "• Door 2's latch has been sticking all weekend; it does not always re-seat after a quick open.")
        if has("router") and has("kitty_thief"):
            clues.append(f"• Saw {I['router']} slip a small brown dropper bottle into {I['kitty_thief']}'s coat pocket in the <<coat_room>> at 22:40.")

    elif role == "kitty_thief":
        tl.append("• You tapped Door 1 at 22:50 with an empty tote bag, swapped the <<cash>> <<cash_name>> envelope for cut-up newspaper at 22:55 while <<victim>> stepped out, and hid behind the <<hide>> in the <<hall_short>> through the 23:05–23:17 blackout.")
        k2 = v["opener2"] == "kitty_thief"
        if k2:
            tl.append(f"• You hold <<pin_inner>> (<<pin_inner_code>>). At 23:08 you stepped out, reported {EXCUSE}, and typed <<pin_inner>> (<<pin_inner_code>>) while {I['lock_specialist']} typed <<pin_host>> (<<pin_host_code>>) to open Door 2 at 23:10.")
        tl.append("• You tapped out of Door 1 at 23:20.")
        tl.append(_wifi("kitty_thief", s))
        if v["coaster_owner"] == "kitty_thief":
            tl.append("• On your way out at 23:20 you left a folded black silicone coaster against Door 1's frame as misdirection.")
        tl.append("• You wore black nitrile gloves for the swap; one finger tore on the sofa edge and you never noticed." if v["glove_by"] == "kitty_thief"
                  else "• You wore black nitrile gloves for the swap and kept a spare pair in your coat; you haven't checked them since 22:30.")
        clues.append(f"• The decoy envelope held strips from <<newspaper>>, which {I['killer']} brought on <<trip>>.")
        if has("lock_specialist") and not k2:
            o = v["opener2"]
            clues.append(f"• Heard {I['lock_specialist']} and {I[o]} speaking quietly near Door 2 at 23:08 before keypad beeps at 23:10." if o
                         else f"• Heard {I['lock_specialist']} muttering to themselves near Door 2 at 23:08 before keypad beeps at 23:10.")
        elif k2:
            clues.append(f"• Saw {I['skimmer']} come out of the <<stash>> at 23:09 stuffing something into a jacket pocket." if has("skimmer") else "• Nobody else was near Door 2 at 23:09.")
        else:
            clues.append("• At 23:13 you heard a single set of footsteps pass your hiding place, then Door 2 " + ("beep and unlock." if pin else "click open without a keypad sound."))

    elif role == "keyholder":
        tl.append("• You hold <<pin_host>> (<<pin_host_code>>).")
        if pin:
            out = f" on {I['killer']}'s tap (you did not tap out)" if v["decoy"] == "keyholder" else ""
            tl.append(f"• You tapped Door 1 at 23:02, handed <<pin_host>> (<<pin_host_code>>) to {I['killer']} in the <<hall_short>> in exchange for deleting a <<leverage>> of you criticizing the group, and left at 23:04{out}.")
            tl.append("• Upstairs from 23:05 to 23:40.")
        else:
            tl.append(f"• You gave your <<pin_host>> (<<pin_host_code>>) to {I['lock_specialist']} upstairs at 22:45 (they said they needed to check the <<inner_short>> thermostat). You stayed upstairs all evening and never touched Door 1.")
        clues.append("• <<victim>>'s 22:58 <<drink_plain>> batch <<vessel>> upstairs was clean; the poison went into the glass after 23:10.")
        if has("router"):
            clues.append(f"• Saw {I['router']} crouched by the hallway router cabinet with a paperclip at 22:45.")

    elif role == "lookout":
        tl.append("• You stood in the upstairs hallway from 22:30 to 23:40, watching Door 1 and timing everything. You never touched Door 1.")
        for p in s["door_passes"]:
            if p["people"] != p["beeps"]:
                tl.append(f"• At {p['time']} Door 1 " + (f"beeped once but {p['people']} people crossed." if p["beeps"] else "opened with no beep at all (held by something)."))
        clues.append("• You can count door openings and beeps for any time you ask about, but you never saw faces.")

    elif role == "fraud_partner":
        a, b = X["fraud_partner"]["shortlist"]
        tl.append("• You were upstairs all evening, 22:30–23:40.")
        tl.append("• You helped <<victim>> pull together the file <<victim>> planned to use against one of the guests (<<fraud_detail>>).")
        clues.append(f"• <<victim>> never said whose secret the file was about. You think it was either {a} or {b}.")

    elif role == "blackmailer":
        t = X["blackmailer"]["target"]
        tl.append(f"• You hold a <<leverage>> of {t} criticizing the group, and used it at 21:30 to make them promise to vouch for where you were that evening. You were upstairs all evening.")
        tr = next(r for r in s["players"] if s["players"][r]["name"] == t)
        clues.append(f"• You know {t}'s secret: " + secret_text(tr, s))

    elif role == "witness":
        a, b = X["witness"]["shortlist"]
        tl.append("• You were upstairs 22:30–23:40, snooping near the hallway.")
        clues.append(f"• At {v['entry_time']} Door 1 beeped once but two shapes crossed it; one slipped through untapped and you only saw their back: it was either {a} or {b}. This clue is reliable.")

    elif role == "misinformed":
        a, b = X["misinformed"]["shortlist"]
        tl.append("• You were upstairs 22:30–23:40.")
        clues.append(f"• At {v['entry_time']} Door 1 beeped once but two shapes crossed it; one slipped through untapped and you only saw their back: it was either {a} or {b}. (You believe this is certain.)")

    elif role == "record_keeper":
        tl.append("• You were upstairs 22:30–23:40, writing everything down.")
        clues += [f"• Your notes confirm: {i} is {nm}." for i, nm in X["record_keeper"]["pairs"]]

    elif role == "rumourmonger":
        tl.append("• You were upstairs 22:30–23:40, listening more than talking.")
        clues.append("• You may introduce one piece of public hearsay on a day of your choice (see your ability).")

    elif role == "frame_artist":
        tl.append("• You were upstairs 22:30–23:40 with your kit: a torn glove finger, a folded coaster, a brown dropper bottle and a keycard.")
        clues.append("• You may plant one piece of false physical evidence (see your ability).")

    elif role == "protector":
        t = X["protector"]["target"]
        tl.append(f"• You are secretly protecting {t}. You were upstairs 22:30–23:40.")
        tr = next(r for r in s["players"] if s["players"][r]["name"] == t)
        clues.append(f"• You know what {t} is hiding: " + secret_text(tr, s))

    elif role == "chaos_agent":
        tl.append("• You were upstairs 22:30–23:40.")
        from archivist import suspicion_scores
        sc = suspicion_scores(s)
        ar = s["archivist"]["role"]
        picks = sorted([r for r in s["ids"] if r not in ("killer", ar, "chaos_agent")], key=lambda r: -sc[r])[:2]
        clues.append("• Chaos kit (true): " + " and ".join(f"{s['players'][r]['name']} looks suspicious because of the public evidence" for r in picks) + ".")

    elif role == "double_dealer":
        t = X["double_dealer"]["target"]
        tl.append("• You were upstairs 22:30–23:40.")
        tl.append(f"• Objective A: the group names the true Killer. Objective B: {t} receives the most votes. They conflict unless {t} is the Killer. Declare A or B in your final submission.")

    elif role == "skimmer":
        first = (f"{I['lock_specialist']} followed you through on your tap" if v["decoy"] == "lock_specialist" else f"ran into {I['lock_specialist']} at 23:07") if has("lock_specialist") else "you saw nobody else"
        tl.append(f"• You tapped Door 1 at 23:06 to retrieve <<skim>> of skimmed <<skim_source>> from the <<stash>> during the blackout ({first}).")
        if has("lock_specialist"):
            tl.append((f"• You used a banging-pipe excuse and typed <<pin_inner>> (<<pin_inner_code>>) with {I['lock_specialist']}'s <<pin_host>> (<<pin_host_code>>) to open Door 2 at 23:10." if v["opener2"] == "skimmer"
                       else "• You did not touch Door 2."))
        tl.append(f"• You tapped out at {v['skimmer_out']}" + (" (you waited out the blackout)." if v["skimmer_out"] == "23:20" else "."))
        tl.append(_wifi("skimmer", s))
        if v["coaster_owner"] == "skimmer":
            tl.append("• At 23:06 you propped Door 1 with your folded black silicone coaster so you could bolt back quickly, and forgot it.")
        clues.append(f"• {I['killer']}'s half-drunk wine glass sat untouched upstairs from 23:13 to 23:21 (you heard).")
    tl = [x for x in tl if x]
    w_role, w_text = coaster_witness(s)
    if role == w_role:
        clues.append(w_text)
    return tl, [f"• {secret_text(role, s)}"], clues


def render_dossier(role, s):
    I = s["ids"]
    tl, secret, clues = role_parts(role, s)
    name = ROLE[role]["name"]
    head = "*YOUR SECRET ROLE:* THE KILLER" if role == "killer" else f"*YOUR SECRET ROLE:* {name.upper()} ({CATEGORY[role]})"
    want = ROLE[role]["objective"]
    ab = ability_lines(role)
    text = (f"{head}\n*YOUR PRIVATE SMART-LOCK ID:* {I[role]} *(keep private unless you choose to reveal it)*\n\n"
            f"*IN ONE LINE:* {ROLE[role]['oneline']}\n*WHAT YOU WANT:* {want}\n\n"
            "*WHAT YOU KNOW:*\n" + ("\n".join(clues) if clues else "• Nothing beyond what you saw.") + "\n\n"
            "*WHAT YOU DID:*\n" + "\n".join(tl) + "\n\n*YOUR SECRET:*\n" + "\n".join(secret) + "\n\n")
    if ab:
        text += "*YOUR ABILITIES:* (usable from Day 2; results are system-true unless stated)\n" + "\n".join(ab) + "\n\n"
    text += (f"{s['archivist']['name']} (the Archivist) holds the full file but may be loyal, corrupt, chaotic, self-interested or vengeful. "
             "Treat their word as testimony, not evidence.\n\n") + (SCORE_KILLER if role == "killer" else SCORE_LINE)
    return sk(text, s)


def intel_leads(s):
    I, v, pr = s["ids"], s["variants"], set(s["ids"])
    L = [("TIMELINE TRACE", f"{I['killer']}'s half-drunk wine glass sat untouched in the kitchen from 23:13 to 23:21."),
         ("TIMELINE TRACE", f"{I['killer']} was overheard {s['motive']['hint']} earlier today."),
         ("SIDE-CRIME LEAD", f"{I['killer']} brought <<newspaper>> on <<trip>>.")]
    if "skimmer" in pr:
        L.append(("SIDE-CRIME LEAD", f"{I['skimmer']} was seen near the <<stash>> during the blackout."))
    if "kitty_thief" in pr:
        L.append(("TIMELINE TRACE", f"{I['kitty_thief']} went down to <<lower>> at 22:50 carrying an empty tote bag."))
        if "router" in pr:
            L.append(("SIDE-CRIME LEAD", f"A small brown dropper bottle was tucked into {I['kitty_thief']}'s coat pocket before dinner."))
    if "keyholder" in pr and v["door2_method"] == "pin":
        L.append(("TIMELINE TRACE", f"{I['keyholder']} was in the <<hall_short>> between 23:02 and 23:04 with at least one other person."))
    if "lock_specialist" in pr:
        L.append(("TIMELINE TRACE", f"{I['lock_specialist']} went down to check the offline camera and was waved off by <<victim>> on <<his>> call."))
    if "router" in pr:
        L.append(("TIMELINE TRACE", f"{I['router']} was crouched by the hallway router cabinet with a paperclip at 22:45."))
    for r in zero_tap_roles(s):
        if r != "router":
            L.append(("TIMELINE TRACE", f"{I[r]} stayed upstairs from 22:30 to 23:40 and never touched Door 1."))
    out = []
    for cat, text in L:
        who = next(r for r, i in I.items() if i in text)
        out.append(dict(category=cat, role=who, text=sk(text, s)))
    return out
