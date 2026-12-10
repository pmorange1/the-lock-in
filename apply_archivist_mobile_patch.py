from pathlib import Path

ROOT = Path(".")
HTML = ROOT / "web/index.html"
CSS = ROOT / "web/styles.css"
JS = ROOT / "web/app.js"

html = HTML.read_text(encoding="utf-8")
css = CSS.read_text(encoding="utf-8")
js = JS.read_text(encoding="utf-8")

# 1. Replace the existing Archivist Today header.
old_html = """  <section id="view-today">
    <p class="eyebrow red">Messages due</p>
    <div class="heading-row">
      <div>
        <h1 id="dayTitle" class="serif">Today</h1>
        <p id="caseSub" class="muted"></p>
      </div>
      <div id="dateLabel" class="muted"></div>
    </div>
    <div id="dayPills" class="day-pills"></div>
    <div class="hero">
      <p class="eyebrow">Case</p>
      <h2 id="bannerTitle" class="serif">No active case</h2>
      <p id="bannerMeta"></p>
      <span class="stamp">GM ONLY</span>
    </div>
"""

new_html = """  <section id="view-today">
    <div class="mobile-command">
      <div class="command-kicker">
        <span class="pulse-dot"></span>
        ARCHIVIST CONTROL ROOM
        <span class="command-lock">PRIVATE</span>
      </div>

      <div class="command-title-row">
        <div>
          <p class="eyebrow red">The investigation is live</p>
          <h1 id="dayTitle" class="serif">Today</h1>
          <p id="caseSub" class="muted"></p>
        </div>
        <div id="dateLabel" class="command-date muted"></div>
      </div>

      <div class="command-case">
        <span class="case-mark">CASE</span>
        <div>
          <b id="bannerTitle" class="serif">No active case</b>
          <small id="bannerMeta"></small>
        </div>
        <span class="stamp">GM ONLY</span>
      </div>

      <div class="command-stats">
        <div class="command-stat">
          <span>DUE NOW</span>
          <b id="dashDue">—</b>
          <small>Messages</small>
        </div>
        <div class="command-stat">
          <span>POSTED</span>
          <b id="dashPosted">—</b>
          <small>Released</small>
        </div>
        <div class="command-stat">
          <span>PLAYERS</span>
          <b id="dashPlayers">—</b>
          <small>In the case</small>
        </div>
      </div>

      <div class="command-section-head">
        <span>QUICK ACCESS</span>
        <small>Choose an operation</small>
      </div>

      <div class="quick-actions">
        <button class="quick-action" data-jump="journey">
          <span>◷</span><b>Schedule</b>
          <small>Timeline and releases</small>
        </button>
        <button class="quick-action" data-jump="players">
          <span>♟</span><b>Players</b>
          <small>Inbox and abilities</small>
        </button>
        <button class="quick-action" data-jump="files">
          <span>▤</span><b>Evidence</b>
          <small>Case files</small>
        </button>
        <button class="quick-action" data-jump="setup">
          <span>⚙</span><b>Setup</b>
          <small>Roster and controls</small>
        </button>
      </div>

      <div class="command-section-head">
        <span>FIELD ACTIVITY</span>
        <button id="refreshDashboard" class="text-action" type="button">
          Refresh ↻
        </button>
      </div>

      <div id="dashboardActivity" class="activity-feed">
        <p class="empty">Checking for recent activity…</p>
      </div>
    </div>

    <p class="eyebrow red">Messages due</p>
    <div id="dayPills" class="day-pills"></div>
"""

if old_html not in html:
    raise SystemExit(
        "STOP: The expected Today section was not found. "
        "No files have been changed."
    )

# 2. Add the mobile-first visual design.
style_marker = "/* Mobile-first Archivist command dashboard */"

