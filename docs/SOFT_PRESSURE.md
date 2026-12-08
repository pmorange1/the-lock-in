# Soft pressure (DESIGN_LOCK section 5)

No eliminations. Two public moments create accountability.

## Day 3: Top Suspects Declaration
- 17:00 drop opens it. Every investigator posts their top two suspects before 20:30.
- You record each declaration: `python soft_pressure.py suspects "Name" "Suspect A" "Suspect B"`.
- The 20:30 drop is filled at send time with every pair and the most-named players. Day 5 reveal shows who named the Killer early.

## Day 4: Evidence Challenge
- 17:00 drop lists every public evidence item as E1...En (plus any Frame Artist addendum, added automatically).
- Each investigator DMs you one number: the item they trust least. Record it: `python soft_pressure.py challenge "Name" 4`.
- The 20:30 drop shows the tally. The Archivist may comment but need not confirm or deny.
- The Day 5 reveal states whether the group was right (reliable / red herring / planted).

## Tools
`python soft_pressure.py evidence` lists the numbered items. `python soft_pressure.py recap suspects|challenge` previews the drops.
