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
  var ARG_HINT = { id: "Smart-lock ID, e.g. 3", time: "Start time, e.g. 22:40", text: "Rumour text", idpair: "ID then item, e.g. 3 glove" };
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


  async function showDossier(name) {
    openSheet(name + " — dossier", '<p class="muted">Loading…</p>');
    try {
      var d = await api("/api/games/current/dossier/" + encodeURIComponent(name));
      openSheet(name + " — dossier", '<pre class="doc-text">' + esc(d.text) + '</pre><div class="button-row"><button class="btn" data-copy-text>Copy for WhatsApp</button></div>');
      $("gmSheetBody").querySelector("[data-copy-text]").onclick = function () { copy(d.text); };
    } catch (e) { err($("gmSheetBody"), e); }
  }

  async function showAbilities(name) {
    openSheet(name + " — abilities", '<p class="muted">Loading…</p>');
    try {
      var r = await api("/api/games/current/abilities/" + encodeURIComponent(name));
      var body = $("gmSheetBody");
      body.innerHTML = '<p class="muted small">Resolve an ability a player asked for on WhatsApp. Preview first — recording spends it.</p>' +
        r.abilities.map(function (a) {
          return '<form class="ability-form" data-key="' + esc(a.key) + '">' +
            '<div class="row-between"><b>' + esc(a.name) + "</b>" + chip(a.used, "Used", "Available") + "</div>" +
            '<p class="small muted">' + esc(a.blurb) + " · once per " + esc(a.limit) + "</p>" +
            (a.arg ? '<input name="arg" placeholder="' + esc(ARG_HINT[a.arg] || a.arg) + '" autocomplete="off">' : "") +
            '<div class="button-row"><button class="btn secondary compact" data-mode="preview">Preview</button>' +
            '<button class="btn compact" data-mode="record">Record &amp; spend</button></div>' +
            '<div class="ability-result"></div></form>';
        }).join("");
      body.querySelectorAll(".ability-form").forEach(function (f) {
        f.addEventListener("click", async function (ev) {
          var b = ev.target.closest("[data-mode]"); if (!b) return; ev.preventDefault();
          var record = b.dataset.mode === "record";
          if (record && !confirm("Record this for " + name + "? It spends the ability and posts any public result.")) return;
          var out = f.querySelector(".ability-result");
          try {
            var res = await api("/api/games/current/abilities/use", { method: "POST", body: JSON.stringify({ player: name, key: f.dataset.key, arg: (f.arg && f.arg.value) || null, preview: !record }) });
            var block = function (label, text) { return text ? '<div class="result-block"><p class="eyebrow">' + label + '</p><pre class="doc-text">' + esc(text) + '</pre><button class="text-action" data-c="' + esc(label) + '">Copy</button></div>' : ""; };
            out.innerHTML = block("Reply to " + name, res.reply) + block("House post", res.public) + block("GM note", res.gm_note) + (record ? '<p class="small ok">Recorded.</p>' : "");
            out.querySelectorAll("[data-c]").forEach(function (c) { c.onclick = function (e2) { e2.preventDefault(); copy(c.previousElementSibling.textContent); }; });
            if (record) { loadAbilityLog(); }
          } catch (e) { err(out, e); }
        });
      });
    } catch (e) { err($("gmSheetBody"), e); }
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
        ["rumour_influenced_group", "A rumour changed what the group believed"],
        ["archivist_secret_undisclosed", "The Archivist's own secret stayed undisclosed"]
      ];

      if (results[0].bonus_key === "vessel_switched") {
        flags.push(["bonus_correct", "The group identified the switched glass"]);
      }

      host.innerHTML =
        '<p class="small muted">Confirm the group achievements that the game cannot determine automatically.</p>' +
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
    if (!confirm("Write the Day 5 reveal and queue it for 21:00? This replaces any reveal already queued.")) return;
    try {
      var r = await api("/api/games/current/day5/wrap-up", { method: "POST", body: "{}" });
      $("revealBody").hidden = false; $("revealBody").textContent = r.reveal || "";
      toast(r.message || "Reveal queued.");
      if (typeof loadData === "function") loadData();
    } catch (e) { toast(e.message); }
  }

  /* ---------- wiring ---------- */
  document.addEventListener("click", async function (e) {
    var t = e.target.closest("button"); if (!t) return;
    if (t.dataset.dossier) return showDossier(t.dataset.dossier);
    if (t.dataset.abilities) return showAbilities(t.dataset.abilities);
    if (t.hasAttribute("data-sheet-close")) return closeSheet();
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

  window.GMTools = {
    refreshPlayers: refreshPlayers,
    refreshFiles: refreshFiles,
    onView: function (name) {
      if (name === "players") refreshPlayers();
      if (name === "files") refreshFiles();
    }
  };
})();