styles = """
/* Mobile-first Archivist command dashboard */

.mobile-command {
  margin: 0 0 1.35rem;
  padding: 1rem;
  border: 1px solid #51412d;
  border-radius: 18px;
  background:
    radial-gradient(ellipse at 90% 0%, rgba(116,57,37,.22), transparent 48%),
    linear-gradient(155deg, #211d18, #171512 78%);
  box-shadow: 0 12px 34px rgba(0,0,0,.22);
}

.command-kicker,
.command-section-head {
  display: flex;
  align-items: center;
  gap: .5rem;
  font-size: .64rem;
  letter-spacing: .14em;
  font-weight: 800;
  color: var(--gold);
}

.command-kicker { margin-bottom: .85rem; }

.command-lock {
  margin-left: auto;
  border: 1px solid rgba(208,106,88,.55);
  color: #e58b79;
  border-radius: 5px;
  padding: .15rem .35rem;
  font-size: .57rem;
}

.pulse-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #d66b56;
  box-shadow: 0 0 0 4px rgba(214,107,86,.13);
  display: inline-block;
}

.command-title-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: .5rem;
}

.command-title-row h1 { font-size: 2.15rem; }
.command-date { font-size: .75rem; text-align: right; }

.command-case {
  display: flex;
  align-items: center;
  gap: .7rem;
  padding: .8rem;
  margin: .9rem 0;
  background: linear-gradient(110deg, #34271d, #211b16);
  border: 1px solid #665035;
  border-radius: 12px;
  min-width: 0;
}

.command-case > div { min-width: 0; flex: 1; }
.command-case b {
  display: block;
  font-size: 1.2rem;
  line-height: 1.1;
  overflow-wrap: anywhere;
}

.command-case small {
  display: block;
  color: var(--muted);
  font-size: .75rem;
  margin-top: .25rem;
}

.case-mark {
  font-size: .58rem;
  letter-spacing: .12em;
  color: var(--gold);
  border: 1px solid #80633b;
  padding: .4rem;
  border-radius: 6px;
}

.command-case .stamp {
  font-size: .55rem;
  letter-spacing: .1em;
  color: #df8877;
  white-space: nowrap;
}

.command-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: .5rem;
  margin: .85rem 0 1rem;
}

.command-stat {
  padding: .65rem .55rem;
  background: rgba(255,255,255,.035);
  border: 1px solid #3e352a;
  border-radius: 10px;
  min-width: 0;
}

.command-stat span,
.command-stat small {
  display: block;
  color: var(--muted);
  font-size: .58rem;
  letter-spacing: .09em;
  font-weight: 700;
}

.command-stat b {
  display: block;
  color: #f2d59b;
  font-family: var(--serif);
  font-size: 1.7rem;
  line-height: 1.1;
  margin: .12rem 0;
}

.command-stat small {
  font-size: .65rem;
  letter-spacing: 0;
  font-weight: 400;
}

.command-section-head {
  justify-content: space-between;
  margin: .9rem 0 .5rem;
}

.command-section-head small {
  font-size: .65rem;
  letter-spacing: 0;
  text-transform: none;
  color: var(--muted);
  font-weight: 500;
}

.quick-actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: .5rem;
}

.quick-action {
  display: grid;
  grid-template-columns: 2rem 1fr;
  grid-template-rows: auto auto;
  align-items: center;
  text-align: left;
  gap: 0 .55rem;
  padding: .65rem;
  background: #26221c;
  border: 1px solid #40372b;
  border-radius: 11px;
  min-width: 0;
  cursor: pointer;
}

.quick-action:active {
  transform: scale(.98);
  border-color: var(--gold);
}

.quick-action > span {
  grid-row: 1 / 3;
  display: grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  border-radius: 8px;
  background: #382b1d;
  color: var(--gold);
  font-size: 1.1rem;
}

.quick-action b { font-size: .82rem; }

.quick-action small {
  font-size: .64rem;
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.text-action {
  border: 0;
  background: transparent;
  color: var(--gold);
  font-size: .72rem;
  font-weight: 700;
  padding: .35rem;
}

.activity-feed { display: grid; gap: .4rem; }

.activity-item {
  display: flex;
  align-items: flex-start;
  gap: .6rem;
  padding: .55rem .6rem;
  border: 1px solid #383128;
  border-radius: 9px;
  background: rgba(255,255,255,.025);
}

.activity-mark {
  width: 1.7rem;
  height: 1.7rem;
  flex: 0 0 1.7rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: #392a20;
  color: #e0b96e;
}

.activity-copy { min-width: 0; flex: 1; }
.activity-copy b { display: block; font-size: .76rem; line-height: 1.3; }
.activity-copy small {
  display: block;
  color: var(--muted);
  font-size: .66rem;
  margin-top: .15rem;
}

@media (min-width: 700px) {
  .mobile-command { padding: 1.25rem; }
  .quick-actions { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .command-stats { max-width: 34rem; }
}

@media (max-width: 380px) {
  .mobile-command { padding: .8rem; }
  .command-stat { padding: .55rem .4rem; }
  .command-stat b { font-size: 1.45rem; }
  .quick-action { padding: .55rem; }
  .command-case .stamp { display: none; }
}
"""

