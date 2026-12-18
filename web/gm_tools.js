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

  /* ---------- cast ---------- */
  async function loadCast() {
    var host = $("castList"); if (!host) return;
    host.innerHTML = '<p class="muted">Loading the cast…</p>';
    try {
      var g = await api("/api/games/current");
      var fv = await api("/api/gm/final-votes").catch(function () { return { players: [] }; });
      var ballots = {}; (fv.players || []).forEach(function (p) { ballots[p.name] = p.submitted; });
      var arch = (g.archivist || {}).role;
      cache.cast = Object.keys(g.players || {}).map(function (role) {
        var p = g.players[role];
        return { role: role, name: p.name, roleName: p.role_name, id: (g.ids || {})[role] || "", archivist: role === arch, ballot: !!ballots[p.name] };
      });
      host.innerHTML = cache.cast.map(function (p) {
        return '<article class="cast-card' + (p.archivist ? " is-archivist" : "") + '">' +
          '<div class="cast-main"><p class="cast-name">' + esc(p.name) + "</p>" +
          '<p class="cast-role">' + esc(p.roleName) + (p.archivist ? " · Archivist (" + esc((g.archivist || {}).variant || "") + ")" : "") + "</p></div>" +
          '<span class="cast-id">' + esc(p.id) + "</span>" +
          '<div class="cast-meta">' + (p.archivist ? '<span class="tag">Runs the game</span>' : (p.ballot ? '<span class="tag tag-ok">Ballot in</span>' : '<span class="tag">No ballot</span>')) + "</div>" +
          '<div class="button-row"><button class="btn secondary compact" data-dossier="' + esc(p.name) + '">Dossier</button>' +
          (p.archivist ? "" : '<button class="btn secondary compact" data-abilities="' + esc(p.name) + '">Abilities</button>') + "</div></article>";
      }).join("") || '<p class="empty">Start a case in Setup to see the cast.</p>';
    } catch (e) {
      host.innerHTML = '<p class="empty">No case running yet. Start one in Setup.</p>';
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
    var host = $("roundsBody"); if (!host) return;
    try {
      var m = await api("/api/gm/moments"); cache.moments = m;
      var fv = await api("/api/gm/final-votes");
      var invs = m.investigators || [];
      var sus = Object.keys(m.suspects || {}), ch = Object.keys(m.challenge || {});
      host.innerHTML =
        roundCard("Day 3", "Top two suspects", "suspects", m.locks.suspects, sus.length, invs.length,
          sus.map(function (w) { return esc(w) + " → " + esc(m.suspects[w].join(" + ")); }),
          '<select name="player">' + opts(invs, "Who declared?") + '</select><select name="first">' + opts(m.cast, "First suspect") + '</select><select name="second">' + opts(m.cast, "Second suspect") + "</select>",
          m.suspects_recap) +
        roundCard("Day 4", "Evidence challenge", "challenge", m.locks.challenge, ch.length, invs.length,
          ch.map(function (w) { return esc(w) + " → E" + esc(m.challenge[w]); }),
          '<select name="player">' + opts(invs, "Who voted?") + '</select><select name="evidence_no">' + opts(m.evidence.map(function (e) { return { value: e.no, label: "E" + e.no + " · " + e.title }; }), "Least-trusted exhibit") + "</select>",
          m.challenge_result) +
        '<article class="round-card"><div class="row-between"><div><p class="eyebrow">Day 5</p><h3>Final ballots</h3></div>' + chip(fv.locked, "Closed", "Open") + "</div>" +
        '<p class="round-count"><b>' + (fv.received || 0) + "</b> / " + (fv.voters || 0) + " ballots · majority " + esc(fv.majority || "—") + "</p>" +
        '<ul class="round-list">' + (fv.players || []).map(function (p) {
          return "<li><b>" + esc(p.name) + "</b> " + (p.submitted ? "→ " + esc(p.vote) + (p.exposed && p.exposed.length ? ' <span class="muted">· exposes ' + esc(p.exposed.join(", ")) + "</span>" : "") + (p.lookout_path ? ' <span class="muted">· ' + esc(p.lookout_path) + "</span>" : "") : '<span class="muted">no ballot yet</span>') + "</li>";
        }).join("") + "</ul>" +
        '<p class="small muted">' + esc(fv.bonus_text || "") + "</p>" +
        '<div class="button-row">' + (fv.locked ? '<button class="btn secondary" data-voting="open">Reopen voting</button>' : '<button class="btn" data-voting="close">Close voting &amp; seal ballots</button>') + "</div></article>";
    } catch (e) {
      host.innerHTML = '<p class="empty">Rounds appear once a case is running.</p>';
    }
  }

  function roundCard(day, title, kind, locked, n, total, lines, fields, recap) {
    return '<article class="round-card" data-kind="' + kind + '"><div class="row-between"><div><p class="eyebrow">' + day + "</p><h3>" + title + "</h3></div>" + chip(locked, "Locked", "Open") + "</div>" +
      '<p class="round-count"><b>' + n + "</b> / " + total + " declared</p>" +
      (lines.length ? '<ul class="round-list">' + lines.map(function (l) { return "<li>" + l + "</li>"; }).join("") + "</ul>" : "") +
      (locked ? "" : '<details class="round-record"><summary>Record a WhatsApp answer</summary><form class="round-form" data-kind="' + kind + '">' + fields + '<button class="btn compact" type="submit">Record</button></form></details>') +
      '<div class="button-row"><button class="btn secondary compact" data-lock="' + kind + '" data-locked="' + (locked ? "0" : "1") + '">' + (locked ? "Reopen" : "Lock round") + "</button>" +
      '<button class="btn secondary compact" data-recap="' + kind + '">Copy recap</button></div></article>';
  }

  /* ---------- scoring ---------- */
  async function loadScore() {
    var host = $("scoreBody"); if (!host) return;
    try {
      var sc = await api("/api/gm/score");
      host.innerHTML = '<p class="small muted">Tick what the group actually achieved. These only affect objectives the engine cannot see.</p>' +
        '<div class="check-stack">' + sc.flags.map(function (f) {
          return '<label class="check-line"><input type="checkbox" data-flag="' + esc(f.key) + '"' + (f.value ? " checked" : "") + "><span>" + esc(f.label) + "</span></label>";
        }).join("") + "</div>" +
        '<div class="button-row"><button class="btn" id="calcScores">Calculate final scores</button></div>' +
        (sc.locked ? "" : '<p class="small warn">Voting is still open — close it before you publish scores.</p>') +
        '<div id="scoreResult"></div>';
    } catch (e) { host.innerHTML = '<p class="empty">Scoring opens once a case is running.</p>'; }
  }
  async function calcScores() {
    var out = $("scoreResult");
    try {
      var r = await api("/api/gm/score/calc", { method: "POST", body: "{}" });
      out.innerHTML = '<ol class="score-table">' + r.rows.map(function (row) {
        return '<li><div class="row-between"><span><b>' + esc(row.name) + '</b> <span class="muted small">' + esc(row.role) + '</span></span><span class="score-total">' + row.total + "</span></div>" +
          '<p class="small muted">' + row.points.filter(function (p) { return p.points; }).map(function (p) { return esc(p.label) + " +" + p.points; }).join(" · ") + "</p></li>";
      }).join("") + "</ol>" +
        '<p class="small">Killer ' + (r.named ? "named" : "<b>not</b> named") + " · bonus " + (r.bonus ? "achieved" : "missed") + "</p>" +
        '<div class="button-row"><button class="btn secondary" id="copyScores">Copy scoreboard</button></div>';
      $("copyScores").onclick = function () { copy(r.text); };
    } catch (e) { err(out, e); }
  }

  /* ---------- files: evidence board, ability log, reveal ---------- */
  var REL = { reliable: ["Solid", "ok"], ambiguous: ["Unclear", "warn"], planted: ["Planted", "bad"], misleading: ["Misleading", "bad"] };
  async function loadEvidenceBoard() {
    var host = $("gmEvidence"); if (!host) return;
    try {
      var ev = await api("/api/games/current/evidence");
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
      var log = await api("/api/gm/ability-log");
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
      try { var r = await api("/api/gm/moments/lock?kind=" + t.dataset.lock + "&locked=" + (t.dataset.locked === "1"), { method: "POST", body: "{}" }); toast(r.message); loadRounds(); } catch (x) { toast(x.message); }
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
    try { var r = await api("/api/gm/moments/record", { method: "POST", body: JSON.stringify(body) }); toast(r.message); loadRounds(); } catch (x) { toast(x.message); }
  });
  document.addEventListener("change", async function (e) {
    var c = e.target.closest("[data-flag]"); if (!c) return;
    var flags = {}; flags[c.dataset.flag] = c.checked;
    try { await api("/api/gm/score/flags", { method: "PUT", body: JSON.stringify({ flags: flags }) }); } catch (x) { toast(x.message); c.checked = !c.checked; }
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
