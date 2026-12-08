"""Edit this file once; every other script reads it."""

# Phone numbers in +44... format. Leave blank to skip tap-to-send WhatsApp links.
PLAYERS = [
    {"name": "Sophie Bowell", "phone": ""},
    {"name": "Georgie Hanks", "phone": ""},
    {"name": "Sam Alexander", "phone": ""},
    {"name": "Laura Smith", "phone": ""},
    {"name": "Pip Orange", "phone": ""},
    {"name": "Ben Jones", "phone": ""},
]

# The game master plays the Archivist. The Archivist is also the character who
# skimmed the GBP 1,200 Airbnb deposit (the "skimmer" role).
ARCHIVIST_NAME = "Pip Orange"

# Day 1 (YYYY-MM-DD). Day 1 starts with the 09:30 briefing.
START_DATE = "2026-12-07"

# Questions each player may ask the Archivist per day during office hours (Days 2-4).
OFFICE_HOURS_QUESTIONS = 2

# Player count: list the Archivist plus 4 to 7 other players above (5 to 8 players in total).
# Roles are drawn to fit the count (see docs/GENERATION_RULES.md).

# A personal secret counts as exposed when at least this many OTHER players correctly name it in their final submission.
EXPOSURE_THRESHOLD = 2
