/* Extends GM Player hub with final-vote panel + lock controls */
(function () {
  function $(id) { return document.getElementById(id); }

  async function loadFinalVotesPanel() {
    try {
      var fv = await api("/api/gm/final-votes");
      if ($("finalVotesMeta")) {
        $("finalVotesMeta").textContent =
          (fv.received || 0) +
          " / " +
          (fv.voters || 0) +
          " votes in · majority " +
          (fv.majority || "—") +
          (fv.locked ? " · LOCKED" : " · open");
      }
      if ($("finalVotesList")) {
        $("finalVotesList").innerHTML =
          (fv.players || [])
            .map(function (p) {
              var line;
              if (p.submitted) {
                line = "→ <b>" + esc(p.vote || "—") + "</b>";
                if (p.exposed && p.exposed.length)
                  line += " · secrets: " + esc(p.exposed.join(", "));
                if (p.lookout_path) line += " · path " + esc(p.lookout_path);
              } else {
                line = '<span class="muted">no ballot yet</span>';
              }
              return (
                '<div class="panel" style="margin:.4rem 0;padding:.65rem"><b>' +
                esc(p.name) +
                "</b> " +
                line +
                "</div>"
              );
            })
            .join("") || '<p class="empty">No votes yet.</p>';
      }
    } catch (e) {
      if ($("finalVotesList"))
        $("finalVotesList").innerHTML =
          '<p class="error">' + esc(e.message) + "</p>";
    }
  }

  async function closeVoting(lock) {
    try {
      await api(
        lock ? "/api/gm/final-votes/close" : "/api/gm/final-votes/open",
        { method: "POST", body: "{}" }
      );
      toast(lock ? "Voting closed — ballots sealed." : "Voting reopened.");
      if (typeof loadInbox === "function") loadInbox();
      else loadFinalVotesPanel();
    } catch (e) {
      toast(e.message);
    }
  }

  async function lockMoment(kind, locked) {
    try {
      await api(
        "/api/gm/moments/lock?kind=" +
          encodeURIComponent(kind) +
          "&locked=" +
          (locked ? "true" : "false"),
        { method: "POST", body: "{}" }
      );
      toast(kind + " " + (locked ? "locked" : "reopened"));
      if (typeof loadInbox === "function") loadInbox();
    } catch (e) {
      toast(e.message);
    }
  }

  function wrapInbox() {
    if (typeof loadInbox !== "function") return;
    if (loadInbox.__voteWrapped) return;
    var original = loadInbox;
    loadInbox = async function () {
      await original();
      await loadFinalVotesPanel();
    };
    loadInbox.__voteWrapped = true;
  }

  function bind() {
    wrapInbox();
    if ($("btnCloseVoting"))
      $("btnCloseVoting").onclick = function () {
        closeVoting(true);
      };
    if ($("btnOpenVoting"))
      $("btnOpenVoting").onclick = function () {
        closeVoting(false);
      };
    if ($("btnLockSuspects"))
      $("btnLockSuspects").onclick = function () {
        lockMoment("suspects", true);
      };
    if ($("btnLockChallenge"))
      $("btnLockChallenge").onclick = function () {
        lockMoment("challenge", true);
      };
  }

  if (document.readyState === "loading")
    document.addEventListener("DOMContentLoaded", bind);
  else bind();
})();
