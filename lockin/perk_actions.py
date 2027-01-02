
"""Perk and counter effects tied to prepared House routes (Game Bible 11.3).

Perk           Effect                                    Counter
Information    an extra prepared clue, now               Challenge: ask for a second source
Influence      ask the House to look into a subject      Deflect: narrow it to a prepared sub-route
Discovery      unlock a prepared clue, object or         Conceal: delay that release
               history at the next House opening
Protection     shield your own personal information      Expose: open a legitimate route, so the
               from a prepared House disclosure          disclosure goes ahead

Everything a perk can release is prepared before publication, so no perk can
invent material. Every effect lasts a fixed number of days, counters cannot be
countered, and at game end every pending release goes out: nothing is
permanently suppressed. Checks run before any ledger changes, so a refused
action never consumes a perk.
"""

from copy import deepcopy

from .evidence import EvidenceError
from .perks import MAX_DURATION_DAYS, MAX_GAME_DAY, PerkError

ROUTE_PERKS = {"information", "influence", "discovery"}


def _days(value, label="Duration"):
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or not 1 <= value <= MAX_DURATION_DAYS
    ):
        raise PerkError(f"{label} must be between 1 and {MAX_DURATION_DAYS} days.")
    return value


class PerkActionService:
    """routes: {route_id: {"perk", "evidence_id", "eligible"?, "narrower"?,
                           "second_source"?, "duration_days"?}}
    disclosures: {disclosure_id: {"subject", "evidence_id", "release_day",
                                  "essential"?}}
    """

    def __init__(self, perk_ledger, evidence_ledger, routes=None, disclosures=None):
        self.perks = perk_ledger
        self.evidence = evidence_ledger
        self.routes = self._valid_routes(routes or {})
        self.disclosures = {}
        self.releases = []
        for disclosure_id, item in (disclosures or {}).items():
            self._add_disclosure(disclosure_id, item)

    # ---- setup -----------------------------------------------------------

    def _valid_routes(self, routes):
        for route_id, route in routes.items():
            if route.get("perk") not in ROUTE_PERKS:
                raise PerkError(f"Route {route_id} has no valid perk.")
            if route.get("evidence_id") not in self.evidence.evidence:
                raise PerkError(f"Route {route_id} needs prepared evidence.")
            for narrower in route.get("narrower", ()):
                target = routes.get(narrower)
                if not target or target.get("perk") != "influence" or narrower == route_id:
                    raise PerkError(f"Route {route_id} has an invalid narrower route.")
            second = route.get("second_source")
            if second is not None and second not in self.evidence.evidence:
                raise PerkError(f"Route {route_id} has an unknown second source.")
        return deepcopy(routes)

    def _add_disclosure(self, disclosure_id, item):
        if item.get("evidence_id") not in self.evidence.evidence:
            raise PerkError(f"Disclosure {disclosure_id} needs prepared evidence.")
        day = item.get("release_day")
        if not self.perks._valid_day(day):
            raise PerkError(f"Disclosure {disclosure_id} needs a release day.")
        self.disclosures[disclosure_id] = dict(
            item, original_day=day, shield=None, released=False,
        )

    # ---- helpers ---------------------------------------------------------

    def _require(self, guest, perk, day):
        if self.perks.held.get(guest) != perk:
            raise PerkError(f"{perk.capitalize()} perk required.")
        if not self.perks._valid_day(day):
            raise PerkError("A valid game day from 1 to 5 is required.")

    def _route(self, route_id, perk, guest):
        route = self.routes.get(route_id)
        if route is None or route["perk"] != perk:
            raise PerkError("No prepared route matches this perk.")
        eligible = route.get("eligible")
        if eligible is not None and guest not in eligible:
            raise PerkError("No prepared route matches this perk.")
        return route

    def _active_effect(self, effect_id, perk, day):
        effect = next((e for e in self.perks.active if e["id"] == effect_id), None)
        if (
            effect is None
            or effect["perk"] != perk
            or effect["until_day"] <= day
            or effect["countered_by"] is not None
        ):
            raise PerkError("This counter does not answer an active effect.")
        return effect

    def _pending(self, effect_id):
        return next(
            r for r in self.releases
            if r["effect_id"] == effect_id and not r["released"]
        )

    def _use_then(self, guest, use_kwargs, action):
        """Use the held perk, run action; on failure give the perk back."""
        perk = self.perks.held[guest]
        effect = self.perks.use(guest, **use_kwargs)
        try:
            return action(effect)
        except PerkError:
            self.perks.held[guest] = perk
            self.perks.used.remove(effect)
            if effect in self.perks.active:
                self.perks.active.remove(effect)
            if "against" in effect:
                target = next(e for e in self.perks.active + self.perks.used
                              if e["id"] == effect["against"])
                target["countered_by"] = None
            raise

    def _release(self, evidence_id, guest, day, via):
        try:
            return self.evidence.release_to(evidence_id, guest, day, via)
        except EvidenceError as error:
            raise PerkError(str(error)) from error

    # ---- Information / Challenge ----------------------------------------

    def receive_clue(self, guest, route_id, day):
        self._require(guest, "information", day)
        route = self._route(route_id, "information", guest)
        return self._use_then(
            guest,
            dict(target=f"route:{route_id}", day=day,
                 duration_days=route.get("duration_days", 1)),
            lambda effect: self._release(route["evidence_id"], guest, day,
                                         f"perk:{effect['id']}"),
        )

    def request_second_source(self, guest, effect_id, day):
        """Challenge: the clue stays; a second source or check is requested."""
        self._require(guest, "challenge", day)
        effect = self._active_effect(effect_id, "information", day)
        route = self.routes[effect["target"].split(":", 1)[1]]
        def action(_counter):
            if route.get("second_source"):
                for person in (guest, effect["guest"]):
                    self._release(route["second_source"], person, day,
                                  f"counter:{effect_id}")
            self.evidence.evidence[route["evidence_id"]]["provenance"].append(
                {"event": "second_source_requested", "by": guest, "day": day}
            )
            return effect

        return self._use_then(guest, dict(day=day, against=effect_id), action)

    # ---- Influence / Deflect --------------------------------------------

    def request_investigation(self, guest, route_id, day):
        self._require(guest, "influence", day)
        route = self._route(route_id, "influence", guest)
        effect = self.perks.use(
            guest, target=f"route:{route_id}", day=day,
            duration_days=route.get("duration_days", 1),
        )
        release = dict(
            effect_id=effect["id"], kind="investigation", guest=guest,
            route_id=route_id, evidence_id=route["evidence_id"],
            release_day=effect["until_day"], released=False, history=[],
        )
        self.releases.append(release)
        return release

    def narrow_investigation(self, guest, effect_id, narrower_route_id, day):
        """Deflect: swap to a narrower prepared route; the request still runs."""
        self._require(guest, "deflect", day)
        self._active_effect(effect_id, "influence", day)
        release = self._pending(effect_id)
        if narrower_route_id not in self.routes[release["route_id"]].get("narrower", ()):
            raise PerkError("That is not a prepared narrower route.")
        self.perks.use(guest, day=day, against=effect_id)
        release["history"].append(dict(event="narrowed", by=guest, day=day,
                                       from_route=release["route_id"]))
        release["route_id"] = narrower_route_id
        release["evidence_id"] = self.routes[narrower_route_id]["evidence_id"]
        return release

    # ---- Discovery / Conceal --------------------------------------------

    def unlock_discovery(self, guest, route_id, day):
        self._require(guest, "discovery", day)
        route = self._route(route_id, "discovery", guest)
        effect = self.perks.use(guest, target=f"route:{route_id}", day=day, duration_days=1)
        release = dict(
            effect_id=effect["id"], kind="discovery", guest=guest,
            route_id=route_id, evidence_id=route["evidence_id"],
            release_day=day + 1, released=False, history=[],
        )
        self.releases.append(release)
        return release

    def conceal_discovery(self, guest, effect_id, day, delay_days=1):
        """Conceal: delay the unlocked release; it still arrives by game end."""
        self._require(guest, "conceal", day)
        _days(delay_days, "Delay")
        self._active_effect(effect_id, "discovery", day)
        release = self._pending(effect_id)
        self.perks.use(guest, day=day, against=effect_id)
        release["history"].append(dict(event="delayed", by=guest, day=day,
                                       from_day=release["release_day"]))
        release["release_day"] = min(release["release_day"] + delay_days, MAX_GAME_DAY + 1)
        return release

    # ---- Protection / Expose --------------------------------------------

    def shield(self, guest, disclosure_id, day, duration_days=1):
        self._require(guest, "protection", day)
        _days(duration_days)
        disclosure = self.disclosures.get(disclosure_id)
        if disclosure is None or disclosure["subject"] != guest:
            raise PerkError("You can only shield a prepared disclosure about you.")
        if disclosure.get("essential"):
            raise PerkError("Essential murder facts cannot be shielded.")
        if disclosure["released"] or disclosure["shield"]:
            raise PerkError("This disclosure cannot be shielded now.")
        effect = self.perks.use(guest, target=f"disclosure:{disclosure_id}",
                                day=day, duration_days=duration_days)
        disclosure["shield"] = effect["id"]
        disclosure["release_day"] = max(disclosure["release_day"], effect["until_day"])
        return disclosure

    def expose(self, guest, effect_id, day):
        """Expose: end the shield; the disclosure keeps its original timing."""
        self._require(guest, "expose", day)
        effect = self._active_effect(effect_id, "protection", day)
        disclosure = self.disclosures[effect["target"].split(":", 1)[1]]
        self.perks.use(guest, day=day, against=effect_id)
        disclosure["shield"] = None
        disclosure["release_day"] = max(disclosure["original_day"], day)
        return disclosure

    # ---- releases and expiry --------------------------------------------

    def due_releases(self, day, game_over=False):
        """Release everything due. Safe to call repeatedly: nothing repeats."""
        released = []
        for release in self.releases:
            if not release["released"] and (game_over or release["release_day"] <= day):
                try:
                    delivered = self._release(release["evidence_id"], release["guest"],
                                              day, f"perk:{release['effect_id']}")
                except PerkError as error:
                    release["last_error"] = str(error)
                    continue
                release["released"] = True
                released.append(delivered)
        for disclosure_id, item in self.disclosures.items():
            if not item["released"] and (game_over or item["release_day"] <= day):
                item["released"] = True
                item["shield"] = None
                self.evidence.evidence[item["evidence_id"]]["visibility"] = "house"
                self.evidence.evidence[item["evidence_id"]]["provenance"].append(
                    {"event": "house_disclosure", "disclosure": disclosure_id, "day": day}
                )
                released.append(dict(disclosure_id=disclosure_id, day=day))
        return released

    def expire(self, day, game_over=False):
        self.perks.expire(day, game_over=game_over)
        if game_over:
            return self.due_releases(day, game_over=True)
        return []
