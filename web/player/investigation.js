
(function () {
  "use strict";

  var TOKEN_KEY = "lockin_player_token";
  var data = { links: [], contradictions: [], suspects: {}, theories: [] };
  var evidence = [];
  var players = [];
  var loaded = false;

  function $(id) {
    return document.getElementById(id);
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // #toast is a DOM element, so window.toast is not the app's toast function.
  function notify(message) {
    var el = $("toast");
    if (!el) return;
    el.textContent = message;
    el.hidden = false;
    clearTimeout(notify.timer);
    notify.timer = setTimeout(function () { el.hidden = true; }, 2200);
  }

  function token() {
    return localStorage.getItem(TOKEN_KEY) || "";
  }

  async function api(path, options) {
    options = options || {};
    var headers = Object.assign(
      { "Content-Type": "application/json" },
      options.headers || {}
    );

    if (token()) headers.Authorization = "Bearer " + token();

    var response = await fetch(path, Object.assign({}, options, {
      headers: headers
    }));

    var result;
    try {
      result = await response.json();
    } catch (error) {
      result = {};
    }

    if (!response.ok) {
      throw new Error(result.detail || result.message || "Request failed");
    }

    return result;
  }

  function evidenceKey(item) {
    return String(item.day || "") + "|" +
      String(item.no || "") + "|" +
      String(item.title || "");
  }

  function evidenceLabel(key) {
    var item = evidence.find(function (entry) {
      return evidenceKey(entry) === key;
    });

    return item
      ? "E" + item.no + " · " + item.title
      : "Evidence no longer available";
  }

  function evidenceOptions(selected) {
    if (!evidence.length) {
      return '<option value="">No released evidence yet</option>';
    }

    return evidence.map(function (item) {
      var key = evidenceKey(item);
      return '<option value="' + esc(key) + '"' +
        (key === selected ? " selected" : "") + ">" +
        esc("E" + item.no + " · " + item.title) +
        "</option>";
    }).join("");
  }

  function renderSummary() {
    var target = $("investigationSummary");
    if (!target) return;

    var linkCount = data.links.length;
    var contradictionCount = data.contradictions.length;
    var theoryCount = data.theories.length;

    target.innerHTML =
      '<div class="investigation-stat"><strong>' + linkCount +
      '</strong><span>Connections</span></div>' +
      '<div class="investigation-stat"><strong>' + contradictionCount +
      '</strong><span>Contradictions</span></div>' +
      '<div class="investigation-stat"><strong>' + theoryCount +
      '</strong><span>Theories</span></div>';
  }

  function renderLinks() {
    var target = $("investigationLinks");
    if (!target) return;

    target.innerHTML = data.links.map(function (item, index) {
      return '<article class="card investigation-entry">' +
        '<div class="eyebrow">CONNECTION ' + (index + 1) + '</div>' +
        '<h3>' + esc(evidenceLabel(item.a)) + '</h3>' +
        '<div class="investigation-connector">CONNECTED TO ↓</div>' +
        '<h3>' + esc(evidenceLabel(item.b)) + '</h3>' +
        '<p>' + esc(item.reason) + '</p>' +
        '<button class="btn secondary small-btn" data-remove-link="' +
        index + '">Remove connection</button>' +
        '</article>';
    }).join("") || '<div class="card muted">No connections recorded yet. Start by linking two pieces of evidence.</div>';
  }

  function renderContradictions() {
    var target = $("investigationContradictions");
    if (!target) return;

    target.innerHTML = data.contradictions.map(function (item, index) {
      return '<article class="card investigation-entry contradiction-entry">' +
        '<div class="eyebrow red">CONTRADICTION ' + (index + 1) + '</div>' +
        '<h3>' + esc(evidenceLabel(item.a)) + '</h3>' +
        '<div class="investigation-connector">CONFLICTS WITH ↓</div>' +
        '<h3>' + esc(evidenceLabel(item.b)) + '</h3>' +
        '<p>' + esc(item.reason) + '</p>' +
        '<button class="btn secondary small-btn" data-remove-contradiction="' +
        index + '">Remove flag</button>' +
        '</article>';
    }).join("") || '<div class="card muted">No contradictions flagged yet.</div>';
  }

  function renderSuspects() {
    var target = $("investigationSuspects");
    if (!target) return;

    target.innerHTML = players.map(function (name) {
      var saved = data.suspects[name] || {};
      var level = saved.level || "watch";
      var note = saved.note || "";

      return '<article class="card suspect-profile">' +
        '<div class="eyebrow">PRIVATE SUSPECT FILE</div>' +
        '<h3 class="card-title">' + esc(name) + '</h3>' +
        '<label>Current assessment' +
        '<select data-suspect-level="' + esc(name) + '">' +
        '<option value="watch"' + (level === "watch" ? " selected" : "") + '>Worth watching</option>' +
        '<option value="possible"' + (level === "possible" ? " selected" : "") + '>Possible suspect</option>' +
        '<option value="strong"' + (level === "strong" ? " selected" : "") + '>Strong suspicion</option>' +
        '<option value="unlikely"' + (level === "unlikely" ? " selected" : "") + '>Currently unlikely</option>' +
        '</select></label>' +
        '<label>Your private observations' +
        '<textarea rows="3" maxlength="1200" data-suspect-note="' +
        esc(name) + '" placeholder="Motive, opportunity, inconsistencies…">' +
        esc(note) + '</textarea></label>' +
        '<div class="evidence-save-row">' +
        '<span class="evidence-save-state" data-suspect-state="' +
        esc(name) + '">Private to you</span>' +
        '<button class="btn secondary" data-save-suspect="' +
        esc(name) + '">Save profile</button>' +
        '</div></article>';
    }).join("") || '<div class="card muted">No other players are available to profile.</div>';
  }

  function renderTheories() {
    var target = $("investigationTheories");
    if (!target) return;

    target.innerHTML = data.theories.map(function (item, index) {
      return '<article class="card investigation-entry">' +
        '<div class="eyebrow">WORKING THEORY ' + (index + 1) + '</div>' +
        '<h3 class="card-title">' + esc(item.title) + '</h3>' +
        '<p>' + esc(item.body).replace(/\n/g, "<br>") + '</p>' +
        '<button class="btn secondary small-btn" data-remove-theory="' +
        index + '">Remove theory</button>' +
        '</article>';
    }).join("") || '<div class="card muted">No theories saved yet. Record your first line of thinking above.</div>';
  }

  function renderAll() {
    renderSummary();
    renderLinks();
    renderContradictions();
    renderSuspects();
    renderTheories();
  }

  async function saveAll() {
    await api("/api/me/investigation", {
      method: "POST",
      body: JSON.stringify(data)
    });
    renderAll();
  }

  async function loadInvestigation() {
    if (!token()) return;

    var target = $("investigationLinks");
    if (target) target.innerHTML = '<div class="card muted">Opening your private casework…</div>';

    try {
      var results = await Promise.all([
        api("/api/me/investigation"),
        api("/api/public/evidence"),
        api("/api/me/players"),
        api("/api/me")
      ]);

      data = results[0].investigation || {
        links: [], contradictions: [], suspects: {}, theories: []
      };

      evidence = results[1] || [];
      var currentName = String(results[3].name || "").toLowerCase();

      players = (results[2].players || []).filter(function (name) {
        return String(name).toLowerCase() !== currentName;
      });

      ["linkEvidenceA", "linkEvidenceB", "contradictionA", "contradictionB"]
        .forEach(function (id) {
          var select = $(id);
          if (select) select.innerHTML = evidenceOptions();
        });

      renderAll();
      loaded = true;
    } catch (error) {
      if (target) {
        target.innerHTML = '<div class="card error">' +
          esc(error.message) + '</div>';
      }
    }
  }

  function selectedValue(id) {
    return $(id) ? $(id).value : "";
  }

  function bind() {
    var addLink = $("addEvidenceLink");
    if (addLink) addLink.addEventListener("click", async function () {
      var a = selectedValue("linkEvidenceA");
      var b = selectedValue("linkEvidenceB");
      var reason = selectedValue("linkReason").trim();

      if (!a || !b || a === b || !reason) {
        alert("Choose two different evidence items and explain the connection.");
        return;
      }

      data.links.push({ a: a, b: b, reason: reason });

      try {
        await saveAll();
        $("linkReason").value = "";
        notify("Connection saved privately");
      } catch (error) {
        data.links.pop();
        alert(error.message);
      }
    });

    var addContradiction = $("addContradiction");
    if (addContradiction) addContradiction.addEventListener("click", async function () {
      var a = selectedValue("contradictionA");
      var b = selectedValue("contradictionB");
      var reason = selectedValue("contradictionReason").trim();

      if (!a || !b || a === b || !reason) {
        alert("Choose two different items and explain the contradiction.");
        return;
      }

      data.contradictions.push({ a: a, b: b, reason: reason });

      try {
        await saveAll();
        $("contradictionReason").value = "";
        notify("Contradiction saved privately");
      } catch (error) {
        data.contradictions.pop();
        alert(error.message);
      }
    });

    var addTheory = $("addTheory");
    if (addTheory) addTheory.addEventListener("click", async function () {
      var title = selectedValue("theoryTitle").trim();
      var body = selectedValue("theoryBody").trim();

      if (!title || !body) {
        alert("Add a title and write your theory first.");
        return;
      }

      data.theories.push({ title: title, body: body });

      try {
        await saveAll();
        $("theoryTitle").value = "";
        $("theoryBody").value = "";
        notify("Theory saved privately");
      } catch (error) {
        data.theories.pop();
        alert(error.message);
      }
    });

    document.addEventListener("click", async function (event) {
      var button = event.target.closest(
        "[data-remove-link],[data-remove-contradiction],[data-remove-theory],[data-save-suspect]"
      );
      if (!button) return;

      try {
        if (button.hasAttribute("data-remove-link")) {
          data.links.splice(Number(button.getAttribute("data-remove-link")), 1);
        } else if (button.hasAttribute("data-remove-contradiction")) {
          data.contradictions.splice(Number(button.getAttribute("data-remove-contradiction")), 1);
        } else if (button.hasAttribute("data-remove-theory")) {
          data.theories.splice(Number(button.getAttribute("data-remove-theory")), 1);
        } else if (button.hasAttribute("data-save-suspect")) {
          var name = button.getAttribute("data-save-suspect");
          var level = document.querySelector('[data-suspect-level="' + CSS.escape(name) + '"]');
          var note = document.querySelector('[data-suspect-note="' + CSS.escape(name) + '"]');

          data.suspects[name] = {
            level: level ? level.value : "watch",
            note: note ? note.value : ""
          };

          await saveAll();
          var state = document.querySelector('[data-suspect-state="' + CSS.escape(name) + '"]');
          if (state) state.textContent = "Saved privately";
          notify("Suspect profile saved");
          return;
        }

        await saveAll();
        notify("Private casework updated");
      } catch (error) {
        alert(error.message);
      }
    });
  }

  window.loadInvestigation = function () {
    if (!loaded) loadInvestigation();
    else renderAll();
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
