
(function () {
  "use strict";

  var TOKEN_KEY = "lockin_player_token";
  var data = { links: [], contradictions: [], suspects: {}, theories: [] };
  var evidence = [];
  var players = [];
  var loaded = false;
  var mapSelection = "";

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

  // Strip the engine's WhatsApp markup (*bold*, _italic_, `mono`) for short previews.
  function plain(value) {
    return String(value == null ? "" : value).replace(/[*_`]/g, "").replace(/\s+/g, " ").trim();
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
    // app.js stores the session as "lockin_token"; the older key is kept for existing sessions.
    return localStorage.getItem("lockin_token") || localStorage.getItem(TOKEN_KEY) || "";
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
    var structured =
      item.kind === "deduction" ||
      item.suspect || item.motive || item.method;

    var detail = structured
      ? '<div class="saved-deduction">' +
        (item.suspect
          ? '<p><span>LEADING SUSPECT</span><strong>' +
            esc(item.suspect) + '</strong></p>' : '') +
        (item.motive
          ? '<p><span>MOTIVE</span>' + esc(item.motive) + '</p>' : '') +
        (item.method
          ? '<p><span>METHOD &amp; OPPORTUNITY</span>' +
            esc(item.method) + '</p>' : '') +
        (item.confidence
          ? '<p><span>CONFIDENCE</span>' +
            esc(item.confidence) + '</p>' : '') +
        (Array.isArray(item.evidence) && item.evidence.length
          ? '<p><span>SUPPORTING EVIDENCE</span>' +
            item.evidence.map(function (key) {
              return '<em>' + esc(evidenceLabel(key)) + '</em>';
            }).join('') + '</p>' : '') +
        '</div>'
      : '';

    return '<article class="card investigation-entry">' +
      '<div class="eyebrow">' +
      (structured ? 'SAVED DEDUCTION ' : 'WORKING THEORY ') +
      (index + 1) + '</div>' +
      '<h3 class="card-title">' + esc(item.title) + '</h3>' +
      detail +
      (item.body
        ? '<p>' + esc(item.body).replace(/\n/g, "<br>") + '</p>'
        : '') +
      '<button class="btn secondary small-btn" data-remove-theory="' +
      index + '">Remove ' +
      (structured ? 'deduction' : 'theory') +
      '</button></article>';
  }).join("") ||
  '<div class="card muted">No deductions saved yet. Start by building a case above, or record a working theory below.</div>';
}


  function renderEvidenceMap() {
  var target = $("investigationMap");
  var detail = $("investigationMapDetail");
  if (!target || !detail) return;

  if (!evidence.length) {
    target.innerHTML =
      '<div class="card muted">No released evidence is available yet.</div>';
    detail.innerHTML =
      '<p class="muted small">The map will grow as evidence is released.</p>';
    return;
  }

  var positions = {};
  var width = 1000;
  var rowGap = 150;
  var firstY = 65;
  var rows = Math.ceil(evidence.length / 2);
  var height = Math.max(160, rows * rowGap + 30);

  evidence.forEach(function (item, index) {
    var key = evidenceKey(item);

    positions[key] = {
      x: index % 2 === 0 ? 250 : 750,
      y: firstY + Math.floor(index / 2) * rowGap
    };
  });

  if (!positions[mapSelection]) {
    mapSelection = evidenceKey(evidence[0]);
  }

  var lines = [];

  data.links.forEach(function (link) {
    var a = positions[link.a];
    var b = positions[link.b];
    if (!a || !b) return;

    lines.push(
      '<line class="map-edge" x1="' + a.x + '" y1="' + a.y +
      '" x2="' + b.x + '" y2="' + b.y + '"></line>'
    );
  });

  data.contradictions.forEach(function (link) {
    var a = positions[link.a];
    var b = positions[link.b];
    if (!a || !b) return;

    lines.push(
      '<line class="map-edge map-edge-conflict" x1="' + a.x +
      '" y1="' + a.y + '" x2="' + b.x + '" y2="' + b.y +
      '"></line>'
    );
  });

  var nodes = evidence.map(function (item, index) {
    var key = evidenceKey(item);
    var position = positions[key];
    var selected = key === mapSelection;

    return '<button type="button" class="map-node' +
      (selected ? ' selected' : '') +
      '" data-map-evidence="' + esc(key) + '"' +
      ' style="left:' + (position.x / width * 100) +
      '%;top:' + (position.y - 48) + 'px">' +
      '<span class="map-node-number">E' + esc(item.no) +
      ' · DAY ' + esc(item.day) + '</span>' +
      '<strong>' + esc(item.title || "Untitled evidence") + '</strong>' +
      '<span class="map-node-hint">Tap to inspect</span>' +
      '</button>';
  }).join("");

  target.innerHTML =
    '<div class="map-canvas" style="height:' + height + 'px">' +
      '<svg class="map-lines" viewBox="0 0 ' + width + ' ' +
      height + '" preserveAspectRatio="none" aria-hidden="true">' +
        lines.join("") +
      '</svg>' +
      nodes +
    '</div>';

  var selectedItem = evidence.find(function (item) {
    return evidenceKey(item) === mapSelection;
  });

  if (selectedItem) {
    var related = [];

    data.links.concat(data.contradictions).forEach(function (link) {
      if (link.a === mapSelection || link.b === mapSelection) {
        var other = link.a === mapSelection ? link.b : link.a;
        var conflict = data.contradictions.indexOf(link) !== -1;

        related.push(
          '<div class="map-detail-relation' +
          (conflict ? ' conflict' : '') + '">' +
          '<span>' + (conflict ? 'CONTRADICTION' : 'CONNECTED TO') +
          '</span><strong>' + esc(evidenceLabel(other)) +
          '</strong><p>' + esc(link.reason) + '</p></div>'
        );
      }
    });

    detail.innerHTML =
      '<div class="map-detail-card">' +
        '<p class="eyebrow red">SELECTED EVIDENCE · E' +
        esc(selectedItem.no) + '</p>' +
        '<h3>' + esc(selectedItem.title) + '</h3>' +
        '<p class="map-detail-meta">Day ' + esc(selectedItem.day) +
        (selectedItem.reliability
          ? ' · ' + esc(selectedItem.reliability)
          : '') + '</p>' +
        '<p class="map-detail-text">' +
        esc(plain(selectedItem.text) || "No further description available.") +
        '</p>' +
        (related.length
          ? '<div class="map-detail-relations">' +
            related.join("") + '</div>'
          : '<p class="muted small">No recorded connections or contradictions for this item yet.</p>') +
      '</div>';
  }
}
  function renderEvidenceTimeline() {
  var target = $("investigationTimeline");
  if (!target) return;

  if (!evidence.length) {
    target.innerHTML =
      '<div class="card muted">No released evidence yet. Your timeline will build as the case unfolds.</div>';
    return;
  }

  var ordered = evidence.slice().sort(function (a, b) {
    var dayDiff = Number(a.day || 0) - Number(b.day || 0);
    if (dayDiff !== 0) return dayDiff;
    return Number(a.no || 0) - Number(b.no || 0);
  });

  var currentDay = null;
  var html = "";

  ordered.forEach(function (item) {
    var key = evidenceKey(item);

    if (currentDay !== item.day) {
      currentDay = item.day;
      html +=
        '<div class="timeline-day-heading">' +
          '<span class="timeline-day-marker"></span>' +
          '<span>DAY ' + esc(currentDay) + '</span>' +
        '</div>';
    }

    var connections = data.links.filter(function (link) {
      return link.a === key || link.b === key;
    }).length;

    var conflicts = data.contradictions.filter(function (link) {
      return link.a === key || link.b === key;
    }).length;

    html +=
      '<button type="button" class="timeline-evidence' +
      (mapSelection === key ? ' selected' : '') +
      '" data-timeline-evidence="' + esc(key) + '">' +
        '<span class="timeline-evidence-top">' +
          '<span class="timeline-evidence-number">E' +
          esc(item.no) + '</span>' +
          '<span class="timeline-evidence-status">' +
          (conflicts
            ? '<span class="timeline-conflict-count">' +
              conflicts + ' contradiction' +
              (conflicts === 1 ? '' : 's') + '</span>'
            : '') +
          (connections
            ? '<span class="timeline-link-count">' +
              connections + ' connection' +
              (connections === 1 ? '' : 's') + '</span>'
            : '') +
          '</span>' +
        '</span>' +
        '<strong>' + esc(item.title || "Untitled evidence") +
        '</strong>' +
        '<span class="timeline-evidence-preview">' +
        esc(plain(item.text) || "No description available.") +
        '</span>' +
        '<span class="timeline-open-hint">VIEW ON EVIDENCE MAP →</span>' +
      '</button>';
  });

  target.innerHTML = html;
}
  function renderAll() {
  renderSummary();
  renderEvidenceMap();
  renderEvidenceTimeline();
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

      var saved = (results[0] && results[0].investigation) || {};
      data = {
        links: saved.links || [],
        contradictions: saved.contradictions || [],
        suspects: saved.suspects || {},
        theories: saved.theories || []
      };
      evidence = results[1] || [];
      var currentName = String(results[3].name || "").toLowerCase();

      players = (results[2].players || []).filter(function (name) {
        return String(name).toLowerCase() !== currentName;
      });

      ["linkEvidenceA", "linkEvidenceB", "contradictionA",
       "contradictionB", "deductionEvidence"].forEach(function (id) {
        var select = $(id);
        if (select) select.innerHTML = evidenceOptions();
      });

      var deductionSuspect = $("deductionSuspect");
      if (deductionSuspect) {
        deductionSuspect.innerHTML =
          '<option value="">Choose a suspect…</option>' +
          players.map(function (name) {
            return '<option value="' + esc(name) + '">' + esc(name) + '</option>';
          }).join("");
      }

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

var saveDeduction = $("saveDeduction");

if (saveDeduction) {
  saveDeduction.addEventListener("click", async function () {
    var suspect = selectedValue("deductionSuspect");
    var motive = selectedValue("deductionMotive").trim();
    var method = selectedValue("deductionMethod").trim();
    var confidence = selectedValue("deductionConfidence");
    var evidenceSelect = $("deductionEvidence");

    var supportingEvidence = evidenceSelect
      ? Array.from(evidenceSelect.selectedOptions).map(function (option) {
          return option.value;
        })
      : [];

    if (!suspect || !motive || !method || !supportingEvidence.length) {
      alert("Choose a suspect, explain the motive and method, and attach at least one piece of evidence.");
      return;
    }

    var record = {
      title: "Deduction: " + suspect,
      body: "My current explanation for the case.",
      suspect: suspect,
      motive: motive,
      method: method,
      confidence: confidence,
      evidence: supportingEvidence,
      kind: "deduction"
    };

    data.theories.push(record);

    var status = $("deductionStatus");

    try {
      await saveAll();

      $("deductionMotive").value = "";
      $("deductionMethod").value = "";
      evidenceSelect.selectedIndex = -1;

      if (status) {
        status.textContent =
          "Saved privately. Add another deduction whenever your thinking changes.";
      }

      notify("Deduction saved to your private file");
    } catch (error) {
      data.theories.pop();

      if (status) status.textContent =
        "Could not save: " + error.message;

      alert(error.message);
    }
  });
}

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
  "[data-map-evidence],[data-timeline-evidence],[data-remove-link],[data-remove-contradiction],[data-remove-theory],[data-save-suspect]"
);
      if (!button) return;
      if (button.hasAttribute("data-timeline-evidence")) {
  mapSelection = button.getAttribute("data-timeline-evidence");
  renderEvidenceMap();
  renderEvidenceTimeline();

  var map = $("investigationMapDetail");
  if (map) {
    map.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  return;
}
      if (button.hasAttribute("data-map-evidence")) {
  mapSelection = button.getAttribute("data-map-evidence");
  renderEvidenceMap();
  renderEvidenceTimeline();
  return;
}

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
