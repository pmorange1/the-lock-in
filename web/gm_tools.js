/* GM tools: everything the engine can do that used to need the command line.
   Cast + dossiers + abilities (ability.py), Day 3/4 rounds (soft_pressure.py),
   Day 5 ballots + scoring (score.py), reveal queueing (wrap_up_day5.py),
   evidence board and ability log. Loaded after app.js and reuses api/esc/toast/copy. */
(function () {
  "use strict";
  function $(id) { return document.getElementById(id); }
  var H = window.LockinGM || {};
  var api = H.api, esc = H.esc, toast = H.toast, copy = H.copy, loadData = H.loadData;
  if (!api) return;
  var cache = { cast: [], moments: null };

  function err(host, e) { if (host) host.innerHTML = '<p class="error">' + esc(e.message || e) + "</p>"; }
  function chip(on, yes, no) { return '<span class="state-chip ' + (on ? "is-locked" : "is-open") + '">' + (on ? yes : no) + "</span>"; }
  function opts(list, placeholder) {
    return '<option value="">' + esc(placeholder) + "</option>" + list.map(function (v) {
      var val = typeof v === "object" ? v.value : v, lab = typeof v === "object" ? v.label : v;
      return '<option value="' + esc(val) + '">' + esc(lab) + "</option>";
    }).join("");
  }

  /* ---------- sheet (shared modal) ---------- */
  function openSheet(title, html) {
    $("gmSheetTitle").textContent = title;
    $("gmSheetBody").innerHTML = html;
    $("gmSheet").hidden = false;
  }
  function closeSheet() { $("gmSheet").hidden = true; }

 
  async function loadCast() {
    var host = $("castList");
    if (!host) return;

    host.innerHTML = '<p class="muted">Loading the cast…</p>';

    try {
      if (H.activeGameReady) await H.activeGameReady();

      var g = H.getActiveGame ? H.getActiveGame() : null;

      if (!g || !g.roster || !Array.isArray(g.roster)) {
        cache.cast = [];
        host.innerHTML = '<p class="empty">No active game is running.</p>';
        return;
      }

      cache.cast = g.roster.map(function (p) {
        var roleName = String(p.role_key || "Player")
          .replace(/_/g, " ")
          .replace(/\b\w/g, function (c) { return c.toUpperCase(); });

        return {
          name: p.player_name || "Unnamed player",
          roleName: roleName,
          archivist: !!p.is_archivist
        };
      });

      host.innerHTML = cache.cast.map(function (p) {
        return '<article class="cast-card' +
          (p.archivist ? " is-archivist" : "") + '">' +
          '<div class="cast-main">' +
          '<p class="cast-name">' + esc(p.name) + '</p>' +
          '<p class="cast-role">' + esc(p.roleName) +
          (p.archivist ? " · Archivist" : "") + '</p>' +
          '</div>' +
          '<div class="cast-meta">' +
          (p.archivist
            ? '<span class="tag">Runs the game</span>'
            : '<span class="tag">Active game</span>') +
          '</div></article>';
      }).join("") ||
        '<p class="empty">No players are assigned to this game.</p>';

    } catch (e) {
      host.innerHTML = '<p class="error">' +
        esc(e.message || e) + '</p>';
    }
  }

  /* ---------- Day 3 / Day 4 rounds + Day 5 ballots ---------- */
  async function loadRounds() {
    var host = $("roundsBody");
    if (!host) return;

    try {
      var m = await api("/api/gm/active-game/moments");
      cache.moments = m;

      var fv = await api("/api/gm/active-game/final-votes");
      var invs = m.investigators || [];
      var sus = Object.keys(m.suspects || {});
      var ch = Object.keys(m.challenge || {});

      var active = H.getActiveGame ? H.getActiveGame() : null;
      var roster = active && Array.isArray(active.roster)
        ? active.roster.filter(function (p) { return !p.is_archivist; })
        : [];

      var ballots = fv.ballots || [];
      var submitted = {};
      ballots.forEach(function (b) {
        submitted[b.player_name] = b;
      });

      host.innerHTML =
        roundCard("Day 3", "Top two suspects", "suspects",
          m.locks.suspects, sus.length, invs.length,
          sus.map(function (w) {
            return esc(w) + " → " + esc(m.suspects[w].join(" + "));
          }),
          '<select name="player">' + opts(invs, "Who declared?") +
          '</select><select name="first">' + opts(m.cast, "First suspect") +
          '</select><select name="second">' + opts(m.cast, "Second suspect") +
          "</select>",
          m.suspects_recap) +

        roundCard("Day 4", "Evidence challenge", "challenge",
          m.locks.challenge, ch.length, invs.length,
          ch.map(function (w) {
            return esc(w) + " → E" + esc(m.challenge[w]);
          }),
          '<select name="player">' + opts(invs, "Who voted?") +
          '</select><select name="evidence_no">' +
          opts(m.evidence.map(function (e) {
            return { value: e.no, label: "E" + e.no + " · " + e.title };
          }), "Least-trusted exhibit") + "</select>",
          m.challenge_result) +

        '<article class="round-card">' +
        '<div class="row-between"><div><p class="eyebrow">Day 5</p>' +
        '<h3>Final ballots</h3></div>' +
        chip(fv.overview ? fv.overview.locked : true, "Closed", "Open") +
        "</div>" +
        '<p class="round-count"><b>' + ballots.length +
        "</b> / " + roster.length + " ballots submitted</p>" +
        '<ul class="round-list">' +
        roster.map(function (p) {
          var ballot = submitted[p.player_name];
          var payload = ballot && ballot.payload || {};
          return "<li><b>" + esc(p.player_name) + "</b> " +
            (ballot
              ? "→ " + esc(payload.vote || "Submitted") +
                (payload.exposed && payload.exposed.length
                  ? ' <span class="muted">· exposes ' +
                    esc(payload.exposed.join(", ")) + "</span>"
                  : "")
              : '<span class="muted">no ballot yet</span>') +
            "</li>";
        }).join("") +
        "</ul></article>";

    } catch (e) {
      host.innerHTML = '<p class="empty">Rounds appear once a case is running.</p>';
    }
  }

/* ---------- scoring ---------- */
  async function loadScore() {
    var host = $("scoreBody"); if (!host) return;

    try {
      var results = await Promise.all([
        api("/api/gm/active-game/final-score-state"),
        api("/api/gm/active-game/final-votes")
      ]);

      var group = results[0].group || {};
      var locked = !!(results[1].overview && results[1].overview.locked);

      var flags = [
        ["reconstructed_door2", "The group worked out how Door 2 was opened"],
        ["witness_clue_used", "The Witness's clue was used by the group"],
        ["killer_motive_identified", "The group identified the Killer's motive"],
        ["rumour_influenced_group", "A rumour changed what the group believed"]
      ];

      if (results[0].bonus_key === "vessel_switched") {
        flags.push(["bonus_correct", "The group identified the switched glass"]);
      }

      host.innerHTML =
        '<p class="small muted">Confirm the group achievements that the game cannot determine automatically.</p>' +
        '<p class="small muted">The Archivist\'s own secret is checked automatically: it counts as exposed when two or more guests name the Archivist on their final ballot.</p>' +
        '<div class="check-stack">' +
        flags.map(function (f) {
          return '<label class="check-line"><input type="checkbox" data-flag="' +
            esc(f[0]) + '"' + (group[f[0]] ? " checked" : "") +
            '><span>' + esc(f[1]) + '</span></label>';
        }).join("") +
        '</div>' +
        '<div class="button-row"><button class="btn" id="calcScores"' +
        (locked ? "" : " disabled") + '>Calculate final scores</button></div>' +
        (locked ? "" : '<p class="small warn">Final voting is still open — close it before calculating scores.</p>') +
        '<div id="scoreResult"></div>';

    } catch (e) {
      host.innerHTML = '<p class="empty">Scoring opens once a case is running.</p>';
    }
  }

  async function calcScores() {
    var out = $("scoreResult");
    if (!out) return;

    try {
      var r = await api("/api/gm/active-game/final-score-preview");
      var scores = r.scores || {};

      var rows = Object.keys(scores).map(function (name) {
        var item = scores[name];
        return {
          name: name,
          role: item.role,
          total: item.total,
          points: item.points || []
        };
      }).sort(function (a, b) {
        return b.total - a.total;
      });

      out.innerHTML =
        '<ol class="score-table">' +
        rows.map(function (row) {
          return '<li><div class="row-between"><span><b>' +
            esc(row.name) + '</b> <span class="muted small">' +
            esc(row.role.replace(/_/g, " ")) +
            '</span></span><span class="score-total">' +
            row.total + '</span></div>' +
            '<p class="small muted">' +
            row.points.filter(function (p) {
              return p[1];
            }).map(function (p) {
              return esc(p[0]) + " +" + p[1];
            }).join(" · ") +
            '</p></li>';
        }).join("") +
        '</ol>' +
        '<p class="small">Killer ' +
        (r.meta.named ? "named" : "<b>not</b> named") +
        ' · bonus ' + (r.meta.bonus ? "achieved" : "missed") +
        '</p>' +
        '<div class="button-row"><button class="btn secondary" id="copyScores">Copy scoreboard</button></div>';

      $("copyScores").onclick = function () {
        copy(r.score_text);
      };

    } catch (e) {
      err(out, e);
    }
  }
  /* ---------- files: evidence board, ability log, reveal ---------- */
  var REL = { reliable: ["Solid", "ok"], ambiguous: ["Unclear", "warn"], planted: ["Planted", "bad"], misleading: ["Misleading", "bad"] };
  async function loadEvidenceBoard() {
    var host = $("gmEvidence"); if (!host) return;
    try {
      var ev = await api("/api/gm/active-game/evidence");
      host.innerHTML = ev.map(function (e, i) {
        var r = REL[(e.reliability || "").toLowerCase()] || [e.reliability || "—", ""];
        return '<details class="evidence-row"><summary><span class="ev-no">E' + (e.no || i + 1) + '</span><span class="ev-main"><b>' + esc(e.title) + '</b><span class="small muted">Day ' + esc(e.day) + " · " + esc(e.hour || "") + '</span></span><span class="tag tag-' + r[1] + '">' + esc(r[0]) + "</span></summary>" +
          (e.summary ? '<p class="small">' + esc(e.summary) + "</p>" : "") +
          (e.truth ? '<p class="small truth"><b>Truth:</b> ' + esc(e.truth) + "</p>" : "") +
          '<pre class="doc-text">' + esc(e.text || "") + "</pre></details>";
      }).join("") || '<p class="empty">No evidence yet.</p>';
    } catch (e) { host.innerHTML = '<p class="empty">Start a case to see its evidence.</p>'; }
  }
  async function loadAbilityLog() {
    var host = $("gmAbilityLog"); if (!host) return;
    try {
      var log = await api("/api/gm/active-game/ability-log");
      var uses = (log.uses || []).slice().reverse();
      host.innerHTML = uses.length ? '<ul class="round-list">' + uses.map(function (u) {
        return "<li><b>" + esc(u.player) + "</b> · " + esc(u.name || u.key) + (u.arg ? " (" + esc(u.arg) + ")" : "") + ' <span class="muted small">' + esc(u.date || "") + "</span>" + (u.gm_note ? '<p class="small muted">' + esc(u.gm_note) + "</p>" : "") + "</li>";
      }).join("") + "</ul>" : '<p class="muted small">No abilities used yet.</p>';
    } catch (e) { host.innerHTML = '<p class="muted small">No ability log yet.</p>'; }
  }
  async function queueReveal() {
    if (!confirm("Prepare a preview of the active game's Day 5 reveal? This will not publish it or change its scheduled release.")) return;
    try {
      var r = await api("/api/gm/active-game/day5/reveal-preview");
      $("revealBody").hidden = false;
      $("revealBody").textContent = r.reveal || "";
      toast(r.message || "Reveal preview prepared.");
    } catch (e) { toast(e.message); }
  }
  /* ---------- Archivist actions ---------- */

  var archivistActionState = null;
  var archivistActionCatalogue = {};
  var archivistEffects = null;

  function pretty(key) {
    return String(key || "").replace(/_/g, " ").replace(/^./, function (c) { return c.toUpperCase(); });
  }

  function selectField(id, label, options, optional) {
    return '<label for="' + id + '">' + esc(label) + (optional ? " (optional)" : "") + '</label>' +
      '<select id="' + id + '" data-param>' +
      '<option value="">' + (optional ? "None" : "Choose…") + '</option>' +
      options.map(function (o) {
        return '<option value="' + esc(o[0]) + '">' + esc(o[1]) + '</option>';
      }).join("") + '</select>';
  }

  /* Build the fields one action needs, from the server's own lists, so the
     Archivist can only pick records and guests the rules allow. */
  function archivistFieldsHtml(actionId) {
    var fx = archivistEffects;
    if (!fx || !actionId) return "";
    var help = fx.help, opt = fx.options;
    var ev = opt.evidence || [];
    var releasable = ev.filter(function (e) { return e.releasable && !e.published; })
      .map(function (e) { return [e.id, e.title]; });
    var published = ev.filter(function (e) { return e.published; })
      .map(function (e) { return [e.id, e.title]; });
    var anyEv = ev.filter(function (e) { return e.releasable || e.published; })
      .map(function (e) { return [e.id, e.title + (e.published ? " (published)" : "")]; });
    var guests = (opt.guests || []).map(function (g) { return [g.account_id, g.name]; });
    var challenges = function (special) {
      return Object.keys(help.challenges).filter(function (k) {
        return help.challenges[k].special === special;
      }).map(function (k) { return [k, pretty(k) + " — " + help.challenges[k].counterplay]; });
    };
    var map = {
      evidence_release: function () { return selectField("fx_evidence_id", "Record to release", releasable); },
      evidence_release_optional: function () { return selectField("fx_evidence_id", "Record", releasable.concat(published), true); },
      evidence_published: function () { return selectField("fx_evidence_id", "Published record", published); },
      second_evidence_published: function () { return selectField("fx_second_evidence_id", "Second published record", published); },
      evidence_any: function () { return selectField("fx_evidence_id", "Record", anyEv); },
      recipient: function () { return selectField("fx_recipient_account_id", "Guest", guests); },
      recipient_optional: function () { return selectField("fx_recipient_account_id", "Guest (blank = whole House)", guests, true); },
      second_recipient_optional: function () { return selectField("fx_second_recipient_account_id", "Second guest", guests, true); },
      reward_optional: function () { return selectField("fx_evidence_id", "Reward record if accepted", releasable.concat(published), true); },
      notice: function () {
        return selectField("fx_notice", "Notice", Object.keys(help.procedural_notices).map(function (k) { return [k, pretty(k)]; }));
      },
      challenge_public: function () { return selectField("fx_challenge", "Challenge", challenges(false)); },
      challenge_special: function () { return selectField("fx_challenge", "Challenge", challenges(true)); },
      complication: function () {
        return selectField("fx_complication", "Complication", Object.keys(help.complications).map(function (k) {
          return [k, pretty(k) + " — " + help.complications[k].counterplay];
        }));
      },
      intervention: function () {
        return selectField("fx_intervention", "Intervention", Object.keys(help.interventions).map(function (k) {
          return [k, help.interventions[k]];
        }));
      },
      opportunity_optional: function () {
        return selectField("fx_opportunity_id", "Open opportunity to extend", (opt.open_opportunities || []).map(function (o) {
          return [o.opportunity_id, pretty(o.key) + " · closes " + new Date(o.closes_at).toLocaleString()];
        }), true);
      },
      issue_optional: function () {
        // Only problems the server recorded can be chosen; nothing is typed.
        return selectField("fx_issue_id", "Recorded procedural issue", (opt.issues || []).map(function (i) {
          return [i.issue_id, pretty(i.status) + " · " + i.summary];
        }), true);
      },
      offer_type: function () {
        return selectField("fx_offer_type", "Offer", (help.offer_types || []).map(function (k) { return [k, pretty(k)]; }));
      }
    };
    return (help.fields[actionId] || []).map(function (f) { return map[f] ? map[f]() : ""; }).join("") +
      '<label for="fx_release_at">Take effect at (blank = when you press “Make effective”)</label>' +
      '<input id="fx_release_at" type="datetime-local">';
  }

  function archivistParams() {
    var params = {};
    document.querySelectorAll("#archivistActionFields [data-param]").forEach(function (el) {
      if (el.value) params[el.id.replace(/^fx_/, "")] = el.value;
    });
    return params;
  }

  function archivistEffectsHtml() {
    var fx = archivistEffects;
    if (!fx) return "";
    var e = fx.effects, html = "";
    var open = Object.values(e.opportunities || {}).filter(function (o) { return o.status === "open"; });
    html += '<div class="section-heading"><h3>Open opportunities</h3></div>';
    html += open.length ? open.map(function (o) {
      return '<article class="panel"><b>' + esc(pretty(o.key)) + '</b>' +
        '<p class="small">' + esc(o.text) + '</p>' +
        '<p class="muted small">Counterplay: ' + esc(o.counterplay) +
        ' · closes ' + esc(new Date(o.closes_at).toLocaleString()) + '</p></article>';
    }).join("") : '<p class="muted small">None open.</p>';
    var replied = Object.values(e.opportunities || {}).filter(function (o) { return (o.replies || []).length; });
    if (replied.length) {
      html += '<div class="section-heading"><h3>Replies to the House</h3></div>';
      html += replied.map(function (o) {
        return '<article class="panel"><b>' + esc(pretty(o.key)) + '</b><ul class="small">' +
          o.replies.map(function (r) { return '<li><b>' + esc(r.name) + '</b> ' + esc(r.text) + '</li>'; }).join("") +
          '</ul></article>';
      }).join("");
    }
    var issues = (fx.options && fx.options.issues) || [];
    html += '<div class="section-heading"><h3>Procedural issues</h3></div>';
    html += issues.length ? '<ul class="small">' + issues.map(function (i) {
      return '<li>' + esc(i.summary) + ' · ' + esc(pretty(i.status)) +
        (i.status === "open" ? ' · respond by ' + esc(new Date(i.respond_by).toLocaleString()) : '') +
        (i.acknowledged ? ' · correction posted' : '') + '</li>';
    }).join("") + '</ul>' : '<p class="muted small">No procedural problems recorded.</p>';
    var bal = fx.ballot;
    if (bal) {
      html += '<div class="section-heading"><h3>Sealed final ballot</h3></div>';
      if (!bal.open && bal.sealed && !bal.locked_count) {
        html += '<p class="muted small">Not open yet. Opening it lets every guest lock one ballot.</p>' +
          '<button type="button" class="btn" data-archivist-action="ballot-open">Open the final ballot</button>';
      } else if (bal.sealed) {
        html += '<p class="small">' + (bal.locked_count || 0) + ' ballots locked. Ballots and answers stay hidden until the reveal.</p>' +
          '<button type="button" class="btn danger" data-archivist-action="ballot-unseal">Reveal the ballot (closes voting)</button>';
      } else {
        html += '<p class="small">Revealed · House result: ' + esc(pretty((bal.result || {}).result)) + '</p>';
      }
    }
    var done = (e.effects || []).slice().reverse();
    html += '<div class="section-heading"><h3>What your actions did</h3></div>';
    html += done.length ? '<ul class="small">' + done.map(function (x) {
      return '<li>Day ' + x.day + ' · ' + esc(x.summary) + '</li>';
    }).join("") + '</ul>' : '<p class="muted small">No actions have taken effect yet.</p>';
    var sc = fx.score;
    if (sc) {
      html += '<div class="section-heading"><h3>Your score · ' + sc.total + ' / ' + sc.maximum +
        (sc.agenda ? ' · ' + esc(pretty(sc.agenda)) + ' agenda' : '') + '</h3></div>';
      html += Object.keys(sc.components).map(function (c) {
        var part = sc.components[c];
        return '<p class="small"><b>' + esc(pretty(c)) + '</b></p><ul class="small">' +
          Object.keys(part).map(function (k) {
            return '<li>' + (part[k].earned ? "✓ " : "○ ") + esc(part[k].reason) + '</li>';
          }).join("") + '</ul>';
      }).join("");
    }
    return html;
  }

  async function refreshArchivistActions() {
    var status = $("archivistActionStatus");
    var controls = $("archivistActionControls");
    if (!status || !controls) return;

    try {
      if (H.activeGameReady) await H.activeGameReady();

      var active = H.getActiveGame ? H.getActiveGame() : null;
      var gameId = active && active.game && active.game.game_id;

      if (!gameId) {
        status.innerHTML = '<p class="muted small">No active game is available.</p>';
        controls.innerHTML = "";
        return;
      }

      var result = await api(
        "/api/gm/archivist/games/" +
        encodeURIComponent(gameId) + "/actions"
      );

      archivistActionState = result.state;
      archivistActionCatalogue = result.catalogue || {};
      try {
        archivistEffects = await api(
          "/api/gm/archivist/games/" +
          encodeURIComponent(gameId) + "/effects"
        );
      } catch (e) { archivistEffects = null; }
      if (archivistEffects) {
        try {
          archivistEffects.ballot = (await api(
            "/api/gm/archivist/games/" + encodeURIComponent(gameId) + "/final-ballot")).ballot;
        } catch (e) { archivistEffects.ballot = null; }
      }

      renderArchivistActions();
    } catch (error) {
      status.innerHTML =
        '<p class="error">' + esc(error.message) + '</p>';
      controls.innerHTML = "";
    }
  }

  function renderArchivistActions() {
    var state = archivistActionState;
    var status = $("archivistActionStatus");
    var controls = $("archivistActionControls");

    if (!state || !status || !controls) return;

    $("archivistRoutineRemaining").textContent =
      state.routine_remaining;

    $("archivistInfluenceRemaining").textContent =
      state.influence;

    var nextDay = Number(state.current_day || 0) + 1;

    status.innerHTML =
      '<p class="small muted">Current game day: <b>' +
      (state.current_day || "Not started") +
      '</b></p>';

    var html = "";

    if (nextDay <= 10) {
      html +=
        '<div class="button-row">' +
        '<button type="button" class="btn secondary" ' +
        'data-archivist-action="start-day" ' +
        'data-day="' + nextDay + '">' +
        'Start day ' + nextDay +
        '</button></div>';
    } else {
      html += '<p class="muted small">All available game days have started.</p>';
    }

    var actionIds = Object.keys(archivistActionCatalogue);

    html +=
      '<div class="form-stack">' +
      '<label for="archivistActionChoice">Choose an action</label>' +
      '<select id="archivistActionChoice">' +
      '<option value="">Select an action…</option>' +
      actionIds.map(function (id) {
        var item = archivistActionCatalogue[id];
        var cost = [];

        if (item.routine_cost) {
          cost.push(item.routine_cost + " routine");
        }
        if (item.influence_cost) {
          cost.push(item.influence_cost + " influence");
        }

        return '<option value="' + esc(id) + '">' +
          esc(item.name) +
          (cost.length ? " · " + esc(cost.join(", ")) : " · Free") +
          '</option>';
      }).join("") +
      '</select>' +
      '<div id="archivistActionFields" class="form-stack"></div>' +
      '<button type="button" class="btn" ' +
      'data-archivist-action="schedule">Reserve action</button>' +
      '</div>';

    var reservations = Object.values(state.reservations || {});

    html += '<div class="section-heading"><h3>Reserved actions</h3></div>';

    if (!reservations.length) {
      html += '<p class="muted small">No actions currently reserved.</p>';
    } else {
      html += reservations.map(function (item) {
        var name = archivistActionCatalogue[item.action_id]
          ? archivistActionCatalogue[item.action_id].name
          : item.action_id;

        return (
          '<article class="panel">' +
          '<b>' + esc(name) + '</b>' +
          '<p class="muted small">Day ' + item.day +
          (item.target ? ' · ' + esc(item.target) : '') +
          '</p>' +
          '<div class="button-row">' +
          '<button type="button" class="btn" ' +
          'data-archivist-action="complete" ' +
          'data-reservation="' + esc(item.reservation_id) + '">' +
          'Make effective now</button>' +
          '<button type="button" class="btn secondary" ' +
          'data-archivist-action="cancel" ' +
          'data-reservation="' + esc(item.reservation_id) + '">' +
          'Cancel</button>' +
          '</div></article>'
        );
      }).join("");
    }

    controls.innerHTML = html + archivistEffectsHtml();

    var choiceEl = $("archivistActionChoice");
    if (choiceEl) {
      choiceEl.addEventListener("change", function () {
        $("archivistActionFields").innerHTML = archivistFieldsHtml(choiceEl.value);
      });
    }
  }

  async function performArchivistAction(button) {
    var action = button.dataset.archivistAction;

    try {
      var active = H.getActiveGame ? H.getActiveGame() : null;
      var gameId = active && active.game && active.game.game_id;

      if (!gameId) throw new Error("No active game.");

      button.disabled = true;

      var base =
        "/api/gm/archivist/games/" +
        encodeURIComponent(gameId);

      var result;

      if (action === "start-day") {
        result = await api(base + "/day/start", {
          method: "POST",
          body: JSON.stringify({
            day: Number(button.dataset.day)
          })
        });
      } else if (action === "schedule") {
        var choice = $("archivistActionChoice");
        var when = $("fx_release_at");

        if (!choice || !choice.value) {
          throw new Error("Choose an Archivist action first.");
        }

        var params = archivistParams();
        result = await api(base + "/actions/schedule", {
          method: "POST",
          body: JSON.stringify({
            action_id: choice.value,
            target: params.recipient_account_id || params.evidence_id || null,
            params: params,
            release_at: when && when.value ? new Date(when.value).toISOString() : null
          })
        });
      } else if (action === "ballot-open") {
        result = await api(base + "/final-ballot/open", { method: "POST", body: JSON.stringify({}) });
      } else if (action === "ballot-unseal") {
        if (!window.confirm("Reveal the ballot? Voting closes for good.")) { button.disabled = false; return; }
        result = await api(base + "/final-ballot/unseal", { method: "POST", body: JSON.stringify({}) });
      } else {
        var reservationId = button.dataset.reservation;

        if (action === "complete") {
          result = await api(
            base + "/actions/" +
            encodeURIComponent(reservationId) + "/complete",
            { method: "POST", body: "{}" }
          );
        } else if (action === "cancel") {
          result = await api(
            base + "/actions/" +
            encodeURIComponent(reservationId) + "/cancel",
            {
              method: "POST",
              body: JSON.stringify({
                reason: "Cancelled by Archivist"
              })
            }
          );
        }
      }

      toast(result && result.summary ? result.summary :
        result && result.status === "technical_failure"
          ? "Delivery failed — your resources were refunded."
          : "Archivist action updated.");
      await refreshArchivistActions();

    } catch (error) {
      toast(error.message || "Could not update Archivist action.");
      button.disabled = false;
    }
  }


  /* ---------- wiring ---------- */
  document.addEventListener("click", async function (e) {
    var t = e.target.closest("button"); if (!t) return;
    if (t.hasAttribute("data-sheet-close")) return closeSheet();
    if (t.dataset.archivistAction) {
      performArchivistAction(t);
      return;
    }
    if (t.dataset.lock) {
      try { var r = await api("/api/gm/active-game/moments/lock?kind=" + t.dataset.lock + "&locked=" + (t.dataset.locked === "1"), { method: "POST", body: "{}" }); toast(r.message); loadRounds(); } catch (x) { toast(x.message); }
    }
    if (t.dataset.recap && cache.moments) copy(t.dataset.recap === "suspects" ? cache.moments.suspects_recap : cache.moments.challenge_result);
    if (t.dataset.voting) {
      try { var v = await api("/api/gm/final-votes/" + t.dataset.voting, { method: "POST", body: "{}" }); toast(v.message); loadRounds(); loadScore(); } catch (x) { toast(x.message); }
    }
    if (t.id === "calcScores") calcScores();
    if (t.id === "queueReveal") queueReveal();
    if (t.id === "refreshPlayers") refreshPlayers();
  });
  document.addEventListener("submit", async function (e) {
    var f = e.target.closest(".round-form"); if (!f) return; e.preventDefault();
    var body = { kind: f.dataset.kind, player: f.player.value };
    if (f.first) { body.first = f.first.value; body.second = f.second.value; } else { body.evidence_no = parseInt(f.evidence_no.value, 10) || 0; }
      try { var r = await api("/api/gm/active-game/moments/record", { method: "POST", body: JSON.stringify(body) }); toast(r.message); loadRounds(); } catch (x) { toast(x.message); }
  });
  document.addEventListener("change", async function (e) {
    var c = e.target.closest("[data-flag]"); if (!c) return;
    var group = {}; group[c.dataset.flag] = c.checked;

    try {
      await api("/api/gm/active-game/final-score-state", {
        method: "PUT",
        body: JSON.stringify({ group: group })
      });
    } catch (x) {
      toast(x.message);
      c.checked = !c.checked;
    }
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && $("gmSheet") && !$("gmSheet").hidden) closeSheet(); });

  function refreshPlayers() { loadCast(); loadRounds(); loadScore(); }
  function refreshFiles() { loadEvidenceBoard(); loadAbilityLog(); }
  refreshArchivistActions();

  window.GMTools = {
    refreshPlayers: refreshPlayers,
    refreshFiles: refreshFiles,
    onView: function (name) {
      if (name === "today") refreshArchivistActions();
      if (name === "players") refreshPlayers();
      if (name === "files") refreshFiles();
    }
  };
})();
