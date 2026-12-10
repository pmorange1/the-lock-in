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

ONELINE = {
    "killer": "Poisoned <<victim>>. Keep entry method, motive, and identity hidden.",
    "router": "Cut the camera for twelve minutes off-script.",
    "lock_specialist": "Helped open Door 2 at 23:10 without a clean reason to be downstairs.",
    "lookout": "Watched the hallway all night and can count who passed.",
    "keyholder": "Held a key PIN—and handed or traded it away.",
    "kitty_thief": "Swapped the main cash for newspaper.",
    "skimmer": "Skimmed a smaller cut and hid the trail.",
    "fraud_partner": "Helped <<victim>> build a file against someone—and suspect who it targeted.",
    "blackmailer": "Holding leverage over another guest to buy silence.",
    "witness": "Caught a key movement, but only saw part of it.",
    "misinformed": "Certain of what you saw—and likely wrong.",
    "record_keeper": "Logging everyone's movements quietly all weekend.",
    "rumourmonger": "Can plant one piece of public hearsay and watch it spread.",
    "frame_artist": "Can make an innocent object look like physical proof.",
    "protector": "Quietly shielding one guest from the accusation.",
    "chaos_agent": "Win when the final vote splinters or misses.",
    "double_dealer": "Made two conflicting promises—only one can hold.",
}
for _k, _v in ONELINE.items():
    ROLE[_k]["oneline"] = _v
