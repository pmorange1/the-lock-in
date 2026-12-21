
"""Pre-publication integrity checks for The Lock-In scenarios.

This module is deliberately independent of game_builder.py for now.
It validates generated scenario data and, when supplied, the files
that will be published with that scenario.
"""

import re
from collections import Counter

from roles import ROLE, ELIGIBLE_ARCHIVIST
from dossiers import render_dossier, role_parts
from archivist import render_archivist_file
from variations import METHODS, RELEASE_PLANS, HERRINGS
from evidence import build_door1, build_evidence


CASE_REQUIREMENTS = {
    "cotswolds": {
        "required_role": "kitty_thief",
        "bonus_key": "kitty_identified",
    },
    "chalet": {
        "required_role": "router",
        "bonus_key": "blackout_creator",
    },
    "offsite": {
        "required_role": "fraud_partner",
        "bonus_key": "fraud_partner_identified",
    },
    "wedding": {
        "required_role": None,
        "bonus_key": "vessel_switched",
    },
}

UNRESOLVED_TOKEN = re.compile(r"<<[a-z_0-9]+(?:\|(cap|upper))?>>")


def _check(condition, message, errors):
    if not condition:
        errors.append(message)


def _valid_clock_time(value):
    if not isinstance(value, str):
        return False

    match = re.fullmatch(r"(\d{2}):(\d{2})", value)

    if not match:
        return False

    hour, minute = map(int, match.groups())
    return 0 <= hour <= 23 and 0 <= minute <= 59


def _unresolved_tokens(text):
    return sorted(
        set(
            match.group(0)
            for match in UNRESOLVED_TOKEN.finditer(text or "")
        )
    )


def _expected_inner_pin_holders(scenario):
    """Calculate inner PIN holders independently of evidence.py."""
    variants = scenario["variants"]
    roles = set(scenario["ids"])

    holders = ["killer"]
    opener = variants.get("opener2")

    if opener and opener != "killer" and opener in roles:
        holders.append(opener)

    return holders


def _validate_reconstructed_door1(scenario, errors):
    """Rebuild Door 1 records and compare them with stored records."""
    door1_log = scenario.get("door1_log")
    door_passes = scenario.get("door_passes")

    if not isinstance(door1_log, list):
        return

    if not isinstance(door_passes, list):
        return

    try:
        expected_log, expected_passes = build_door1(
            scenario["ids"],
            scenario["variants"],
            set(scenario["ids"]),
        )

        _check(
            door1_log == expected_log,
            "Door 1 log entries do not match the scenario's actual access records.",
            errors,
        )

        _check(
            door_passes == expected_passes,
            "Door 1 pass records do not match the scenario's actual movements.",
            errors,
        )

    except Exception as exc:
        errors.append(
            f"Door 1 records could not be independently reconstructed: {exc}"
        )


def _validate_reconstructed_evidence(scenario, evidence, errors):
    """Compare stored public evidence with freshly generated evidence."""
    if not isinstance(evidence, list):
        return

    evidence_by_key = {
        item.get("key"): item
        for item in evidence
        if isinstance(item, dict)
    }

    try:
        expected_evidence = build_evidence(scenario)

        expected_by_key = {
            item.get("key"): item
            for item in expected_evidence
            if isinstance(item, dict)
        }

        _check(
            set(evidence_by_key) == set(expected_by_key),
            "Stored public evidence does not match the evidence generated from scenario facts.",
            errors,
        )

        evidence_fields = (
            "no",
            "day",
            "hour",
            "title",
            "text",
            "summary",
            "reliability",
            "truth",
        )

        for key, expected_item in expected_by_key.items():
            actual_item = evidence_by_key.get(key)

            if actual_item is None:
                continue

            for field in evidence_fields:
                _check(
                    actual_item.get(field) == expected_item.get(field),
                    (
                        f"The {key} evidence {field} does not match "
                        "the generated scenario facts."
                    ),
                    errors,
                )

    except Exception as exc:
        errors.append(
            f"Public evidence could not be independently reconstructed: {exc}"
        )