if style_marker not in css:
    css += "\n" + styles

# 3. Add dashboard functions.
insert_point = "function renderJourney(){"

functions = """
function renderDashboardStats() {
  var dueHost = $("dueList");
  var postedHost = $("sentList");

  if ($("dashDue")) {
    $("dashDue").textContent = String(
      dueHost ? dueHost.querySelectorAll(".message-card").length : 0
    );
  }

  if ($("dashPosted")) {
    $("dashPosted").textContent = String(
      postedHost ? postedHost.querySelectorAll(".message-card").length : 0
    );
  }

  if ($("dashPlayers")) {
    $("dashPlayers").textContent = String(
      players().length || (DATA && DATA.total) || 0
    );
  }
}

async function loadDashboardActivity() {
  var host = $("dashboardActivity");
  if (!host) return;

  try {
    var results = await Promise.all([
      api("/api/gm/ability-log"),
      api("/api/gm/office-hours")
    ]);

    var uses = (results[0].uses || []).map(function(u) {
      return {
        kind: "ability",
        title: (u.player || "A player") + " used " +
          (u.name || u.key || "an ability"),
        meta: u.date || "Ability activity",
        sort: u.date || ""
      };
    });

    var questions = (results[1].questions || []).map(function(q) {
      return {
        kind: "question",
        title: (q.player || "A player") +
          " contacted the Archivist",
        meta: q.status === "answered"
          ? "Answered"
          : "Awaiting your reply",
        sort: q.at || ""
      };
    });

    var items = uses.concat(questions)
      .sort(function(a, b) {
        return String(b.sort).localeCompare(String(a.sort));
      })
      .slice(0, 5);

    host.innerHTML = items.map(function(item) {
      return '<div class="activity-item">' +
        '<span class="activity-mark">' +
        (item.kind === "ability" ? "✦" : "?") +
        '</span><div class="activity-copy"><b>' +
        esc(item.title) +
        '</b><small>' + esc(item.meta) +
        '</small></div></div>';
    }).join("") ||
      '<p class="empty">No player activity yet.</p>';

  } catch (error) {
    host.innerHTML =
      '<p class="empty">Activity is temporarily unavailable. ' +
      'Open Players to refresh the inbox.</p>';
  }
}
"""

if insert_point not in js:
    raise SystemExit("STOP: renderJourney() not found. No files changed.")

if "function renderDashboardStats()" not in js:
    js = js.replace(insert_point, functions + "\n" + insert_point, 1)

# 4. Connect shortcut buttons and refresh control.
init_anchor = "  bindSubtabs();"

if init_anchor not in js:
    raise SystemExit("STOP: bindSubtabs() initialisation point not found.")

if 'document.querySelectorAll("[data-jump]")' not in js:
    js = js.replace(
        init_anchor,
        init_anchor + """
  document.querySelectorAll("[data-jump]").forEach(function(button) {
    button.addEventListener("click", function() {
      view(button.dataset.jump);
    });
  });

  if ($("refreshDashboard")) {
    $("refreshDashboard").addEventListener(
      "click", loadDashboardActivity
    );
  }
""",
        1
    )

# 5. Load dashboard data after the existing app data.
load_anchor = '  loadData().catch(function(e){toast(e.message);});'

if load_anchor not in js:
    raise SystemExit("STOP: loadData() startup point not found.")

if "var dashboardObserver=new MutationObserver" not in js:
    js = js.replace(
        load_anchor,
        """  loadData().then(function() {
    renderDashboardStats();
    loadDashboardActivity();
  }).catch(function(e) {
    toast(e.message);
  });

  var dashboardObserver = new MutationObserver(renderDashboardStats);

  ["dueList", "sentList"].forEach(function(id) {
    if ($(id)) {
      dashboardObserver.observe($(id), {
        childList: true,
        subtree: true
      });
    }
  });""",
        1
    )

# Write only after all required anchors have been checked.
HTML.write_text(html.replace(old_html, new_html), encoding="utf-8")
CSS.write_text(css, encoding="utf-8")
JS.write_text(js, encoding="utf-8")

print("Archivist mobile dashboard patch applied.")
print("Changed: web/index.html, web/styles.css, web/app.js")
