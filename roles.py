"""The role pool for The Lock-In (design lock section 3). Text may contain <<tokens>>."""

ACCESS = ["router", "lock_specialist", "lookout", "keyholder"]
FINANCIAL = ["kitty_thief", "skimmer", "fraud_partner", "blackmailer"]
INFO = ["witness", "misinformed", "record_keeper", "rumourmonger"]
WILD = ["frame_artist", "protector", "chaos_agent", "double_dealer"]
NOISE = {"frame_artist", "rumourmonger", "misinformed", "chaos_agent"}
# The Archivist holds one of these (random each game), so their secret and footprint vary.
ELIGIBLE_ARCHIVIST = {"router", "lock_specialist", "lookout", "keyholder", "kitty_thief", "skimmer", "fraud_partner", "blackmailer"}
CATEGORY = {**{r: "access" for r in ACCESS}, **{r: "financial" for r in FINANCIAL},
            **{r: "information" for r in INFO}, **{r: "wildcard" for r in WILD}, "killer": "killer"}

ROLE = {
    "killer": dict(name="The Killer", blurb="Administered the poison.",
                   objective="The group never works out how you got into the inner room (your method stays secret). Separately, you score for not being named by the final majority, and for keeping your motive hidden.",
                   secret="{motive}"),
    "router": dict(name="Router", blurb="Created a camera / Wi-Fi blackout window.",
                   objective="Your involvement in the blackout stays hidden, or is understood only in a way that does not lead to you being named as Killer.",
                   secret="You manually reset the router at 23:05 during a file transfer."),
    "lock_specialist": dict(name="Lock Specialist", blurb="Opened, or enabled opening of, the inner door under special conditions.",
                   objective="The group does not correctly reconstruct how the inner door was opened at the critical time, or correctly reconstructs it but does not name you as Killer.",
                   secret="You entered <<lower>> during the blackout and helped open Door 2 at 23:10."),
    "lookout": dict(name="Lookout", blurb="Watched the hallway; holds accurate private timing knowledge.",
                   objective="State PRIVATE or SHARED in your final submission. PRIVATE scores if your secret stays hidden (fewer than two players expose you); SHARED scores if the majority names the Killer. No choice stated means no points.",
                   secret="You were not really watching for the group: you slipped away to take a private call you have told nobody about."),
    "keyholder": dict(name="Keyholder", blurb="Legitimately held one PIN and may have shared it.",
                   objective="The fact that you shared or misused a PIN is not publicly exposed.",
                   secret="You shared or misused your <<pin_host>> (<<pin_host_code>>)."),
    "kitty_thief": dict(name="Kitty Thief", blurb="Took the main cash and replaced it with newspaper.",
                   objective="The group does not correctly identify you as the person who took the main cash.",
                   secret="You took the <<cash>> <<cash_name>> and swapped it for newspaper."),
    "skimmer": dict(name="Skimmer", blurb="Took a smaller amount from the deposit / float.",
                   objective="Your smaller theft remains hidden until the final reveal (or never).",
                   secret="You skimmed <<skim>> from <<skim_source>> and retrieved it during the blackout."),
    "fraud_partner": dict(name="Fraud Partner", blurb="Knew about or helped with the victim's financial exposure.",
                   objective="Your knowledge of or involvement in the financial exposure is not publicly exposed.",
                   secret="You helped <<victim>> assemble the file <<victim>> planned to use against one of the guests, and told no one."),
    "blackmailer": dict(name="Blackmailer", blurb="Used leverage (screenshot, voice note, etc.) on someone else.",
                   objective="Your leverage over another player is not revealed.",
                   secret="You hold a <<leverage>> of {target} and used it to make them cover for you."),
    "witness": dict(name="Witness", blurb="Saw one critical movement; has a reliable private clue.",
                   objective="The final majority names the Killer. Your clue is real: get it used.",
                   secret="You were somewhere you should not have been when you saw it: snooping in <<victim>>'s room."),
    "misinformed": dict(name="Misinformed", blurb="Receives a credible but false private clue and believes it.",
                   objective="Your final vote is for neither of the two names in your clue. Work out in time that your certainty is misplaced.",
                   secret="You got your clue by reading someone's private messages, and you will not admit it."),
    "record_keeper": dict(name="Record Keeper", blurb="Holds a partial log or note that others lack.",
                   objective="The final majority names the Killer while your note-taking stays secret (fewer than two players expose you).",
                   secret="You have been quietly logging everyone's movements all weekend."),
    "rumourmonger": dict(name="Rumourmonger", blurb="May introduce one piece of public hearsay on a chosen day.",
                   objective="You successfully introduce hearsay that influences at least one player's final vote.",
                   secret="You started last night's gossip about the <<pot_label>>."),
    "frame_artist": dict(name="Frame Artist", blurb="Can plant one piece of false physical evidence.",
                   objective="The planted false evidence receives serious consideration (at least two players treat it as real).",
                   secret="You brought a kit of fake evidence to <<venue>>."),
    "protector": dict(name="Protector", blurb="Secretly trying to keep one specific player from being accused.",
                   objective="Your protected target is not named as the Killer in the final majority vote.",
                   secret="You promised {target} you would keep them out of trouble."),
    "chaos_agent": dict(name="Chaos Agent", blurb="Scores if the final vote is split or clearly wrong.",
                   objective="The final vote is split (no clear majority) or the majority is incorrect.",
                   secret="You want the group to fail and have told nobody."),
    "double_dealer": dict(name="Double-Dealer", blurb="Has two conflicting personal objectives and must choose.",
                   objective="You achieve exactly one of your two conflicting objectives and the other fails. State your choice in your final submission.",
                   secret="You made two incompatible promises and have told nobody about either."),
}


ONELINE = {'killer': 'You poisoned <<victim>>. Nobody must work out how, or why.', 'router': 'You cut the camera for twelve minutes, and you were not supposed to.', 'lock_specialist': 'You helped open the inner door at 23:10, and you were not meant to be down there.', 'lookout': 'You watched the hallway all night and you can count who went through.', 'keyholder': 'You hold a key PIN, and you let it go.', 'kitty_thief': 'You stole the money and swapped it for newspaper.', 'skimmer': 'You quietly took a smaller amount and you are hiding it.', 'fraud_partner': 'You helped <<victim>> build a file against someone, and you think you know who.', 'blackmailer': 'You are holding something over another guest.', 'witness': 'You saw something important, but only part of it.', 'misinformed': 'You are certain you saw who did it. You are wrong.', 'record_keeper': 'You keep notes nobody knows about.', 'rumourmonger': 'You can start one rumour and watch it spread.', 'frame_artist': 'You can make one thing look guilty that is not.', 'protector': 'You are quietly keeping one person out of trouble.', 'chaos_agent': 'You want the final vote to be a mess.', 'double_dealer': 'You made two promises you cannot both keep.'}
for _k, _v in ONELINE.items():
    ROLE[_k]["oneline"] = _v