def _validate_private_scenario_facts(scenario, errors):
    """Validate private role relationships against the generated scenario."""

    ids = scenario["ids"]
    players = scenario["players"]
    extras = scenario.get("extras", {})
    archivist_role = scenario["archivist"]["role"]
    killer_role = "killer"

    name_to_role = {
        str(player.get("name") or "").strip(): role
        for role, player in players.items()
        if isinstance(player, dict)
    }

    # The Killer must know another role's genuine secret.
    killer_extra = extras.get("killer", {})
    knows = killer_extra.get("knows")

    _check(
        knows in ids and knows != killer_role,
        "The Killer's private knowledge target is invalid.",
        errors,
    )

    # Targets must be real players and cannot be the role holder,
    # the Killer or the Archivist.
    for role in ("blackmailer", "protector", "double_dealer"):
        if role not in ids:
            continue

        target = extras.get(role, {}).get("target")
        target_role = name_to_role.get(str(target or "").strip())

        _check(
            target_role is not None
            and target_role not in (role, killer_role, archivist_role),
            f"The {role} has an invalid private target.",
            errors,
        )

    # The Witness must receive a genuine two-person shortlist
    # containing the Killer and one other eligible investigator.
    if "witness" in ids:
        shortlist = extras.get("witness", {}).get("shortlist", [])

        valid_shortlist = (
            isinstance(shortlist, list)
            and len(shortlist) == 2
            and len(set(shortlist)) == 2
        )

        _check(
            valid_shortlist,
            "The Witness shortlist must contain exactly two different names.",
            errors,
        )

        if valid_shortlist:
            shortlist_roles = {
                name_to_role.get(str(name).strip())
                for name in shortlist
            }

            _check(
                killer_role in shortlist_roles
                and None not in shortlist_roles
                and archivist_role not in shortlist_roles
                and "witness" not in shortlist_roles,
                "The Witness shortlist does not contain the Killer and one eligible alternative.",
                errors,
            )

    # The Misinformed role must receive a false shortlist
    # that does not accidentally include the Killer.
    if "misinformed" in ids:
        shortlist = extras.get("misinformed", {}).get("shortlist", [])

        valid_shortlist = (
            isinstance(shortlist, list)
            and len(shortlist) == 2
            and len(set(shortlist)) == 2
        )

        _check(
            valid_shortlist,
            "The Misinformed shortlist must contain exactly two different names.",
            errors,
        )

        if valid_shortlist:
            shortlist_roles = {
                name_to_role.get(str(name).strip())
                for name in shortlist
            }

            _check(
                None not in shortlist_roles
                and killer_role not in shortlist_roles
                and archivist_role not in shortlist_roles
                and "misinformed" not in shortlist_roles,
                "The Misinformed shortlist contains an invalid or true Killer identification.",
                errors,
            )

    # Record Keeper pairs must identify two different real players
    # with the correct smart-lock IDs.
    if "record_keeper" in ids:
        pairs = extras.get("record_keeper", {}).get("pairs", [])

        valid_pairs = isinstance(pairs, list) and len(pairs) == 2

        _check(
            valid_pairs,
            "The Record Keeper must have exactly two private identity matches.",
            errors,
        )

        if valid_pairs:
            pair_roles = []

            for pair in pairs:
                if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                    errors.append(
                        "The Record Keeper contains an invalid identity match."
                    )
                    continue

                smart_id, name = pair
                matched_role = next(
                    (
                        role for role, assigned_id in ids.items()
                        if assigned_id == smart_id
                    ),
                    None,
                )

                _check(
                    matched_role is not None
                    and matched_role != "record_keeper"
                    and players.get(matched_role, {}).get("name") == name,
                    "A Record Keeper identity match does not match the actual player assignment.",
                    errors,
                )

                if matched_role is not None:
                    pair_roles.append(matched_role)

            _check(
                len(pair_roles) == 2
                and len(set(pair_roles)) == 2,
                "The Record Keeper identity matches are not two distinct players.",
                errors,
            )

    # The Fraud Partner shortlist must contain the Killer and
    # one other eligible investigator.
    if "fraud_partner" in ids:
        shortlist = extras.get("fraud_partner", {}).get("shortlist", [])

        valid_shortlist = (
            isinstance(shortlist, list)
            and len(shortlist) == 2
            and len(set(shortlist)) == 2
        )

        _check(
            valid_shortlist,
            "The Fraud Partner shortlist must contain exactly two different names.",
            errors,
        )

        if valid_shortlist:
            shortlist_roles = {
                name_to_role.get(str(name).strip())
                for name in shortlist
            }

            _check(
                killer_role in shortlist_roles
                and None not in shortlist_roles
                and archivist_role not in shortlist_roles
                and "fraud_partner" not in shortlist_roles,
                "The Fraud Partner shortlist does not contain the Killer and one eligible alternative.",
                errors,
            )

    # Door 2 access, Killer entry and exit must agree with
    # the actual roles and generated movement plan.
    variants = scenario["variants"]

    opener = variants.get("opener2")
    has_lock_specialist = "lock_specialist" in ids
    has_skimmer = "skimmer" in ids
    has_kitty = "kitty_thief" in ids

    expected_openers = (
        {"killer"}
        | ({"skimmer"} if has_skimmer else set())
        | ({"kitty_thief"} if has_kitty else set())
    )

    if has_lock_specialist:
        _check(
            opener in expected_openers,
            "Door 2 opener does not match the available roles.",
            errors,
        )
    else:
        _check(
            opener is None,
            "Door 2 has an opener despite there being no Lock Specialist.",
            errors,
        )

    scout = opener == "killer"

    if scout:
        expected_entry_time = "23:07"
    elif has_lock_specialist or not has_skimmer:
        expected_entry_time = "23:12"
    else:
        expected_entry_time = "23:13"

    _check(
        variants.get("entry_time") == expected_entry_time,
        "The Killer's entry time conflicts with the Door 2 opener and Door 1 cue.",
        errors,
    )

    expected_self_wedge = not has_lock_specialist and not has_skimmer

    _check(
        variants.get("self_wedge") is expected_self_wedge,
        "The Killer's self-wedge status conflicts with the available Door 1 cue roles.",
        errors,
    )

    expected_entry_method = (
        "coaster"
        if variants.get("coaster_owner") == "killer"
        else "hand_catch"
    )

    _check(
        variants.get("entry_method") == expected_entry_method,
        "The Killer's entry method conflicts with the coaster ownership.",
        errors,
    )

    expected_exit_mode = (
        "tailgate_kitty"
        if has_kitty
        else "wedge"
        if expected_entry_method == "coaster"
        else "tailgate_skimmer"
    )

    _check(
        variants.get("exit_mode") == expected_exit_mode,
        "The Killer's exit method conflicts with the available exit route.",
        errors,
    )



def validate_scenario(
    scenario,
    packets=None,
    master_file=None,
    intel_drops=None,
    schedule=None,
    assignments=None,
):
    """Return a list of specific validation failures.

    Optional generated files are checked when supplied. An empty list
    means that all checks performed by this validator passed.
    """

    errors = []

    if not isinstance(scenario, dict):
        return ["Scenario must be a dictionary."]

    ids = scenario.get("ids")
    players = scenario.get("players")
    variants = scenario.get("variants")
    archivist = scenario.get("archivist")
    case = scenario.get("case")
    bonus = scenario.get("bonus")
    evidence = scenario.get("evidence")

    _check(isinstance(ids, dict), "Scenario IDs are missing or invalid.", errors)
    _check(isinstance(players, dict), "Scenario players are missing or invalid.", errors)
    _check(isinstance(variants, dict), "Scenario variants are missing or invalid.", errors)
    _check(isinstance(archivist, dict), "Archivist data is missing or invalid.", errors)
    _check(isinstance(case, dict), "Case data is missing or invalid.", errors)
    _check(isinstance(bonus, dict), "Scenario bonus is missing or invalid.", errors)
    _check(isinstance(evidence, list), "Evidence must be a list.", errors)

    if not all(
        isinstance(x, dict)
        for x in (ids, players, variants, archivist, case, bonus)
    ):
        return errors

    roles = set(ids)
    case_id = case.get("id")

    # ------------------------------------------------------------
    # 1. Role and player structure
    # ------------------------------------------------------------

    _check(
        5 <= len(roles) <= 8,
        "A scenario must contain 5 to 8 total players, including the Archivist.",
        errors,
    )
    _check("killer" in roles, "The scenario has no Killer.", errors)
    _check(
        set(ids) == set(players),
        "Role assignments and player records do not contain the same roles.",
        errors,
    )
    _check(roles <= set(ROLE), "The scenario contains an unknown role.", errors)

    all_ids = list(ids.values())
    _check(
        len(all_ids) == len(set(all_ids)),
        "Smart-lock IDs are not unique.",
        errors,
    )

    expected_ids = {f"ID #{i}" for i in range(1, len(roles) + 1)}
    _check(
        set(all_ids) == expected_ids,
        "Smart-lock IDs do not form the expected complete sequence.",
        errors,
    )

    names = [
        str(player.get("name") or "").strip().casefold()
        for player in players.values()
        if isinstance(player, dict)
    ]
    _check(
        len(names) == len(roles),
        "One or more player records are invalid.",
        errors,
    )
    _check(all(names), "One or more players have no name.", errors)
    _check(
        len(names) == len(set(names)),
        "Player names are not unique.",
        errors,
    )

    _check(
        scenario.get("total") == len(roles),
        "Scenario total does not match its role count.",
        errors,
    )
    _check(
        scenario.get("voters") == len(roles) - 1,
        "Voter count does not exclude the Archivist correctly.",
        errors,
    )
    _check(
        scenario.get("majority") == (len(roles) - 1) // 2 + 1,
        "The majority threshold is incorrect.",
        errors,
    )

    # ------------------------------------------------------------
    # 2. Archivist assignment
    # ------------------------------------------------------------

    archivist_role = archivist.get("role")

    _check(
        archivist_role in roles,
        "The Archivist role is not present in the scenario.",
        errors,
    )
    _check(
        archivist_role in ELIGIBLE_ARCHIVIST,
        "The Archivist has been assigned a role that is not eligible.",
        errors,
    )

    if archivist_role in players:
        _check(
            players[archivist_role].get("name") == archivist.get("name"),
            "The Archivist name does not match their assigned player record.",
            errors,
        )

    _check(
        archivist.get("variant") in (
            "loyal",
            "corrupt",
            "chaotic",
            "self_interested",
            "vengeful",
        ),
        "The Archivist has an invalid agenda.",
        errors,
    )

    # ------------------------------------------------------------
    # 3. Mandatory case-specific bonus roles
    # ------------------------------------------------------------

    requirement = CASE_REQUIREMENTS.get(case_id)

    _check(
        requirement is not None,
        f"Unknown case ID: {case_id!r}.",
        errors,
    )

    if requirement:
        required_role = requirement["required_role"]

        _check(
            bonus.get("key") == requirement["bonus_key"],
            "The case bonus does not match the case's required bonus.",
            errors,
        )

        _check(
            not bonus.get("fallback"),
            "The generator substituted a fallback bonus for the case-specific bonus.",
            errors,
        )

        if required_role:
            _check(
                required_role in roles,
                f"The {case_id} case requires the {required_role} role.",
                errors,
            )
            _check(
                archivist_role != required_role,
                (
                    f"The required {required_role} bonus role "
                    "cannot be assigned to the Archivist."
                ),
                errors,
            )

        if case_id == "wedding":
            _check(
                case.get("vessel_switch") is True,
                "The Wedding case must retain its vessel-switch mechanic.",
                errors,
            )
            _check(
                variants.get("murder_method") == "glass_switch",
                "The Wedding case must use the switched-glass murder method.",
                errors,
            )

    # ------------------------------------------------------------
    # 4. Door access and timeline structure
    # ------------------------------------------------------------

    door_method = variants.get("door2_method")
    opener = variants.get("opener2")

    _check(
        door_method in ("pin", "lock"),
        "Door 2 has an invalid access method.",
        errors,
    )

    allowed_openers = {"killer"}

    if "skimmer" in roles:
        allowed_openers.add("skimmer")

    if "kitty_thief" in roles:
        allowed_openers.add("kitty_thief")

    if "lock_specialist" in roles:
        _check(
            opener in allowed_openers,
            "Door 2 opener is inconsistent with the roles in play.",
            errors,
        )
    else:
        _check(
            opener is None,
            "A Door 2 opener is assigned despite there being no Lock Specialist.",
            errors,
        )

    _check(
        variants.get("entry_method") in ("coaster", "hand_catch"),
        "The Killer has an invalid Door 1 entry method.",
        errors,
    )

    _check(
        variants.get("exit_mode") in (
            "tailgate_kitty",
            "tailgate_skimmer",
            "wedge",
        ),
        "The Killer has an invalid exit method.",
        errors,
    )

    _check(
        variants.get("entry_time") in ("23:07", "23:12", "23:13"),
        "The Killer entry time is invalid.",
        errors,
    )

    _check(
        variants.get("wifi_owner") in roles,
        "The Wi-Fi gap is assigned to a role that is not in the game.",
        errors,
    )

    _check(
        variants.get("coaster_owner") in roles,
        "The coaster is assigned to a role that is not in the game.",
        errors,
    )

    if "kitty_thief" in roles:
        allowed_glove_owners = {"kitty_thief", "killer"}

        if "router" in roles:
            allowed_glove_owners.add("router")

        _check(
            variants.get("glove_by") in allowed_glove_owners,
            "The glove evidence has an invalid owner.",
            errors,
        )
    else:
        _check(
            variants.get("glove_by") is None,
            "Glove evidence has an owner despite there being no Kitty Thief.",
            errors,
        )

    # ------------------------------------------------------------
    # 5. Door 1 logs and passes
    # ------------------------------------------------------------

    door1_log = scenario.get("door1_log")
    door_passes = scenario.get("door_passes")

    _check(
        isinstance(door1_log, list),
        "Door 1 log is missing or invalid.",
        errors,
    )
    _check(
        isinstance(door_passes, list),
        "Door 1 pass records are missing or invalid.",
        errors,
    )

    if isinstance(door1_log, list):
        for entry in door1_log:
            valid_entry = (
                isinstance(entry, dict)
                and entry.get("kind") in ("tap", "sys")
                and _valid_clock_time(entry.get("time"))
                and isinstance(entry.get("value"), str)
            )

            _check(
                valid_entry,
                "Door 1 contains an invalid log entry.",
                errors,
            )

            if isinstance(entry, dict) and entry.get("kind") == "tap":
                _check(
                    entry.get("value") in all_ids,
                    "Door 1 contains a tap from an unknown smart-lock ID.",
                    errors,
                )

        log_times = [
            entry["time"]
            for entry in door1_log
            if isinstance(entry, dict)
            and _valid_clock_time(entry.get("time"))
        ]

        _check(
            log_times == sorted(log_times),
            "Door 1 log entries are not in chronological order.",
            errors,
        )

    if isinstance(door_passes, list):
        for entry in door_passes:
            _check(
                isinstance(entry, dict)
                and _valid_clock_time(entry.get("time"))
                and isinstance(entry.get("people"), int)
                and not isinstance(entry.get("people"), bool)
                and entry.get("people", 0) >= 1
                and isinstance(entry.get("beeps"), int)
                and not isinstance(entry.get("beeps"), bool)
                and entry.get("beeps", -1) >= 0,
                "Door 1 contains an invalid pass record.",
                errors,
            )

        pass_times = [
            entry["time"]
            for entry in door_passes
            if isinstance(entry, dict)
            and _valid_clock_time(entry.get("time"))
        ]

        _check(
            pass_times == sorted(pass_times),
            "Door 1 pass records are not in chronological order.",
            errors,
        )

    _validate_reconstructed_door1(scenario, errors)

    # ------------------------------------------------------------
    # 6. PIN ownership and public Door 2 evidence
    # ------------------------------------------------------------

    if isinstance(evidence, list):
        door2_items = [
            item for item in evidence
            if isinstance(item, dict) and item.get("key") == "door2"
        ]

        _check(
            len(door2_items) == 1,
            "There must be exactly one Door 2 audit evidence item.",
            errors,
        )

        expected_inner_holders = _expected_inner_pin_holders(scenario)

        _check(
            all(holder in roles for holder in expected_inner_holders),
            "An inner PIN holder is assigned to a role that is not in the game.",
            errors,
        )

        host_holders = [
            role for role in ("keyholder", "lock_specialist")
            if role in roles
        ]

        _check(
            len(host_holders) == len(set(host_holders)),
            "The Host PIN holder list contains duplicates.",
            errors,
        )

        if len(door2_items) == 1:
            audit_text = door2_items[0].get("text")

            _check(
                isinstance(audit_text, str),
                "The Door 2 audit evidence has no valid text.",
                errors,
            )

            if isinstance(audit_text, str):
                reported_counts = re.findall(
                    r"issued to (\d+) IDs?",
                    audit_text,
                )

                _check(
                    len(reported_counts) == 2,
                    "The Door 2 audit must report exactly two PIN holder counts.",
                    errors,
                )

                if len(reported_counts) == 2:
                    _check(
                        int(reported_counts[0]) == len(host_holders),
                        "The Door 2 audit reports an incorrect Host PIN holder count.",
                        errors,
                    )

                    _check(
                        int(reported_counts[1]) == len(expected_inner_holders),
                        "The Door 2 audit reports an incorrect inner PIN holder count.",
                        errors,
                    )

    # ------------------------------------------------------------
    # 7. Evidence structure and release plan
    # ------------------------------------------------------------

    if isinstance(evidence, list):
        keys = [
            item.get("key")
            for item in evidence
            if isinstance(item, dict)
        ]

        _check(
            len(keys) == len(set(keys)),
            "Evidence contains duplicate keys.",
            errors,
        )

        required_evidence = {
            "door1",
            "door2",
            "tox",
            "coaster",
            "pins",
            "twist",
            "wifi",
            "draft",
        }

        if "kitty_thief" in roles:
            required_evidence.update({"glove", "envelope"})

        if scenario.get("red_herring"):
            required_evidence.add("herring")

        _check(
            required_evidence <= set(keys),
            "One or more required evidence items are missing.",
            errors,
        )

        allowed_evidence = required_evidence | {"herring"}

        if (scenario.get("features") or {}).get("clue_pool"):
            # Rotating extra clues (opt-in): exactly three, each tagged with its pool.
            pool_keys = {
                item.get("key") for item in evidence
                if isinstance(item, dict) and item.get("pool")
            }
            _check(
                len(pool_keys) == 3,
                "A rotating-clue game must have exactly three extra clues.",
                errors,
            )
            allowed_evidence = allowed_evidence | pool_keys

        _check(
            set(keys) <= allowed_evidence,
            "Evidence contains an unexpected item.",
            errors,
        )

        evidence_numbers = []

        for item in evidence:
            if not isinstance(item, dict):
                errors.append("An evidence item is not a dictionary.")
                continue

            _check(
                isinstance(item.get("day"), int)
                and not isinstance(item.get("day"), bool)
                and 2 <= item["day"] <= 4,
                f"Evidence {item.get('key')} has an invalid release day.",
                errors,
            )

            _check(
                _valid_clock_time(item.get("hour")),
                f"Evidence {item.get('key')} has an invalid release time.",
                errors,
            )

            number = item.get("no")

            _check(
                isinstance(number, int) and not isinstance(number, bool),
                f"Evidence {item.get('key')} has an invalid release number.",
                errors,
            )

            if isinstance(number, int) and not isinstance(number, bool):
                evidence_numbers.append(number)

            for field in ("title", "text", "summary", "truth"):
                _check(
                    isinstance(item.get(field), str)
                    and bool(item[field].strip()),
                    f"Evidence {item.get('key')} has missing or invalid {field}.",
                    errors,
                )

            _check(
                item.get("reliability") in (
                    "reliable",
                    "ambiguous",
                    "red herring",
                    "planted",
                ),
                f"Evidence {item.get('key')} has an invalid reliability classification.",
                errors,
            )

        _check(
            len(evidence_numbers) == len(evidence),
            "One or more evidence items have no valid release number.",
            errors,
        )

        _check(
            len(evidence_numbers) == len(set(evidence_numbers)),
            "Evidence release numbers are duplicated.",
            errors,
        )

        _check(
            set(evidence_numbers) == set(range(1, len(evidence) + 1)),
            "Evidence release numbers do not form a complete sequence.",
            errors,
        )

        # ------------------------------------------------------------
        # Evidence truth must match the underlying scenario
        # ------------------------------------------------------------

        evidence_by_key = {
            item.get("key"): item
            for item in evidence
            if isinstance(item, dict)
        }

        def check_evidence_truth(key, expected):
            item = evidence_by_key.get(key)

            if item is not None:
                _check(
                    item.get("truth") == expected,
                    f"The {key} evidence truth contradicts the scenario.",
                    errors,
                )

        check_evidence_truth(
            "door1",
            (
                "The log is accurate. Untapped passes "
                "(a second person on one tap, or a held door) "
                "do not show in it."
            ),
        )

        check_evidence_truth(
            "door2",
            "Door 2 method this run: "
            + (
                "both PINs at 23:14"
                if variants.get("door2_method") == "pin"
                else "the latch was left ajar from the 23:10 opening"
            ),
        )

        murder_method = variants.get("murder_method")

        if murder_method in METHODS:
            check_evidence_truth(
                "tox",
                METHODS[murder_method]["tox_summary"],
            )

        coaster_owner = variants.get("coaster_owner")

        if coaster_owner in ids:
            check_evidence_truth(
                "coaster",
                f"The coaster belongs to {ids[coaster_owner]} "
                f"({ROLE[coaster_owner]['name']}).",
            )

        check_evidence_truth(
            "pins",
            (
                "Both PINs came together at 23:14."
                if variants.get("door2_method") == "pin"
                else "The latch was left ajar by the 23:10 opening."
            ),
        )

        wifi_owner = variants.get("wifi_owner")

        if wifi_owner in ids:
            check_evidence_truth(
                "wifi",
                f"The Wi-Fi gap is {ids[wifi_owner]} ({wifi_owner}).",
            )

        motive = scenario.get("motive")

        if isinstance(motive, dict) and isinstance(motive.get("short"), str):
            check_evidence_truth(
                "draft",
                f"The draft points at the Killer's motive ({motive['short']}).",
            )

        if "kitty_thief" in roles:
            glove_by = variants.get("glove_by")

            if glove_by in ids:
                glove_truth = (
                    f"Gloves are {ids['kitty_thief']}'s; "
                    f"left by {ids[glove_by]} "
                    f"({ROLE[glove_by]['name']})."
                )

                check_evidence_truth("glove", glove_truth)

            check_evidence_truth(
                "envelope",
                "The envelope was swapped at 22:55.",
            )

        check_evidence_truth(
            "twist",
            "A true extra clue.",
        )

        red_herring = scenario.get("red_herring")

        if isinstance(red_herring, dict):
            herring_role = red_herring.get("role")
            herring_kind = red_herring.get("kind")

            if herring_role in ids and herring_kind in HERRINGS:
                expected_herring_truth = (
                    f"{ids[herring_role]} "
                    f"{HERRINGS[herring_kind]['why']}. Innocent."
                )

                check_evidence_truth(
                    "herring",
                    expected_herring_truth,
                )

        # Rebuild the entire evidence set from the scenario source data.
        _validate_reconstructed_evidence(scenario, evidence, errors)

    _check(
        scenario.get("release_plan") in RELEASE_PLANS,
        "The scenario has an invalid release plan.",
        errors,
    )

    _check(
        variants.get("murder_method") in METHODS,
        "The scenario has an invalid murder method.",
        errors,
    )

    # ------------------------------------------------------------
    # 8. Rendered dossiers and Archivist master file
    # ------------------------------------------------------------
    _validate_private_scenario_facts(scenario, errors)

    try:
        for role in roles:
            if role == archivist_role:
                continue

            dossier = render_dossier(role, scenario)
            timeline, secret, clues = role_parts(role, scenario)

            _check(
                isinstance(dossier, str) and bool(dossier.strip()),
                f"The {role} dossier is empty or invalid.",
                errors,
            )

            _check(
                not UNRESOLVED_TOKEN.search(dossier),
                f"The {role} dossier contains an unresolved case token.",
                errors,
            )

            _check(
                isinstance(timeline, list)
                and isinstance(secret, list)
                and isinstance(clues, list),
                f"The {role} private knowledge could not be reconstructed.",
                errors,
            )

            if role == "witness":
                witness_clue = " ".join(clues).casefold()

                _check(
                    "this clue is reliable" in witness_clue
                    and all(
                        str(name).casefold() in witness_clue
                        for name in scenario["extras"]["witness"]["shortlist"]
                    ),
                    "The Witness dossier does not contain the genuine shortlist clue.",
                    errors,
                )

            if role == "misinformed":
                false_clue = " ".join(clues).casefold()
                killer_name = str(
                    scenario["players"]["killer"]["name"]
                ).casefold()

                _check(
                    killer_name not in false_clue,
                    "The Misinformed role has accidentally been given the Killer's identity in their false clue.",
                    errors,
                )

    except Exception as exc:
        errors.append(f"A player dossier could not be rendered: {exc}")

    # ------------------------------------------------------------
    # 8a. Archivist master file must match the scenario exactly
    # ------------------------------------------------------------

    if master_file is not None:
        try:
            expected_master_file = render_archivist_file(scenario)

            _check(
                isinstance(master_file, str)
                and master_file == expected_master_file,
                (
                    "The Archivist master file does not exactly "
                    "match the generated scenario."
                ),
                errors,
            )

        except Exception as exc:
            errors.append(
                f"The Archivist master file could not be verified: {exc}"
            )

    # ------------------------------------------------------------
    # 9. Generated player packets
    # ------------------------------------------------------------

    if packets is not None:
        _check(
            isinstance(packets, list) and len(packets) == len(roles),
            "Player packets do not contain exactly one record per role.",
            errors,
        )

        if isinstance(packets, list):
            packet_roles = [
                p.get("role_key")
                for p in packets
                if isinstance(p, dict)
            ]

            _check(
                len(packet_roles) == len(roles)
                and set(packet_roles) == roles,
                "Player packets do not match the scenario role assignments.",
                errors,
            )

            for packet in packets:
                if not isinstance(packet, dict):
                    errors.append("A player packet is invalid.")
                    continue

                role = packet.get("role_key")
                if role in roles and role != archivist_role:
                    expected_dossier = render_dossier(role, scenario)

                    _check(
                        packet.get("dossier") == expected_dossier,
                        (
                            f"The {role} packet dossier does not exactly "
                            "match the scenario's generated private dossier."
                        ),
                        errors,
                    )

                _check(
                    packet.get("smart_lock_id") == ids.get(role),
                    f"The {role} packet has the wrong smart-lock ID.",
                    errors,
                )

                if role == archivist_role:
                    _check(
                        packet.get("dossier") is None,
                        "The Archivist must not receive an investigator dossier packet.",
                        errors,
                    )
                else:
                    dossier = packet.get("dossier")

                    _check(
                        isinstance(dossier, str)
                        and not UNRESOLVED_TOKEN.search(dossier),
                        (
                            f"The {role} packet is missing a rendered "
                            "dossier or contains an unresolved token."
                        ),
                        errors,
                    )

    # ------------------------------------------------------------
    # 10. Private intelligence recipients
    # ------------------------------------------------------------

    if intel_drops is not None:
        _check(
            isinstance(intel_drops, list),
            "Private intelligence drops must be a list.",
            errors,
        )

        if isinstance(intel_drops, list):
            investigator_names = {
                str(players[role].get("name", "")).strip().casefold()
                for role in roles
                if role != archivist_role
                and isinstance(players.get(role), dict)
            }

            received_counts = Counter()

            for drop in intel_drops:
                if not isinstance(drop, dict):
                    errors.append("A private intelligence drop is invalid.")
                    continue

                recipient = str(
                    drop.get("recipient_name") or ""
                ).strip().casefold()

                _check(
                    recipient in investigator_names,
                    (
                        "Private intelligence is addressed to someone "
                        "outside the investigator roster."
                    ),
                    errors,
                )

                if recipient in investigator_names:
                    received_counts[recipient] += 1

                message = drop.get("message")

                _check(
                    isinstance(message, str) and bool(message.strip()),
                    "A private intelligence drop has no valid message.",
                    errors,
                )

                if isinstance(message, str):
                    _check(
                        not UNRESOLVED_TOKEN.search(message),
                        "Private intelligence contains an unresolved case token.",
                        errors,
                    )

            for name in sorted(investigator_names):
                _check(
                    received_counts[name] >= 1,
                    f"Investigator {name!r} has no private intelligence.",
                    errors,
                )

    # ------------------------------------------------------------
    # 11. Account assignments
    # ------------------------------------------------------------

    if assignments is not None:
        _check(
            isinstance(assignments, list),
            "Player assignments must be a list.",
            errors,
        )

        if isinstance(assignments, list):
            assigned_roles = [
                a.get("role_key")
                for a in assignments
                if isinstance(a, dict)
            ]

            _check(
                len(assigned_roles) == len(roles)
                and set(assigned_roles) == roles,
                "Account assignments do not match the scenario roles.",
                errors,
            )

            account_ids = [
                str(a.get("account_id") or "")
                for a in assignments
                if isinstance(a, dict)
            ]

            _check(
                all(account_ids),
                "One or more account assignments have no account ID.",
                errors,
            )

            _check(
                len(account_ids) == len(set(account_ids)),
                "Account IDs are not unique within the game.",
                errors,
            )

    # ------------------------------------------------------------
    # 12. Release schedule
    # ------------------------------------------------------------

    if schedule is not None:
        _check(
            isinstance(schedule, list),
            "The release schedule must be a list.",
            errors,
        )

        if isinstance(schedule, list):
            send_times = [
                item.get("send_at")
                for item in schedule
                if isinstance(item, dict)
            ]

            _check(
                all(isinstance(value, str) for value in send_times),
                "One or more scheduled entries have an invalid send time.",
                errors,
            )

            if all(isinstance(value, str) for value in send_times):
                _check(
                    send_times == sorted(send_times),
                    "The release schedule is not sorted by send time.",
                    errors,
                )

            public_evidence_numbers = [
                item.get("evidence_no")
                for item in schedule
                if isinstance(item, dict)
                and item.get("evidence_no") is not None
            ]

            expected_numbers = [
                item.get("no")
                for item in evidence
                if isinstance(item, dict)
            ] if isinstance(evidence, list) else []

            _check(
                len(public_evidence_numbers)
                == len(set(public_evidence_numbers)),
                "The release schedule contains duplicate public evidence releases.",
                errors,
            )

            _check(
                Counter(public_evidence_numbers)
                == Counter(expected_numbers),
                (
                    "The release schedule does not contain every "
                    "public evidence item exactly once."
                ),
                errors,
            )

            investigator_names = {
                str(players[role].get("name", "")).casefold()
                for role in roles
                if role != archivist_role
                and isinstance(players.get(role), dict)
            }

            for item in schedule:
                if not isinstance(item, dict):
                    errors.append(
                        "The release schedule contains an invalid entry."
                    )
                    continue

                if item.get("target_type") == "dm":
                    recipient = str(
                        item.get("recipient_name") or ""
                    ).casefold()

                    _check(
                        recipient in investigator_names,
                        (
                            "A private scheduled message is addressed "
                            "outside the investigator roster."
                        ),
                        errors,
                    )

                    message = item.get("message")

                    _check(
                        isinstance(message, str),
                        "A scheduled private message has invalid content.",
                        errors,
                    )

                    if isinstance(message, str):
                        _check(
                            not UNRESOLVED_TOKEN.search(message),
                            (
                                "A scheduled private message contains "
                                "an unresolved case token."
                            ),
                            errors,
                        )

    return errors
