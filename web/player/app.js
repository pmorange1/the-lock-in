/* The Lock-In — player app (single script; replaces the v52–v54 patch scripts). */
(function () {
"use strict";
var ME = null, DAY = 1, selectedAbility = null;
var EVIDENCE = [], EV_NOTES = {}, OPEN_EV = null, PUBLIC_ITEMS = [];

var INBOX_ITEMS = [];
var INBOX_READ = {};
var INBOX_KNOWN = {};
var INBOX_BASELINED = false;
var INBOX_TIMER = null;
var INBOX_REFRESHING = false;
var HOUSE_ANNOUNCEMENTS_TIMER = null;
var ANNOUNCEMENT_UNREAD_COUNT = 0;
var ANNOUNCEMENTS_BASELINED = false;
var ANNOUNCEMENTS_KNOWN = {};
var ANNOUNCEMENTS_UNREAD = {};
var RELEASES_KNOWN = {};
var RELEASES_UNREAD = {};
var RELEASES_BASELINED = false;
var RELEASE_UNREAD_COUNT = 0;
var HOUSE_CHAT_UNREAD_COUNT = 0;
var HOUSE_CHAT_KNOWN = {};
var HOUSE_CHAT_BASELINED = false;
var HOUSE_CHAT_UNREAD = {};
var SUB_TABS = ["abilities", "ask", "chat", "moments", "notebook", "schedule"];
var TABS = ["home", "dossier", "evidence", "conversations", "more"].concat(SUB_TABS);


var ACCOUNT_TOKEN_KEY = "lockin_account_token";
var ACCOUNT_TOKEN = null;
var ACCOUNT_GAME_ID = null;
var ACCOUNT_RELEASES_TIMER = null;
var ACCOUNT_RELEASES_REFRESHING = false;
var PASSWORD_CHANGE_TOKEN = null;

function accountMessage(id, message) {
  var el = $(id);
  if (!el) return;
  el.textContent = message || "";
  el.hidden = !message;
}

function accountPanel(show) {
  if ($("accountAccess")) $("accountAccess").hidden = !!show;
  if ($("accountJoinPanel")) $("accountJoinPanel").hidden = !show;
    if ($("passwordChangePanel")) $("passwordChangePanel").hidden = true;
}

function saveAccountToken(token) {
  ACCOUNT_TOKEN = token || null;
  try {
    if (ACCOUNT_TOKEN) {
      localStorage.setItem(ACCOUNT_TOKEN_KEY, ACCOUNT_TOKEN);
    } else {
      localStorage.removeItem(ACCOUNT_TOKEN_KEY);
    }
  } catch (e) {}
}

async function accountRequest(path, payload) {
  var headers = { "Content-Type": "application/json" };
  if (ACCOUNT_TOKEN) {
    headers.Authorization = "Bearer " + ACCOUNT_TOKEN;
  }

  var response = await fetch(path, {
    method: payload === null ? "GET" : "POST",
    headers: headers,
    body: payload === null ? undefined : JSON.stringify(payload)
  });

  var raw = await response.text();
  var data = null;
  try { data = raw ? JSON.parse(raw) : null; } catch (e) {}

  if (!response.ok) {
    var message = data && (data.detail || data.message);
    if (typeof message === "object") message = JSON.stringify(message);
    throw new Error(message || raw || "Account request failed.");
  }
  return data || {};
}

  async function loadUpcomingGames() {
  var list = $("upcomingGamesList");
  if (!list) return;

  list.textContent = "Loading upcoming games…";

  try {
    var result = await accountRequest("/api/upcoming-games", null);
    var enrolmentResult = await accountRequest(
      "/api/upcoming-games/my-enrolments",
      null
    );
    var enrolments = enrolmentResult.enrolments || [];
    var games = (result.games || []).filter(function (game) {
      return game.status === "open";
    });

    list.textContent = "";

    if (!games.length) {
      list.textContent = "There are no upcoming games published yet.";
      return;
    }

    games.forEach(function (game) {
      var card = document.createElement("div");
      card.className = "upcoming-game-card";

      var title = document.createElement("h4");
      title.textContent = game.title;

      var date = document.createElement("p");
      date.className = "muted small";
      date.textContent = "Start date: " + game.start_date;

      var nameLabel = document.createElement("label");
      nameLabel.textContent = "Name for this game";

      var nameInput = document.createElement("input");
      nameInput.type = "text";
      nameInput.maxLength = 40;
      nameInput.placeholder = "Enter your game name";
      nameLabel.appendChild(nameInput);

      var joinButton = document.createElement("button");
      joinButton.type = "button";
      joinButton.className = "btn";
      joinButton.textContent = "Join this game";

      var joinStatus = document.createElement("p");
      joinStatus.className = "muted small";

      var existingEnrolment = enrolments.find(function (item) {
        return item.upcoming_game_id === game.id;
      });

      if (existingEnrolment) {
        nameInput.value = existingEnrolment.player_name;
        nameInput.disabled = true;
        joinButton.textContent = "Enrolled";
        joinButton.disabled = true;
        joinStatus.textContent = "You're enrolled in this game.";
      }

      joinButton.addEventListener("click", async function () {
        var playerName = nameInput.value.trim();

        if (!playerName) {
          joinStatus.textContent = "Please enter your game name.";
          return;
        }

        joinButton.disabled = true;
        joinStatus.textContent = "Joining game…";

        try {
          await accountRequest("/api/upcoming-games/enrol", {
            upcoming_game_id: game.id,
            player_name: playerName
          });

          joinStatus.textContent = "You're enrolled in this game.";
          nameInput.disabled = true;
          joinButton.textContent = "Enrolled";
        } catch (e) {
          joinStatus.textContent = e.message || "Could not join this game.";
          joinButton.disabled = false;
        }
      });

      card.appendChild(title);
      card.appendChild(date);
      card.appendChild(nameLabel);
      card.appendChild(joinButton);
      card.appendChild(joinStatus);
      list.appendChild(card);
    });
  } catch (e) {
    list.textContent = "Could not load upcoming games. Please try again.";
  }
}
  
async function loadActiveGame() {
  var panel = $("activeGamePanel");
  if (!panel) return;

  panel.hidden = true;

  try {
    var result = await accountRequest("/api/account/active-game", null);
    var game = result.game || {};
    var player = result.player || {};

    setText("activeGameTitle", game.title || "Your current game");
    setText("activeGameDate", game.start_date
      ? "Start date: " + game.start_date
      : "");
    setText("activePlayerName", player.player_name || "");
    setText("activePlayerRole",
      String(player.role_key || "").replace(/_/g, " ")
        .replace(/\b\w/g, function (letter) {
          return letter.toUpperCase();
        })
    );
    setText("activePlayerDossier", player.dossier || "");

    var dossier = $("activePlayerDossier");
    if (dossier) dossier.style.whiteSpace = "pre-wrap";

    panel.hidden = false;
    ACCOUNT_GAME_ID = result.game_id;
    loadReleaseState();
    loadAnnouncementState();
    loadHouseChatState();
    ANNOUNCEMENT_UNREAD_COUNT = Object.keys(ANNOUNCEMENTS_UNREAD).length;
    var openButton = $("btnOpenPlayerGame");

    if (openButton) {
      openButton.onclick = async function () {
        openButton.disabled = true;

        try {
          await loadMe();
          showApp();
          tab("home");

          
        } catch (e) {
          accountMessage(
            "accountJoinErr",
            e.message || "Could not open your game."
          );
        } finally {
          openButton.disabled = false;
        }
      };
    }
    await loadAccountGameReleases(result.game_id);
    await loadAccountFinalVote(result.game_id);
    await loadAccountHouseOpportunities(result.game_id);
    await loadAccountSealedBallot(result.game_id);
    await loadAccountMoments(result.game_id);

    if (ACCOUNT_RELEASES_TIMER) {
      clearInterval(ACCOUNT_RELEASES_TIMER);
    }

    ACCOUNT_RELEASES_TIMER = setInterval(function () {
      if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) {
        loadAccountGameReleases(ACCOUNT_GAME_ID);
      }
    }, 30000);
  } catch (e) {
    if (e.message && e.message.indexOf("active game yet") !== -1) {
      return;
    }
    console.error("Could not load active game:", e);
  }
}
  
async function loadAccountGameReleases(gameId) {
  var publicList = $("accountPublicReleases");
  var privateList = $("accountPrivateReleases");

  if (!publicList || !privateList || !gameId) return;
  if (!ACCOUNT_TOKEN || ACCOUNT_GAME_ID !== gameId) return;
  if (ACCOUNT_RELEASES_REFRESHING) return;

  function renderReleases(container, items, emptyText) {
    container.textContent = "";

    if (!Array.isArray(items) || !items.length) {
      var empty = document.createElement("p");
      empty.className = "muted small";
      empty.textContent = emptyText;
      container.appendChild(empty);
      return;
    }

    items.forEach(function (item) {
      var card = document.createElement("div");
      card.className = "release-message";

      var message = document.createElement("p");
      message.textContent =
        item.payload && item.payload.message
          ? item.payload.message
          : "";

      message.style.whiteSpace = "pre-wrap";
      card.appendChild(message);

      var date = document.createElement("p");
      date.className = "muted small";
      date.textContent = item.send_at || "";
      card.appendChild(date);

      container.appendChild(card);
    });
  }

  try {
    var result = await accountRequest(
      "/api/account/games/" + encodeURIComponent(gameId) + "/releases",
      null
    );
    if (!ACCOUNT_TOKEN || ACCOUNT_GAME_ID !== gameId) return;
    var releaseItems = (result.public || [])
      .concat(result.private || []);

    releaseItems.forEach(function(item) {
      var id = item.schedule_id;
      if (!id) return;

      if (RELEASES_BASELINED && !RELEASES_KNOWN[id]) {
        RELEASES_UNREAD[id] = true;
      }

      RELEASES_KNOWN[id] = true;
    });

    RELEASES_BASELINED = true;
    RELEASE_UNREAD_COUNT = Object.keys(RELEASES_UNREAD).length;
    saveReleaseState();
    renderInbox();

    renderReleases(
      publicList,
      result.public,
      "No house messages have been released yet."
    );

    renderReleases(
      privateList,
      result.private,
      "No private messages have been released yet."
    );
    } catch (error) {
      publicList.textContent = "Could not load house messages.";
      privateList.textContent = "Could not load private messages.";
      console.error("Could not load account game releases:", error);
    } finally {
      ACCOUNT_RELEASES_REFRESHING = false;
    }
  }

  // ---------------------------------------------------------------- House opportunities
  async function loadAccountHouseOpportunities(gameId) {
    var panel = $("accountHouseOpportunitiesPanel");
    var list = $("accountHouseOpportunitiesList");
    if (!panel || !list || !gameId) return;
    var result;
    try {
      result = await accountRequest(
        "/api/account/games/" + encodeURIComponent(gameId) + "/house-opportunities", null);
    } catch (e) {
      panel.hidden = true;
      return;
    }
    var opps = Object.keys(result.opportunities || {}).map(function (k) {
      return result.opportunities[k];
    }).filter(function (o) { return o.kind === "challenge" || o.key === "contested_record"; });
    panel.hidden = !opps.length;
    if (!opps.length) return;
    opps.sort(function (a, b) { return (b.opened_at || "").localeCompare(a.opened_at || ""); });
    var published = result.published || [];
    list.innerHTML = opps.map(function (o) {
      var mine = o.my_response;
      var open = o.status === "open" && !mine;
      var isPublic = !o.target;
      var closes = o.closes_at ? new Date(o.closes_at).toLocaleString([], {
        weekday: "short", hour: "2-digit", minute: "2-digit" }) : "";
      var html = '<div class="house-opp" data-opp="' + esc(o.opportunity_id) + '">';
      html += '<p>' + esc(o.text) + '</p>';
      html += '<p class="muted small">' + esc(o.counterplay || "") +
        (o.status === "open" ? " Closes " + esc(closes) + "." : " Closed.") + '</p>';
      if ((o.replies || []).length) {
        html += '<ul class="house-replies">' + o.replies.map(function (r) {
          return '<li><strong>' + esc(r.mine ? "You" : r.name) + '</strong> ' + esc(r.text) + '</li>';
        }).join("") + '</ul>';
      }
      if (mine) {
        html += '<p class="muted small">' + (mine.accepted ?
          (mine.reply ? "You replied." : "You took part.") : "You declined.") + '</p>';
      } else if (open && o.key === "contested_record") {
        html += '<label>Cite a second published record<select data-second>' +
          '<option value="">Choose a record</option>' +
          published.filter(function (p) { return p.id !== o.evidence_id; }).map(function (p) {
            return '<option value="' + esc(p.id) + '">' + esc(p.title) + '</option>';
          }).join("") + '</select></label>' +
          '<button type="button" class="btn" data-act="accept">Cite it</button>';
      } else if (open && isPublic) {
        var needs = o.key === "open_question";
        html += '<label>' + (needs ? "Your reply to the House" : "Add a reply to the House (optional)") +
          '<textarea rows="3" maxlength="600" data-reply></textarea></label>' +
          '<div class="row"><button type="button" class="btn" data-act="accept">' +
          (needs ? "Post reply" : "Take part") + '</button>' +
          '<button type="button" class="btn secondary" data-act="decline">Decline</button></div>';
      } else if (open) {
        html += '<div class="row"><button type="button" class="btn" data-act="accept">Accept</button>' +
          '<button type="button" class="btn secondary" data-act="decline">Decline</button></div>';
      }
      html += '<p class="error" data-err hidden></p></div>';
      return html;
    }).join("");
    list.querySelectorAll("[data-act]").forEach(function (button) {
      button.onclick = async function () {
        var card = button.closest("[data-opp]");
        var err = card.querySelector("[data-err]");
        var replyBox = card.querySelector("[data-reply]");
        var second = card.querySelector("[data-second]");
        var accept = button.getAttribute("data-act") === "accept";
        err.hidden = true;
        button.disabled = true;
        try {
          await accountRequest(
            "/api/account/games/" + encodeURIComponent(gameId) + "/house-opportunities/" +
            encodeURIComponent(card.getAttribute("data-opp")) + "/respond",
            {
              accepted: accept,
              reply: accept && replyBox ? replyBox.value : null,
              second_evidence_id: accept && second ? second.value || null : null
            });
          toast(accept ? "Sent to the House." : "Declined. No penalty.");
          await loadAccountHouseOpportunities(gameId);
        } catch (e) {
          err.textContent = e.message || "Could not send that.";
          err.hidden = false;
          button.disabled = false;
        }
      };
    });
  }

  // ---------------------------------------------------------------- sealed ballot
  function renderChoices(host, name, options, selected, withNone) {
    var rows = (withNone ? [{ key: "", label: "No answer" }] : []).concat(options || []);
    host.innerHTML = rows.map(function (o) {
      return '<label class="choice"><input type="radio" name="' + name + '" value="' + esc(o.key) + '"' +
        ((selected || "") === o.key ? " checked" : "") + '> ' + esc(o.label) + '</label>';
    }).join("");
  }

  async function loadAccountSealedBallot(gameId) {
    var panel = $("accountSealedBallotPanel");
    if (!panel || !gameId) return;
    var ballot;
    try {
      ballot = (await accountRequest(
        "/api/account/games/" + encodeURIComponent(gameId) + "/final-ballot", null)).ballot;
    } catch (e) {
      panel.hidden = true;
      return;
    }
    var mine = ballot.my_ballot;
    if (!ballot.open && !mine && ballot.sealed) { panel.hidden = true; return; }
    panel.hidden = false;
    var form = $("accountSealedBallotForm");
    var receipt = $("accountSealedBallotReceipt");
    var status = $("accountSealedBallotStatus");
    var names = {};
    (ballot.suspects || []).forEach(function (g) { names[g.account_id] = g.name; });
    var motives = {};
    (ballot.options || []).forEach(function (o) { motives[o.key] = o.label; });
    var stake = ballot.stake_question;

    if (mine) {
      form.hidden = true;
      receipt.hidden = false;
      var stakeLine = "";
      if (stake) {
        var picked = (stake.options || []).filter(function (o) { return o.key === ballot.my_stake_guess; })[0];
        stakeLine = '<p class="muted small">What the Archivist was protecting: ' +
          esc(picked ? picked.label : "you didn't answer") + '</p>';
      }
      receipt.innerHTML = '<p><strong>Your ballot is locked.</strong></p>' +
        (mine.abstain ? '<p>You abstained.</p>' :
          '<p>Killer: ' + esc(names[mine.killer] || "Guest") + '<br>Motive: ' +
          esc(motives[mine.motive] || mine.answer || "") + '</p>') + stakeLine;
      status.textContent = ballot.sealed ? "Ballots stay sealed until the reveal." : "The ballot has been revealed.";
      if (!ballot.sealed && ballot.result) {
        receipt.innerHTML += '<p class="muted small">House result: ' + esc(ballot.result.result || "") + '</p>';
      }
      return;
    }
    if (!ballot.sealed) {
      form.hidden = true;
      receipt.hidden = false;
      status.textContent = "Voting has closed.";
      receipt.innerHTML = '<p class="muted small">You did not lock a ballot.</p>';
      return;
    }
    receipt.hidden = true;
    form.hidden = false;
    status.textContent = "One ballot each. It stays sealed until the reveal; no one can see how you voted.";
    var killer = $("accountSealedBallotKiller");
    killer.innerHTML = '<option value="">Choose a guest</option>' + (ballot.suspects || []).map(function (g) {
      return '<option value="' + esc(g.account_id) + '">' + esc(g.name) + '</option>';
    }).join("");
    renderChoices($("accountSealedBallotMotives"), "ballotMotive", ballot.options, null, false);
    $("accountSealedBallotStakeWrap").hidden = !stake;
    if (stake) renderChoices($("accountSealedBallotStake"), "ballotStake", stake.options, "", true);
    var abstain = $("accountSealedBallotAbstain");
    abstain.checked = false;
    abstain.onchange = function () {
      killer.disabled = abstain.checked;
      $("accountSealedBallotMotives").querySelectorAll("input").forEach(function (i) { i.disabled = abstain.checked; });
    };
    abstain.onchange();
    var button = $("btnAccountSealedBallot");
    button.disabled = false;
    button.onclick = async function () {
      var err = $("accountSealedBallotError");
      err.hidden = true;
      var motive = document.querySelector('input[name="ballotMotive"]:checked');
      var guess = document.querySelector('input[name="ballotStake"]:checked');
      if (!abstain.checked && (!killer.value || !motive)) {
        err.textContent = "Choose a Killer and a motive, or abstain.";
        err.hidden = false;
        return;
      }
      if (!window.confirm("Lock your ballot? It can't be changed afterwards.")) return;
      button.disabled = true;
      try {
        await accountRequest("/api/account/games/" + encodeURIComponent(gameId) + "/final-ballot", {
          killer: abstain.checked ? null : killer.value,
          motive: abstain.checked ? null : motive.value,
          abstain: abstain.checked,
          archivist_stake: guess && guess.value ? guess.value : null
        });
        toast("Ballot locked.");
        await loadAccountSealedBallot(gameId);
      } catch (e) {
        err.textContent = e.message || "Could not lock your ballot.";
        err.hidden = false;
        button.disabled = false;
      }
    };
  }
  async function loadAccountFinalVote(gameId) {
  var panel = $("accountFinalVotePanel");
  if (!panel || !gameId) return;

  try {
    var result = await accountRequest(
      "/api/account/games/" + encodeURIComponent(gameId) + "/final-vote",
      null
    );

    panel.hidden = false;

    var submission = result.submission || {};
    var choice = $("accountFinalVoteChoice");

    if (choice) {
      choice.textContent = "";

      var placeholder = document.createElement("option");
      placeholder.value = "";
      placeholder.textContent = "Choose a player";
      choice.appendChild(placeholder);

      (result.cast || []).forEach(function(name) {
        if (name === result.player) return;

        var option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        choice.appendChild(option);
      });

      choice.value = submission.vote || "";
    }

    if ($("accountFinalExposed")) {
      $("accountFinalExposed").value =
        (submission.exposed || []).join(", ");
    }

    if ($("accountFinalMentionsBonus")) {
      $("accountFinalMentionsBonus").checked =
        !!submission.mentions_bonus;
    }

    if ($("accountFinalRumourInfluenced")) {
      $("accountFinalRumourInfluenced").checked =
        !!submission.rumour_influenced;
    }

    if ($("accountFinalPlantReal")) {
      $("accountFinalPlantReal").checked =
        !!submission.treated_plant_as_real;
    }

    if ($("accountFinalLookoutWrap")) {
      $("accountFinalLookoutWrap").hidden =
        !result.needs_lookout_path;
    }

    if ($("accountFinalLookoutPath")) {
      $("accountFinalLookoutPath").value =
        submission.lookout_path || "";
    }

    var isDoubleDealer = result.role === "double_dealer";

    if ($("accountFinalDoubleDealerWrap")) {
      $("accountFinalDoubleDealerWrap").hidden = !isDoubleDealer;
    }

    if ($("accountFinalDoubleDealerChoice")) {
      $("accountFinalDoubleDealerChoice").value =
        submission.choice || "";
    }

    var canVote = result.opened && !result.locked;

    setText(
      "accountFinalVoteStatus",
      result.locked
        ? "Final voting is closed."
        : !result.opened
          ? "Final voting opens at 09:30 on Day 5."
          : result.submitted
            ? "Your ballot has been submitted. You can update it until 20:30."
            : "Final voting is open. Submit your answer by 20:30."
    );

    [
      "accountFinalVoteChoice",
      "accountFinalExposed",
      "accountFinalMentionsBonus",
      "accountFinalRumourInfluenced",
      "accountFinalPlantReal",
      "accountFinalLookoutPath",
      "accountFinalDoubleDealerChoice",
      "btnAccountFinalVote"
    ].forEach(function(id) {
      var el = $(id);
      if (el) el.disabled = !canVote;
    });

    accountMessage("accountFinalVoteError", "");

    accountMessage(
      "accountFinalVoteReceipt",
      result.receipt || ""
    );

  } catch (error) {
    console.error("Could not load account final vote:", error);
    accountMessage(
      "accountFinalVoteError",
      "Could not load final voting information."
    );
  }
}
  async function submitAccountFinalVote() {
  if (!ACCOUNT_GAME_ID) return;

  var button = $("btnAccountFinalVote");
  if (button) button.disabled = true;

  accountMessage("accountFinalVoteError", "");
  accountMessage("accountFinalVoteReceipt", "");

  var payload = {
    vote: ($("accountFinalVoteChoice") || {}).value || "",
    exposed: (($("accountFinalExposed") || {}).value || "")
      .split(",")
      .map(function(name) { return name.trim(); })
      .filter(Boolean),
    mentions_bonus: !!($("accountFinalMentionsBonus") || {}).checked,
    rumour_influenced: !!($("accountFinalRumourInfluenced") || {}).checked,
    treated_plant_as_real: !!($("accountFinalPlantReal") || {}).checked,
    lookout_path: ($("accountFinalLookoutPath") || {}).value || null,
    choice: ($("accountFinalDoubleDealerChoice") || {}).value || null
  };

  try {
    await accountRequest(
      "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/final-vote",
      payload
    );

    await loadAccountFinalVote(ACCOUNT_GAME_ID);
    await loadAccountHouseOpportunities(ACCOUNT_GAME_ID);
    await loadAccountSealedBallot(ACCOUNT_GAME_ID);

    accountMessage(
      "accountFinalVoteReceipt",
      "Your ballot has been submitted successfully."
    );

  } catch (error) {
    accountMessage(
      "accountFinalVoteError",
      error.message || "Could not submit your ballot."
    );

    await loadAccountFinalVote(ACCOUNT_GAME_ID);
    await loadAccountHouseOpportunities(ACCOUNT_GAME_ID);
    await loadAccountSealedBallot(ACCOUNT_GAME_ID);
  }
}
  
async function loadAccountMoments(gameId) {
  var panel = $("accountMomentsPanel");
  if (!panel || !gameId) return;

  try {
    var result = await accountRequest(
      "/api/account/games/" + encodeURIComponent(gameId) + "/moments",
      null
    );

    panel.hidden = false;

    function fillSelect(id, names, savedValue) {
      var select = $(id);
      if (!select) return;

      var current = select.value;
      select.textContent = "";

      var placeholder = document.createElement("option");
      placeholder.value = "";
      placeholder.textContent = "Choose an option";
      select.appendChild(placeholder);

      names.forEach(function(item) {
        var option = document.createElement("option");
        option.value = String(item.value);
        option.textContent = item.label;
        select.appendChild(option);
      });

      select.value = savedValue || current || "";
    }

    var cast = (result.cast || [])
      .filter(function(name) { return name !== result.player; })
      .map(function(name) {
        return { value: name, label: name };
      });

    var suspects = Array.isArray(result.suspects)
      ? result.suspects : [];

    fillSelect("accountSuspectA", cast, suspects[0]);
    fillSelect("accountSuspectB", cast, suspects[1]);

    var evidence = (result.evidence || []).map(function(item) {
      return {
        value: item.no,
        label: "E" + item.no + " — " + item.title
      };
    });

    fillSelect(
      "accountChallengeChoice",
      evidence,
      result.challenge == null ? "" : result.challenge
    );

    var locks = result.locks || {};
    var commitments = result.commitments || {};

    var suspectsLocked = !!locks.suspects;
    var challengeLocked = !!locks.challenge;
    var suspectsSaved = suspects.length === 2;
    var challengeSaved = result.challenge != null;

    setText(
      "accountSuspectsStatus",
      suspectsLocked
        ? "Suspect declarations are now locked."
        : suspectsSaved
          ? "Your two suspects have been sealed."
          : "Choose two different players before the Day 3 recap."
    );

    setText(
      "accountChallengeStatus",
      challengeLocked
        ? "The evidence challenge is now locked."
        : challengeSaved
          ? "Your evidence challenge has been sealed."
          : "Choose one piece of evidence before the Day 4 result."
    );

    ["accountSuspectA", "accountSuspectB", "btnAccountSuspects"]
      .forEach(function(id) {
        var el = $(id);
        if (el) el.disabled = suspectsLocked || suspectsSaved;
      });

    ["accountChallengeChoice", "btnAccountChallenge"]
      .forEach(function(id) {
        var el = $(id);
        if (el) el.disabled = challengeLocked || challengeSaved;
      });

    var role = result.role_key;

    var lookout = $("accountLookoutCommitment");
    if (lookout) lookout.hidden = role !== "lookout";

    var doubleDealer = $("accountDoubleDealerCommitment");
    if (doubleDealer) doubleDealer.hidden = role !== "double_dealer";

    var lookoutSaved = !!commitments.lookout_path;
    var doubleDealerSaved = !!commitments.double_dealer;

    if ($("accountLookoutCommitmentChoice")) {
      $("accountLookoutCommitmentChoice").value =
        commitments.lookout_path || "";
      $("accountLookoutCommitmentChoice").disabled = lookoutSaved;
    }

    if ($("btnAccountLookoutCommitment")) {
      $("btnAccountLookoutCommitment").disabled = lookoutSaved;
    }

    setText(
      "accountLookoutCommitmentStatus",
      lookoutSaved ? "Your private choice is sealed." : ""
    );

    if ($("accountDoubleDealerCommitmentChoice")) {
      $("accountDoubleDealerCommitmentChoice").value =
        commitments.double_dealer || "";
      $("accountDoubleDealerCommitmentChoice").disabled = doubleDealerSaved;
    }

    if ($("btnAccountDoubleDealerCommitment")) {
      $("btnAccountDoubleDealerCommitment").disabled = doubleDealerSaved;
    }

    setText(
      "accountDoubleDealerCommitmentStatus",
      doubleDealerSaved ? "Your private choice is sealed." : ""
    );

    accountMessage("accountSuspectsError", "");
    accountMessage("accountChallengeError", "");

  } catch (error) {
    console.error("Could not load investigation decisions:", error);
    accountMessage(
      "accountSuspectsError",
      "Could not load investigation decisions."
    );
  }
}

async function submitAccountMoment(path, payload, errorId) {
  if (!ACCOUNT_GAME_ID) return;

  accountMessage(errorId, "");

  try {
    await accountRequest(
      "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) + "/" + path,
      payload
    );

    await loadAccountMoments(ACCOUNT_GAME_ID);

  } catch (error) {
    accountMessage(errorId, error.message || "Could not save your decision.");
    await loadAccountMoments(ACCOUNT_GAME_ID);
  }
}

async function submitAccountSuspects() {
  var a = ($("accountSuspectA") || {}).value || "";
  var b = ($("accountSuspectB") || {}).value || "";

  if (!a || !b || a === b) {
    accountMessage(
      "accountSuspectsError",
      "Choose two different players."
    );
    return;
  }

  await submitAccountMoment(
    "suspects",
    { suspect_a: a, suspect_b: b },
    "accountSuspectsError"
  );
}

async function submitAccountChallenge() {
  var number = Number(
    ($("accountChallengeChoice") || {}).value
  );

  if (!Number.isInteger(number) || number <= 0) {
    accountMessage(
      "accountChallengeError",
      "Choose a valid piece of evidence."
    );
    return;
  }

  await submitAccountMoment(
    "challenge",
    { evidence_no: number },
    "accountChallengeError"
  );
}

async function submitAccountCommitment(key, value, errorId) {
  if (!value) {
    accountMessage(errorId, "Please make your choice first.");
    return;
  }

  await submitAccountMoment(
    "commitment",
    { key: key, value: value },
    errorId
  );
}


  async function accountLogin(register) {
  var email = (($("accountEmail") || {}).value || "").trim();
  var password = ($("accountPassword") || {}).value || "";

  accountMessage("accountErr", "");
  accountMessage("accountStatus", "");

  if (!email || !password) {
    accountMessage("accountErr", "Enter your email address and password.");
    return;
  }

  var button = $(register ? "btnAccountRegister" : "btnAccountLogin");
  if (button) button.disabled = true;

  accountMessage("accountStatus", register
    ? "Creating your account…"
    : "Signing you in…");

  try {
    var result = await accountRequest(
      register ? "/api/account/register" : "/api/account/login",
      { email: email, password: password }
    );

    if (result.must_change_password) {
      saveAccountToken(null);
      PASSWORD_CHANGE_TOKEN = result.password_change_token || null;

      if (!PASSWORD_CHANGE_TOKEN) {
        throw new Error("Password reset token was not returned.");
      }

      if ($("accountPassword")) $("accountPassword").value = "";
      if ($("accountAccess")) $("accountAccess").hidden = true;
      if ($("accountJoinPanel")) $("accountJoinPanel").hidden = true;
      if ($("passwordChangePanel")) $("passwordChangePanel").hidden = false;

      accountMessage("accountStatus", "");
      accountMessage("passwordChangeErr", "");
      accountMessage("passwordChangeStatus", "");
      return;
    }

    if (!result.token) {
      throw new Error("No account session was returned.");
    }

    saveAccountToken(result.token);
    if ($("accountPassword")) $("accountPassword").value = "";

    accountMessage("accountStatus", "");
    accountPanel(true);
      await loadUpcomingGames();
      await loadActiveGame();
      await loadAccountArchivistGames();

  } catch (e) {
    accountMessage("accountStatus", "");
    accountMessage("accountErr", e.message || "Could not sign in.");
  } finally {
    if (button) button.disabled = false;
  }
}
async function submitPasswordChange() {
  var password = ($("newAccountPassword") || {}).value || "";
  var confirm = ($("confirmAccountPassword") || {}).value || "";

  accountMessage("passwordChangeErr", "");
  accountMessage("passwordChangeStatus", "");

  if (!PASSWORD_CHANGE_TOKEN) {
    accountMessage("passwordChangeErr", "Please sign in again.");
    return;
  }

  if (password.length < 12) {
    accountMessage("passwordChangeErr", "Your password must be at least 12 characters.");
    return;
  }

  if (password !== confirm) {
    accountMessage("passwordChangeErr", "The passwords do not match.");
    return;
  }

  var button = $("btnPasswordChange");
  if (button) button.disabled = true;

  accountMessage("passwordChangeStatus", "Securing your account…");

  try {
    var result = await accountRequest("/api/account/change-password", {
      password_change_token: PASSWORD_CHANGE_TOKEN,
      new_password: password
    });

    if (!result.token) {
      throw new Error("A secure account session was not returned.");
    }

    PASSWORD_CHANGE_TOKEN = null;
    saveAccountToken(result.token);

    if ($("newAccountPassword")) $("newAccountPassword").value = "";
    if ($("confirmAccountPassword")) $("confirmAccountPassword").value = "";

    accountMessage("passwordChangeStatus", "");
    accountPanel(true);
    await loadAccountArchivistGames();
    accountMessage("accountJoinStatus", "Password updated. Your account is secure.");
  } catch (e) {
    accountMessage("passwordChangeStatus", "");
    accountMessage("passwordChangeErr", e.message || "Could not change password.");
  } finally {
    if (button) button.disabled = false;
  }
}
async function loadAccountArchivistGames() {
  var panel = $("accountArchivistPanel");
  var list = $("accountArchivistGames");
  var detail = $("accountArchivistDetail");

  if (!panel || !list || !ACCOUNT_TOKEN) return;

  panel.hidden = false;
  list.textContent = "Loading your assigned games…";
  if (detail) {
    detail.hidden = true;
    detail.innerHTML = "";
  }

  try {
    var result = await accountRequest(
      "/api/account/archivist-games",
      null
    );
    var games = result.games || [];

    list.innerHTML = "";

    if (!games.length) {
      list.textContent = "No games are currently assigned to your Archivist account.";
      return;
    }

    games.forEach(function (game) {
      var card = document.createElement("div");
      card.className = "upcoming-game-card";

      var title = document.createElement("h4");
      title.textContent = game.title || "Untitled game";
      card.appendChild(title);

      var date = document.createElement("p");
      date.className = "muted small";
      date.textContent = "Start date: " + (game.start_date || "Not set");
      card.appendChild(date);

      var status = document.createElement("p");
      status.className = "muted small";
      status.textContent = "Status: " + (game.status || "Unknown");
      card.appendChild(status);

      if (game.status === "starting" || game.status === "started") {
        var button = document.createElement("button");
        button.type = "button";
        button.className = "btn";
        button.textContent = "Open Archivist file";
        button.addEventListener("click", function () {
          openAccountArchivistGame(game.id, button);
        });
        card.appendChild(button);
      } else {
        var waiting = document.createElement("p");
        waiting.className = "muted small";
        waiting.textContent = "The Archivist file becomes available when the game starts.";
        card.appendChild(waiting);
      }

      list.appendChild(card);
    });
  } catch (e) {
    list.textContent = e.message || "Could not load your Archivist games.";
  }
}

async function openAccountArchivistGame(gameId, button) {
  var detail = $("accountArchivistDetail");
  if (!detail || !gameId) return;

  if (button) button.disabled = true;

  detail.hidden = false;
  detail.innerHTML = "";
  detail.textContent = "Opening your secure Archivist file…";

  try {
    var record = await accountRequest(
      "/api/account/archivist-games/" + encodeURIComponent(gameId),
      null
    );

    detail.innerHTML = "";

    var heading = document.createElement("h3");
    heading.textContent = (record.game && record.game.title)
      ? record.game.title
      : "Archivist game file";
    detail.appendChild(heading);

    function addFileSection(title, value, initiallyOpen) {
      var section = document.createElement("details");
      section.className = "archivist-file-section";
      section.open = !!initiallyOpen;

      var summary = document.createElement("summary");
      summary.textContent = title;
      section.appendChild(summary);

      var content = document.createElement("pre");
      content.textContent = typeof value === "string"
        ? value
        : JSON.stringify(value == null ? [] : value, null, 2);
      section.appendChild(content);

      detail.appendChild(section);
    }

    addFileSection("Player roster", record.roster || [], true);
    addFileSection("Master schedule", record.schedule || [], false);
    addFileSection("Archivist master file", record.master_file || "", false);
    addFileSection("Release history", record.release_audit || [], false);
    addFileSection("Game verification", record.verification || {}, false);

  } catch (e) {
    detail.innerHTML = "";
    var error = document.createElement("p");
    error.className = "error";
    error.textContent = e.message || "Could not open the Archivist file.";
    detail.appendChild(error);
  } finally {
    if (button) button.disabled = false;
  }
}

function accountSignOut() {
  if (ACCOUNT_RELEASES_TIMER) {
    clearInterval(ACCOUNT_RELEASES_TIMER);
    ACCOUNT_RELEASES_TIMER = null;
  }
  ACCOUNT_GAME_ID = null;

  RELEASES_KNOWN = {};
  RELEASES_UNREAD = {};
  RELEASES_BASELINED = false;
  RELEASE_UNREAD_COUNT = 0;

  ANNOUNCEMENTS_KNOWN = {};
  ANNOUNCEMENTS_UNREAD = {};
  ANNOUNCEMENTS_BASELINED = false;
  ANNOUNCEMENT_UNREAD_COUNT = 0;

  saveAccountToken(null);
  renderInbox();

  NOTEBOOK_NOTES = [];
  NOTEBOOK_AVAILABLE = false;
  nbClearForm();
  PASSWORD_CHANGE_TOKEN = null;
  accountPanel(false);
  accountMessage("accountJoinErr", "");
  accountMessage("accountJoinStatus", "");
  if ($("accountPassword")) $("accountPassword").value = "";
  if ($("newAccountPassword")) $("newAccountPassword").value = "";
  if ($("confirmAccountPassword")) $("confirmAccountPassword").value = "";
  if ($("passwordChangePanel")) $("passwordChangePanel").hidden = true;
  showJoin();
}


function $(id) { return document.getElementById(id); }
function esc(v) {
  return String(v == null ? "" : v)
    .replace(/&/g, "\u0026amp;").replace(/</g, "\u0026lt;")
    .replace(/>/g, "\u0026gt;").replace(/"/g, "\u0026quot;");
}
/* WhatsApp-style markup from the engine (*bold*, _italic_, `mono`), escaped first. */
function fmt(v) {
  var h = esc(v);
  h = h.replace(/`([^`\n]+)`/g, "<code>$1</code>");
  h = h.replace(/(^|[\s(>\u2014-])\*([^*\n]+)\*/g, "$1<b>$2</b>");
  h = h.replace(/(^|[\s(>\u2014-])_([^_\n]+)_/g, "$1<i>$2</i>");
  return h.replace(/\n/g, "<br>");
}
function setText(id, v) { var el = $(id); if (el) el.textContent = v == null ? "" : String(v); }
function setHtml(id, v) { var el = $(id); if (el) el.innerHTML = v; }
function errHtml(e) { return '<p class="error">' + esc((e && e.message) || e || "Something went wrong") + "</p>"; }

function toast(msg) {
  var el = $("toast"); if (!el) return;
  el.textContent = String(msg || "");
  el.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(function () { el.hidden = true; }, 3000);
}
window.toast = toast;


/* ---------- session ---------- */
function showJoin() {
  document.body.classList.add("is-join");
  document.body.classList.remove("app-ready");
  if ($("view-join")) $("view-join").hidden = false;
  if ($("appShell")) $("appShell").hidden = true;
}
function mountAccountVotingPanels() {
  if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) return;

  var host = $("tab-moments");
  if (!host) return;

  var moments = $("accountMomentsPanel");
  var finalVote = $("accountFinalVotePanel");

  if (moments) {
    moments.hidden = false;
    host.appendChild(moments);
  }

  // These two show themselves only when the game has something in them.
  ["accountHouseOpportunitiesPanel", "accountSealedBallotPanel"].forEach(function (id) {
    if ($(id)) host.appendChild($(id));
  });

  if (finalVote) {
    finalVote.hidden = false;
    host.appendChild(finalVote);
  }

  host.querySelectorAll(".moment-card").forEach(function(card) {
    card.hidden = true;
  });
}
  
function showApp() {
  document.body.classList.remove("is-join");
  document.body.classList.add("app-ready");

  if ($("view-join")) $("view-join").hidden = true;
  if ($("appShell")) $("appShell").hidden = false;
    mountAccountVotingPanels();
    loadHouseAnnouncements();

  if (HOUSE_ANNOUNCEMENTS_TIMER) {
    clearInterval(HOUSE_ANNOUNCEMENTS_TIMER);
  }

  HOUSE_ANNOUNCEMENTS_TIMER = setInterval(function () {
    if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) loadHouseAnnouncements();
  }, 15000);
  startInboxWatcher();
}
function joinError(msg) {
  var s = $("joinStatus"); if (s) s.hidden = true;
  var e = $("joinErr"); if (!e) return;
  e.hidden = !msg; e.textContent = msg || "";
}
function joinStatus(msg) {
  var s = $("joinStatus"); if (!s) return;
  s.hidden = !msg; s.textContent = msg || "";
}


async function loadMe() {
  
  if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) { 
    var gamePath = "/api/account/games/" +
      encodeURIComponent(ACCOUNT_GAME_ID);

    var accountDossier = await accountRequest(
      gamePath + "/dossier", null
    );

    var accountToday = await accountRequest(
      gamePath + "/today", null
    );

    ME = {
      name: accountDossier.name,
      role_key: accountDossier.role_key,
      is_archivist: false,
      is_killer: accountDossier.is_killer,
      id_no: (accountDossier.dossier || {}).lock_id,
      case_code: ACCOUNT_GAME_ID,
      current_day: accountToday.current_day || 1
    };
  }
  window.ME = ME;
  DAY = ME.current_day || 1;

  setText("meName", ME.name || "—");

  // Start with a safe fallback, then load the actual assigned character role.
  var assignedRole = ME.is_archivist ? "Archivist" : "";

  if (!ME.is_archivist) {
    try {
      var dossier;

      if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) {
        dossier = await accountRequest(
          "/api/account/games/" +
            encodeURIComponent(ACCOUNT_GAME_ID) +
            "/dossier",
          null
        );
      }
      assignedRole = dossier.role_name || (dossier.dossier && dossier.dossier.role_name) || "";
    } catch (e) {
      console.warn("Could not load assigned role:", e);
    }
  }

  setText("meRole", assignedRole || "Role pending");
  setText("dashCharName", ME.name || "Your character");
  setText("dashCharRole", assignedRole || "Role pending");
  renderDashboard();

  var id = ME.id_no;
  setText(
    "playerIdBadge",
    id == null || id === ""
      ? "ID —"
      : (/^id\b/i.test(String(id)) ? String(id) : "ID #" + id)
  );

  return ME;
}

/* ---------- Player case inbox ---------- */

function inboxStorageKey() {
  return "lockin_inbox_v1:" +
    ((ME && ME.case_code) || "") + ":" +
    ((ME && ME.name) || "").toLowerCase();
}

function inboxLoadState() {
  try {
    var saved = JSON.parse(localStorage.getItem(inboxStorageKey()) || "{}");

    INBOX_KNOWN = {};
    INBOX_READ = {};

    (saved.known || []).forEach(function (id) {
      INBOX_KNOWN[id] = true;
    });

    (saved.read || []).forEach(function (id) {
      INBOX_READ[id] = true;
    });

    INBOX_BASELINED = !!saved.baselined;
  } catch (e) {
    INBOX_KNOWN = {};
    INBOX_READ = {};
    INBOX_BASELINED = false;
  }
}

function inboxSaveState() {
  try {
    localStorage.setItem(inboxStorageKey(), JSON.stringify({
      known: Object.keys(INBOX_KNOWN),
      read: Object.keys(INBOX_READ),
      baselined: INBOX_BASELINED
    }));
  } catch (e) {
    console.warn("Could not save inbox state:", e);
  }
}

function inboxUnreadCount() {
  return INBOX_ITEMS.filter(function (item) {
    return !INBOX_READ[item.id];
  }).length;
}

function renderInbox() {
  var count = inboxUnreadCount();
  var unreadEvidenceCount = INBOX_ITEMS.filter(function(item) {
    return item.type === "evidence" && !INBOX_READ[item.id];
  }).length;

  dashMeta(
    "dashEvidenceMeta",
    unreadEvidenceCount
      ? unreadEvidenceCount + " new"
      : "",
    true
  );
  var badge = $("evidenceInboxBadge");
  var notificationBadge = $("notificationCountBadge");
  var alert = $("inboxAlert");
  var alertText = $("inboxAlertText");

  if (badge) {
    badge.textContent =
      unreadEvidenceCount > 99 ? "99+" : String(unreadEvidenceCount);
    badge.hidden = unreadEvidenceCount === 0;
  }

var totalUnread =
  count +
  ANNOUNCEMENT_UNREAD_COUNT +
  RELEASE_UNREAD_COUNT +
  HOUSE_CHAT_UNREAD_COUNT;

var chatBadge = $("chatNoticeBadge");
if (chatBadge) {
  chatBadge.textContent =
    HOUSE_CHAT_UNREAD_COUNT > 99
      ? "99+"
      : String(HOUSE_CHAT_UNREAD_COUNT);
  chatBadge.hidden = HOUSE_CHAT_UNREAD_COUNT === 0;
}
  dashMeta(
    "dashChatMeta",
    HOUSE_CHAT_UNREAD_COUNT
      ? HOUSE_CHAT_UNREAD_COUNT + " new"
      : "",
    true
  );

  if (notificationBadge) {
    notificationBadge.textContent =
      totalUnread > 99 ? "99+" : String(totalUnread);
    notificationBadge.hidden = totalUnread === 0;
  }
  if (alert) {
    alert.hidden = count === 0;
  }
  dashMeta("dashInboxMeta", count ? count + " new" : "", true);

  if (alertText && count > 0) {
    alertText.textContent =
      count + " new " + (count === 1 ? "item" : "items") +
      " waiting in your case inbox.";
  }

  var host = $("inboxList");
  if (!host) return;

  if (!INBOX_ITEMS.length) {
    host.innerHTML =
      '<div class="inbox-empty">' +
        '<span class="inbox-empty-icon">✉</span>' +
        '<span class="eyebrow">CASE CORRESPONDENCE</span>' +
        '<strong>No new correspondence</strong>' +
        '<p>Evidence, House announcements and replies from the Archivist will be filed here when they arrive.</p>' +
        '<span class="inbox-empty-stamp">ALL CAUGHT UP</span>' +
      '</div>';
    return;
  }

  var orderedInboxItems = INBOX_ITEMS.slice().reverse();

  orderedInboxItems.sort(function (a, b) {
    function priority(item) {
      var unread = !INBOX_READ[item.id];

      if (unread && item.type === "evidence") return 0;
      if (unread && item.type === "ask") return 1;
      if (unread) return 2;
      return 3;
    }

    return priority(a) - priority(b);
  });

  host.innerHTML = orderedInboxItems.map(function (item) {
    var unread = !INBOX_READ[item.id];

    return (
      '<button type="button" class="inbox-item' +
        (unread ? ' is-unread' : '') +
        '" data-inbox-item="' + esc(item.id) + '">' +

        '<span class="inbox-item-icon inbox-icon-' +
          esc(item.type) + '">' +
          (
            item.type === "evidence"
              ? "▤"
              : item.type === "private"
                ? "↗"
                : item.type === "ask"
                  ? "✎"
                  : "✉"
          ) +
        '</span>' +

        '<span class="inbox-item-copy">' +
          (unread && item.type === "evidence"
            ? '<span class="inbox-new-evidence">NEW EVIDENCE</span>'
            : '') +
          '<span class="inbox-item-type">' +
            esc(
              item.type === "private"
                ? "PRIVATE REPLY"
                : item.type === "message"
                    ? "HOUSE MESSAGE"
                    : item.type === "ask"
                      ? "ARCHIVIST REPLY"
                      : "NEW EXHIBIT"
            ) +
            (item.day ? " · DAY " + esc(item.day) : "") +
          '</span>' +
          '<strong>' + esc(item.title) + '</strong>' +
          '<small>' + esc(item.preview || "Open to examine this item.") + '</small>' +
        '</span>' +

        (unread ? '<span class="inbox-unread-dot"></span>' : '') +
        '<span class="inbox-item-arrow">›</span>' +
      '</button>'
    );
  }).join("");
}

function collectInboxItems(today, evidence) {
  var items = [];

  // Public group messages.
  (today.public_items || []).forEach(function (message) {
    if (!message.id) return;

    items.push({
      id: "message:" + message.id,
      type: "message",
      sourceId: String(message.id),
      title: message.title || "House message",
      preview: message.preview || "",
      text: message.text || message.preview || "",
      day: today.current_day || DAY
    });
  });

// Private ability replies and anonymous tips.
  (today.private_items || []).forEach(function (message) {
    if (!message.id) return;

    items.push({
      id: "private:" + message.id,
      type: "private",
      sourceId: String(message.id),
      title: message.title || "Private message",
      preview: message.preview || message.text || "",
      text: message.text || message.preview || "",
      day: message.day || today.current_day || DAY
    });
  });

  // House exhibits, private drops and player discoveries.
  (evidence || []).forEach(function (item) {
    var source = evSource(item);
    var key = evKey(item);

    if (!key) return;

    var id = "evidence:" + source + ":" + key;

    items.push({
      id: id,
      type: "evidence",
      source: source,
      key: key,
      title: item.title || "New exhibit",
      preview: item.text || "",
      day: item.day || today.current_day || DAY
    });
  });

  return items;
}

async function refreshInbox() {
  if (
    INBOX_REFRESHING ||
    !ACCOUNT_TOKEN ||
    !ACCOUNT_GAME_ID ||
    !ME
  ) return;

  INBOX_REFRESHING = true;
  var refreshGameId = ACCOUNT_GAME_ID;
  var refreshToken = ACCOUNT_TOKEN;

  try {
    var gamePath = "/api/account/games/" +
      encodeURIComponent(ACCOUNT_GAME_ID);

    var results = await Promise.all([
      accountRequest(gamePath + "/today", null),
      accountRequest(gamePath + "/public-evidence", null)
    ]);
    if (
      !ACCOUNT_TOKEN ||
      ACCOUNT_TOKEN !== refreshToken ||
      ACCOUNT_GAME_ID !== refreshGameId
    ) return;
    var today = results[0] || {};
    
// Keep the visible case board synchronised with newly released evidence.
var homePanel = $("tab-home");

if (homePanel && !homePanel.hidden) {
  var incomingDay = Number(today.current_day || DAY);

  if (incomingDay !== Number(DAY)) {
    // A new game day has begun: refresh the complete Today screen.
    loadHome();
  } else {
    // Same day: update the public summary and talking points.
    renderHomeBriefing(today);
  }
}

    var evidence = Array.isArray(results[1])
      ? results[1]
      : (results[1] && results[1].evidence) || [];

    var items = collectInboxItems(today, evidence);
    // Add answered Archivist questions to the same Inbox.
    try {
      var askResult = await accountRequest(
        gamePath + "/office-hours",
        null
      );

      (askResult.history || []).forEach(function (q) {
        var answer = q.reply || q.answer;
        if (q.id == null || !answer) return;

        items.push({
          id: "ask:" + q.id,
          type: "ask",
          section: "ask",
          title: "The Archivist has replied",
          preview: q.question || "Your question has been answered.",
          text: answer,
          question: q.question || q.q || ""
        });
      });
    } catch (askError) {
      console.warn("Ask notifications could not be refreshed:", askError);
    }
    if (
      !ACCOUNT_TOKEN ||
      ACCOUNT_TOKEN !== refreshToken ||
      ACCOUNT_GAME_ID !== refreshGameId
    ) return;

    // First visit: establish a baseline, rather than flagging
    // the entire existing case file as new.
    if (!INBOX_BASELINED) {
      items.forEach(function (item) {
        INBOX_KNOWN[item.id] = true;
      });

      INBOX_BASELINED = true;
    } else {
      items.forEach(function (item) {
        if (!INBOX_KNOWN[item.id]) {
          INBOX_KNOWN[item.id] = true;
          delete INBOX_READ[item.id];
        }
      });
    }

    INBOX_ITEMS = items;
    inboxSaveState();
    renderInbox();

    } catch (e) {
      console.warn("Inbox refresh failed:", e);
    } finally {
      INBOX_REFRESHING = false;
    }
  }

function startInboxWatcher() {
  if (INBOX_TIMER) clearInterval(INBOX_TIMER);

  inboxLoadState();
  refreshInbox();
  refreshHouseChatNotifications();

  // Check for newly released items while the player app is open.
  INBOX_TIMER = setInterval(function () {
  refreshInbox();
  refreshHouseChatNotifications();
}, 25000);
}

function stopInboxWatcher() {
  if (INBOX_TIMER) {
    clearInterval(INBOX_TIMER);
    INBOX_TIMER = null;
  }
}

async function openInboxItem(id) {
  var item = INBOX_ITEMS.filter(function (x) {
    return x.id === id;
  })[0];

  if (!item) return;

  // Mark this particular item as read, not the whole inbox.
  INBOX_READ[item.id] = true;
  inboxSaveState();
  renderInbox();

  closeSheets();

  if (item.type === "message" || item.type === "private") {
    setText(
      "intelKind",
      item.type === "private" ? "PRIVATE REPLY" : "HOUSE MESSAGE"
    );
    setText("intelTitle", item.title);
    setHtml("intelBody", fmt(item.text || item.preview || ""));
    openSheet("intelModal");
    return;
  }
  if (item.type === "ask") {
    tab("ask");
    return;
  }

  // Open the actual evidence exhibit.
  tab("evidence", true);
  await loadEvidence();

  var index = EVIDENCE.findIndex(function (e) {
    return evSource(e) === item.source &&
      evKey(e) === item.key;
  });

  if (index >= 0) {
    openEvidence(index);
  } else {
    toast("This exhibit is no longer available.");
  }
}

function openInbox() {
  renderInbox();
  openSheet("inboxModal");
}
/* ---------- navigation ---------- */
function tab(name, skipLoad) {
  if (TABS.indexOf(name) === -1) name = "home";
  TABS.forEach(function (t) { var p = $("tab-" + t); if (p) p.hidden = t !== name; });
  var navTarget = SUB_TABS.indexOf(name) !== -1 ? "more" : name;
  document.querySelectorAll(".tabbar .tab").forEach(function (b) {
    var on = b.getAttribute("data-tab") === navTarget;
    b.classList.toggle("active", on);
    if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
    if (name !== "chat" && HOUSE_CHAT_TIMER) {
    clearInterval(HOUSE_CHAT_TIMER);
    HOUSE_CHAT_TIMER = null;
  }
  closeSheets();
  window.scrollTo(0, 0);
  if (name === "home") loadHome();
  else if (name === "dossier") loadDossier();
  else if (name === "evidence" && !skipLoad) loadEvidence();
  else if (name === "abilities") loadAbilities();
  else if (name === "ask") loadAsk();
  else if (name === "chat") openHouseChat();
  else if (name === "moments") {
    if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) {
      loadAccountMoments(ACCOUNT_GAME_ID);
      loadAccountFinalVote(ACCOUNT_GAME_ID);
      loadAccountHouseOpportunities(ACCOUNT_GAME_ID);
      loadAccountSealedBallot(ACCOUNT_GAME_ID);
    } else {
      loadMoments();
    }
  }
  else if (name === "conversations") {
    renderConversationList();
    loadConversationPlayers();
  }
  else if (name === "notebook") loadNotebook();
  else if (name === "schedule") renderSchedule();
}

/* ---------- Dashboard + schedule ---------- */
var DAY_PLAN = [
  { title: "Arrival", text: "Read your file and meet the house. Nobody knows everything." },
  { title: "The board fills", text: "Evidence arrives. Compare what you know with what others claim." },
  { title: "Name two suspects", text: "Group moment: record your top two suspects in Final Voting." },
  { title: "Challenge an exhibit", text: "Group moment: challenge one piece of evidence you think is false." },
  { title: "The final vote", text: "Cast your vote for the Killer before voting closes. Then the reveal." }
];

function dashMeta(id, text, alert) {
  var el = $(id);
  if (!el) return;
  el.textContent = text || "";
  el.hidden = !text;
  el.classList.toggle("is-alert", !!(text && alert));
}

function scheduleDate(iso) {
  if (!iso) return "";
  var d = new Date(String(iso).slice(0, 10) + "T12:00:00");
  if (isNaN(d)) return "";
  return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
}

function renderDashboard() {
  var total = (ME && ME.total_days) || 5;
  dashMeta("dashScheduleMeta", "Day " + DAY + " of " + total);
  var vote = DAY >= 3 ? "Today" : "Day 3";
  dashMeta("dashVoteMeta", vote, DAY >= 3);
}

function renderSchedule() {
  var host = $("scheduleList");
  if (!host) return;
  var dates = (ME && ME.dates) || [];
  host.innerHTML = DAY_PLAN.map(function (p, i) {
    var n = i + 1;
    var state = n < DAY ? "done" : n === DAY ? "today" : "later";
    var tag = state === "today" ? "TODAY" : state === "done" ? "DONE" : "AHEAD";
    return '<li class="schedule-day is-' + state + '"' + (state === "today" ? ' aria-current="step"' : "") + '>' +
      '<span class="schedule-num">' + n + '</span>' +
      '<div><p class="schedule-when">DAY ' + n + (dates[i] ? " \u00b7 " + esc(scheduleDate(dates[i])) : "") +
      '<span class="schedule-tag">' + tag + '</span></p>' +
      '<strong>' + esc(p.title) + '</strong><p>' + esc(p.text) + '</p></div></li>';
  }).join("");
}

/* ---------- Today ---------- */
var DAY_TASKS = {
  1: "Read your file on My story, then talk to people. Nobody knows everything.",
  2: "Evidence is on the board. Compare what you know with what others claim.",
  3: "Group moment: name your top two suspects in More \u2192 Votes.",
  4: "Group moment: challenge one piece of evidence you think is false.",
  5: "Final day: cast your vote for the Killer before voting closes."
};


function renderHomeBriefing(d) {
  var briefing = d.case_briefing || {};

  setHtml(
    "homeSummary",
    briefing.summary
      ? "<p>" + fmt(briefing.summary) + "</p>"
      : '<p class="muted">The public case briefing is being prepared.</p>'
  );

  var points = briefing.talking_points || [];
  var pointsHost = $("dailyTalkingPoints");

  if (pointsHost) {
    pointsHost.innerHTML = points.length
      ? '<p class="talking-points-heading">CONSIDER THESE QUESTIONS</p><ul>' +
        points.map(function(point) {
          return "<li>" + esc(point) + "</li>";
        }).join("") +
        "</ul>"
      : "";
  }
}

  
async function loadHome() {
  loadHouseAnnouncements();

  try {
    var d;

    if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) {
      d = await accountRequest(
        "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/today",
        null
      );
    }

    DAY = d.current_day || DAY || 1;
    renderDashboard();
    setText("caseHeroDay", "DAY " + DAY);
    var total = d.total_days || 5;
    var briefing = d.case_briefing || {};

    setText("homeDayNum", DAY);
    setText("homeDayTitle", "Day " + DAY);
    setText("actionDay", DAY);

    var hero = $("caseHero");
    if (hero) {
      var key = String(d.venue || d.location_key || d.case_id || "cotswolds")
        .toLowerCase()
        .replace(/[^a-z0-9]/g, "");

      hero.setAttribute("data-loc", key);

      var art = hero.querySelector(".case-hero-art");
      if (art) {
        art.style.backgroundImage = 'url("/player/locations/' + key + '.jpg")';
        art.style.backgroundSize = "cover";
        art.style.backgroundPosition = "center 40%";
      }

      setText("caseHeroVenue", d.venue || d.case_name || "");
      hero.hidden = false;
    }

    // Public case briefing only.
      renderHomeBriefing(d);

    // Day-specific activity.
    var titles = {
      1: "Get to know the house",
      2: "Compare the evidence",
      3: "Name your suspects",
      4: "Challenge the evidence",
      5: "Make your final decision"
    };

    var actions = {
      1: "Start forming your own picture of the people involved. Listen carefully and compare what people tell you.",
      2: "Look for differences between accounts. Consider what is established and what still needs explaining.",
      3: "Choose your two leading suspects and consider the public information supporting your choices.",
      4: "Identify one piece of evidence you believe may be unreliable and consider why.",
      5: "Decide who you believe is the Killer and submit your final vote."
    };

    var own = d.role_guidance;
    setText("dailyActionTitle", own ? own.title : (titles[DAY] || titles[1]));
    setText("dailyActionText", own ? own.text : (actions[DAY] || actions[1]));

  

    var actionButton = $("dailyActionButton");
    if (actionButton) {
      actionButton.hidden = DAY < 3;
      actionButton.textContent =
        DAY === 5 ? "Open final vote →" :
        DAY === 4 ? "Open evidence challenge →" :
        "Open suspect selection →";
    }

    // Public announcements are separate from the briefing.
    PUBLIC_ITEMS = d.public_items || [];

    if (d.case_name || d.venue) {
      setText(
        "scenarioBlurb",
        "You are locked into " + (d.venue || d.case_name) +
        ". Over " + total +
        " days the house releases evidence. Compare notes, decide who to trust, and vote on the final day."
      );
    }
  } catch (e) {
    setHtml("homeSummary", errHtml(e));
  }
}

function openPublic(i) {
  var it = PUBLIC_ITEMS[i]; if (!it) return;
  setText("intelKind", "HOUSE" + (it.time ? " \u00b7 " + it.time : ""));
  setText("intelTitle", it.title || "Update");
  setHtml("intelBody", fmt(it.text || it.preview || ""));
  openSheet("intelModal");
}

/* ---------- My story ---------- */
function dSection(title, tag, body, open) {
  return '<details class="dossier-section"' + (open ? " open" : "") + "><summary><span>" + esc(title) +
    "</span><small>" + esc(tag) + '</small></summary><div class="dossier-section-body">' + body + "</div></details>";
}
function dList(items) {
  return '<ul class="dossier-list">' + (items || []).map(function (x) { return "<li>" + fmt(x) + "</li>"; }).join("") + "</ul>";
}
function formatPlainDossier(raw) {
  var lines = String(raw || "").split(/\r?\n/);
  var html = "";
  var bullets = [];

  function flushBullets() {
    if (!bullets.length) return;

    html += '<ul class="dossier-list">' +
      bullets.map(function (item) {
        return "<li>" + esc(item) + "</li>";
      }).join("") +
      "</ul>";

    bullets = [];
  }

  lines.forEach(function (line) {
    var value = line.trim();

    if (!value) {
      flushBullets();
      return;
    }

    // Recognise the asterisk-wrapped headings in generated dossiers.
    var headingText = value
      .replace(/^\*+/, "")
      .replace(/\*+$/, "")
      .replace(/:\*+/, ":");

    var heading = headingText.match(
      /^(YOUR SECRET ROLE|YOUR PRIVATE SMART-LOCK ID|IN ONE LINE|WHAT YOU WANT|WHAT YOU KNOW|WHAT YOU DID(?: THAT NIGHT)?|YOUR SECRET|YOUR POWERS|HOW YOU SCORE):\s*(.*)$/i
    );

    if (heading) {
      flushBullets();

      html += '<div class="dossier-block">' +
        '<p class="eyebrow red">' + esc(heading[1]) + '</p>' +
        (heading[2]
          ? '<p class="dossier-want">' + esc(heading[2]) + '</p>'
          : '') +
        '</div>';
      return;
    }

    if (/^[•·]\s*/.test(value)) {
      bullets.push(value.replace(/^[•·]\s*/, ""));
      return;
    }

    flushBullets();
    html += '<p class="dossier-want">' + esc(value) + '</p>';
  });

  flushBullets();
  return html;
}
async function loadDossier() {
  var host = $("dossierStructured"); if (!host) return;
  if (ME && ME.is_archivist) {
    setText("dossierRole", "Archivist");
    host.innerHTML = '<div class="card">You are the Archivist. Your full file is in the GM Companion, not here.</div>';
    return;
  }
  try {
    var d;

    if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) {
      d = await accountRequest(
        "/api/account/games/" +
          encodeURIComponent(ACCOUNT_GAME_ID) +
          "/dossier",
        null
      );
    }
    var x = d.dossier || {};
    setText("dossierRole", [d.role_name, x.lock_id ? "Smart-lock " + x.lock_id : ""].filter(Boolean).join(" \u00b7 "));
    if (!d.oneline && !(d.knows || []).length) {
      host.innerHTML = dSection(
        "Your private file",
        "EYES ONLY",
        '<div class="dossier-plain">' +
          formatPlainDossier(
            d.text || "Your file has not been released yet."
          ) +
        '</div>',
        true
      );
      return;
    }
    var html = '<div class="card dossier-lede' + (d.is_killer ? " is-killer" : "") + '">' +
      (d.is_killer ? '<p class="eyebrow red">YOU ARE THE KILLER</p>' : "") +
      '<div class="dossier-block"><p class="eyebrow red">IN ONE LINE</p><p class="dossier-oneline">' + fmt(d.oneline || "") + "</p></div>" +
      (d.objective ? '<div class="dossier-block dossier-objective"><p class="eyebrow">WHAT YOU WANT</p><p class="dossier-want">' + fmt(d.objective) + "</p></div>" : "") +
      "</div>";
    if ((d.knows || []).length) html += dSection("What you know", "SHAREABLE", dList(d.knows), true);
    if ((d.did || []).length) html += dSection("What you did that night", "EYES ONLY", dList(d.did), false);
    if ((d.secret || []).length) html += dSection("Your secret", "KEEP HIDDEN", dList(d.secret), false);
    if ((d.abilities || []).length) html += dSection("Your powers", "USE IN MORE", dList(d.abilities) + '<button type="button" class="btn secondary" data-go="abilities">Open your powers</button>', false);
    if ((d.scoring || []).length) html += dSection("How you score", "POINTS", '<ul class="score-list">' + d.scoring.map(function (r) { return "<li><b>" + esc(r.pts) + "</b><span>" + esc(r.label) + "</span></li>"; }).join("") + "</ul>", false);
    if (d.archivist_note) html += '<p class="dossier-note muted small">' + fmt(d.archivist_note) + "</p>";
    host.innerHTML = html;
  } catch (e) { host.innerHTML = errHtml(e); }
}

/* ---------- Evidence ---------- */
function evKey(e) { return String(e.key || e.no || e.id || ""); }
function evSource(e) { return String(e.source || "house").toLowerCase(); }
function currentFilter() { var b = document.querySelector("[data-ev-filter].active"); return b ? b.getAttribute("data-ev-filter") : "all"; }
function setFilter(f) {
  document.querySelectorAll("[data-ev-filter]").forEach(function (b) {
    var on = b.getAttribute("data-ev-filter") === f;
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", on ? "true" : "false");
  });
}
var REL_LABEL = { solid: "Solid", unclear: "Unclear" };
var STATUS_LABEL = { trusted: "Trusted", uncertain: "Unsure", disputed: "Disputed" };
function renderEvidence() {
  var host = $("evidenceList"); if (!host) return;
  var f = currentFilter();
  var list = EVIDENCE.filter(function (e) { return f === "all" || evSource(e) === f; });
  setText("evidenceCountBadge", list.length);
  
  if (!list.length) {
    host.innerHTML = '<div class="card muted">' + (EVIDENCE.length ? "Nothing in this filter yet." : "No evidence on the board yet. The house posts new exhibits each day.") + "</div>";
    return;
  }
  host.innerHTML = list.map(function (e) {
    var src = evSource(e), priv = src === "private";
    var idx = EVIDENCE.indexOf(e);
    var note = EV_NOTES[evKey(e)];
    var meta = [e.no != null ? "#" + e.no : (priv ? "SEALED" : "FIND"), e.day ? "DAY " + e.day : "", REL_LABEL[e.reliability] || ""].filter(Boolean).join(" \u00b7 ");
    return '<button type="button" class="ev-card' + (priv ? " is-private" : "") + '" data-source="' + esc(src) + '" data-ev-idx="' + idx + '">' +
      ((priv || src === "find") ? '<span class="top-secret-stamp">TOP SECRET</span>' : "") +
      '<div class="exhibit-thumb">' + (e.image ? '<img src="' + esc(e.image) + '" alt="" loading="lazy" decoding="async">' : "") + "</div>" +
      '<h3 class="ev-title">' + esc(e.title || "Exhibit") + "</h3>" +
      '<p class="muted small">' + esc(meta) + (note && STATUS_LABEL[note.status] ? " \u00b7 <b>" + esc(STATUS_LABEL[note.status]) + "</b>" : "") + "</p></button>";
  }).join("");
}
async function loadEvidence() {
  var host = $("evidenceList");
  if (host && !EVIDENCE.length) {
    host.innerHTML = '<div class="card muted">Opening the board…</div>';
  }

  try {
    var list;
    var notes = { notes: {} };

    if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) {
      list = await accountRequest(
        "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/public-evidence",
        null
      );

      notes = await accountRequest(
        "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/evidence-notes",
        null
      );
    }

    EVIDENCE = Array.isArray(list)
      ? list
      : (list && (list.evidence || list.items)) || [];

    EV_NOTES = notes.notes || {};
    renderEvidence();

  } catch (e) {
    if (host) host.innerHTML = errHtml(e);
  }
}
function openEvidence(idx) {
  var e = EVIDENCE[idx]; if (!e) return;
  OPEN_EV = e;
  var evidenceSource = evSource(e);
  var evidenceKey = evKey(e);
  var matchingInboxItem = INBOX_ITEMS.find(function(item) {
    return item.type === "evidence" &&
      item.source === evidenceSource &&
      item.key === evidenceKey;
  });

  if (matchingInboxItem && !INBOX_READ[matchingInboxItem.id]) {
    INBOX_READ[matchingInboxItem.id] = true;
    inboxSaveState();
    renderInbox();
  }
  var priv = evSource(e) === "private";
  setText("evModalMeta", [e.no != null ? "EXHIBIT #" + e.no : (priv ? "TOP SECRET" : "YOUR FIND"), e.day ? "DAY " + e.day : "", (REL_LABEL[e.reliability] || "").toUpperCase()].filter(Boolean).join(" \u00b7 "));
  setText("evModalTitle", e.title || "Evidence");
  setHtml("evModalBody", fmt(e.text || ""));
  var img = $("evModalImage");
  if (img) {
    if (e.image) { img.innerHTML = '<img src="' + esc(e.image) + '" alt="">'; img.hidden = false; }
    else { img.innerHTML = ""; img.hidden = true; }
  }
  var n = EV_NOTES[evKey(e)] || { status: "unmarked", note: "" };
  document.querySelectorAll("[data-ev-status]").forEach(function (b) {
    b.setAttribute("aria-pressed", b.getAttribute("data-ev-status") === n.status ? "true" : "false");
  });
  if ($("evidencePrivateNote")) $("evidencePrivateNote").value = n.note || "";
  setText("evidenceNoteStatus", "Only you can see this assessment.");
  openSheet("evidenceModal");
}
async function saveEvidenceNote() {
  if (!OPEN_EV) return;
  var pressed = document.querySelector("[data-ev-status][aria-pressed='true']");
  var body = { evidence_key: evKey(OPEN_EV), status: pressed ? pressed.getAttribute("data-ev-status") : "unmarked", note: ($("evidencePrivateNote") || {}).value || "" };
  var btn = $("btnSaveEvidenceNote"); if (btn) btn.disabled = true;
  try {
    if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) {
      await accountRequest(
        "/api/account/games/" +
          encodeURIComponent(ACCOUNT_GAME_ID) +
          "/evidence-notes",
        body
      );
    }
    EV_NOTES[body.evidence_key] = { status: body.status, note: body.note };
    setText("evidenceNoteStatus", "Saved. Only you can see this.");
    toast("Assessment saved");
    renderEvidence();
  } catch (e) { setText("evidenceNoteStatus", e.message); toast(e.message); }
  finally { if (btn) btn.disabled = false; }
}

/* ---------- sheets ---------- */
function openSheet(id) {
  var m = $(id); if (!m) return;
  m.hidden = false; m.setAttribute("aria-hidden", "false");
  document.body.classList.add("sheet-open");
  var c = m.querySelector(".sheet-close"); if (c) c.focus({ preventScroll: true });
}
function closeSheets() {
  document.querySelectorAll(".sheet-modal").forEach(function (m) { m.hidden = true; m.setAttribute("aria-hidden", "true"); });
  document.body.classList.remove("sheet-open");
  OPEN_EV = null;
}

/* ---------- Powers ---------- */
async function loadAbilities() {
  var host = $("abilityList"); if (!host) return;
  selectedAbility = null;
  if ($("abilityRunner")) $("abilityRunner").hidden = true;
  try {
    if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) return;
    var a = await accountRequest(
      "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/abilities",
      null
    );
    var list = a.abilities || [];
    if (!list.length) { host.innerHTML = '<div class="card muted">' + esc(a.message || "No powers listed for your role.") + "</div>"; return; }
    host.innerHTML = list.map(function (ab) {
      var used = !!ab.used;
      return '<div class="card ability-card' + (used ? " is-used" : "") + '" data-ability-card="' + esc(ab.key) + '"><div class="row-between"><b>' + esc(ab.name) +
        '</b><span class="pill">' + esc(used ? "USED" : (ab.limit || "once")) + '</span></div><p class="muted small">' + fmt(ab.blurb || "") + "</p>" +
        (used ? "" : '<button type="button" class="btn secondary" data-ability="' + esc(ab.key) + '" data-arg="' + esc(ab.arg || "") + '">Select</button>') + "</div>";
    }).join("");
  } catch (e) { host.innerHTML = errHtml(e); }
}
function selectAbility(btn) {
  selectedAbility = btn.getAttribute("data-ability");

  document.querySelectorAll("[data-ability-card]").forEach(function (card) {
    card.classList.toggle(
      "active",
      card.getAttribute("data-ability-card") === selectedAbility
    );
  });

  var runner = $("abilityRunner");
  var arg = $("abilityArg");
  var runBtn = $("btnAbilityRun");
  var previewBtn = $("btnAbilityPreview");

  if (arg) {
    arg.value = "";
    arg.disabled = false;
    arg.placeholder = btn.getAttribute("data-arg") ||
      "Target or text, if this power needs one";
  }

  if (runBtn) runBtn.disabled = false;
  if (previewBtn) previewBtn.disabled = false;

  var result = $("abilityResult");

  if (result) {
    result.hidden = true;
    result.innerHTML = "";
  }

  var card = btn.closest(".card");

  if (runner && card) {
    card.insertAdjacentElement("afterend", runner);
    runner.hidden = false;
  }

  if (arg) arg.focus();
}
async function runAbility(preview) {
  if (!selectedAbility) {
    toast("Select a power first");
    return;
  }

  var out = $("abilityResult");
  var btn = $("btnAbilityRun");
  var previewBtn = $("btnAbilityPreview");
  var argInput = $("abilityArg");

  if (!preview && !confirm("Use this power now? Most powers can only be used once.")) {
    return;
  }

  if (!btn || btn.disabled) return;

  var abilityKey = selectedAbility;
  var successful = false;

  btn.disabled = true;

  if (previewBtn) previewBtn.disabled = true;

  if (out) {
    out.hidden = false;
    out.innerHTML = '<p class="muted">Working…</p>';
  }

  try {
    var arg = ((argInput || {}).value || "").trim();

    var abilityPayload = {
      key: abilityKey,
      arg: arg || null,
      preview: !!preview
    };

    if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) return;
    var res = await accountRequest(
      "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/abilities/use",
      abilityPayload
    );

    if (!res || res.ok !== true) {
      throw new Error("The server did not confirm this ability.");
    }

    successful = true;

    if (out) {
      out.innerHTML =
        (preview
          ? '<p class="eyebrow">PREVIEW — NOTHING HAS BEEN USED</p>'
          : '<p class="eyebrow red">POWER SUCCESSFULLY RECORDED</p>') +
        fmt(res.reply || "Done.") +
        (res.public
          ? '<p class="eyebrow red" style="margin-top:.8rem">' +
            (preview ? "WOULD POST TO THE CASE FEED" : "POSTED TO THE CASE FEED") +
            "</p>" + fmt(res.public)
          : "");
    }

    if (!preview) {
      document.querySelectorAll("[data-ability-card]").forEach(function (card) {
        if (card.getAttribute("data-ability-card") !== abilityKey) return;

        card.classList.add("is-used");

        var pill = card.querySelector(".pill");
        if (pill) pill.textContent = "USED";

        var select = card.querySelector("[data-ability]");
        if (select) select.remove();
      });

      if (argInput) argInput.disabled = true;

      toast("Power used and recorded");
    } else {
      toast("Preview ready");
    }

  } catch (e) {
    successful = false;

    if (out) {
      out.innerHTML = errHtml(e);
    }

    toast(e.message || "The ability could not be completed.");

  } finally {
    if (successful && !preview) {
      btn.disabled = true;
      if (previewBtn) previewBtn.disabled = true;
    } else {
      btn.disabled = false;
      if (previewBtn) previewBtn.disabled = false;
    }
  }
}

/* ---------- Ask ---------- */
async function loadAsk() {
  var btn = $("btnOfficeHours");
  if (ME && ME.is_archivist) { setText("ohRemaining", ""); setHtml("ohHistory", '<div class="card muted">The Archivist answers questions in the GM Companion.</div>'); if (btn) btn.disabled = true; return; }
  try {
    if (!ACCOUNT_GAME_ID || !ACCOUNT_TOKEN) {
      throw new Error("Your active game is not available yet.");
    }
    var r = await accountRequest(
      "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/office-hours",
      null
    );
    setText("ohRemaining", r.remaining + " of " + r.max + " left today");
    if (btn) btn.disabled = r.remaining <= 0;
    var hist = (r.history || []).slice().reverse();
    setHtml("ohHistory", hist.map(function (q) {
      var a = q.reply || q.answer;
      return '<div class="card ask-entry"><p class="eyebrow">YOU ASKED' + (q.day ? " \u00b7 DAY " + esc(q.day) : "") + "</p><p>" + fmt(q.question || q.q || "") + "</p>" +
        (a ? '<p class="eyebrow red">THE ARCHIVIST</p><p>' + fmt(a) + "</p>" : '<p class="muted small">Waiting for the Archivist\u2026</p>') + "</div>";
    }).join("") || '<p class="muted small">No questions yet. Questions are private between you and the Archivist.</p>');

    // Reading replies here also clears their Inbox notifications.
    hist.forEach(function (q) {
      if (!(q.reply || q.answer) || q.id == null) return;
      var id = "ask:" + q.id;
      INBOX_KNOWN[id] = true;
      INBOX_READ[id] = true;
    });
    inboxSaveState();
    renderInbox();
      
  } catch (e) { setText("ohRemaining", ""); setHtml("ohHistory", errHtml(e)); }
}
async function sendQuestion() {
  var q = (($("ohQuestion") || {}).value || "").trim();
  if (!q) { toast("Write a question first"); return; }
  var btn = $("btnOfficeHours"); if (btn) btn.disabled = true;
  try {
    var r = await accountRequest(
      "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/office-hours",
      { question: q }
    );
    setText("ohStatus", (r && (r.reply || r.message)) || "Sent to the Archivist.");
    if ($("ohQuestion")) $("ohQuestion").value = "";
    toast("Question sent");
  } catch (e) { setText("ohStatus", e.message); }
  loadAsk();
}

/* ---------- Votes ---------- */
function gate(id, openDay, done, locked) {
  var card = $(id); if (!card) return;
  var waiting = DAY < openDay;
  card.classList.toggle("is-waiting", waiting);
  card.classList.toggle("is-done", !!done);
  card.querySelectorAll("select,input,button").forEach(function (el) { el.disabled = waiting || !!locked; });
  var st = card.querySelector(".moment-state");
  if (st) st.textContent = locked ? "CLOSED" : done ? "RECORDED" : waiting ? "OPENS DAY " + openDay : "OPEN NOW";
}
function renderConversationList() {
  var list = $("conversationListItems");
  var template = $("conversationItemTemplate");
  if (!list) return;

  list.innerHTML = "";

  if (!template) {
    list.innerHTML =
      '<div class="card">' +
        '<h3>No conversations yet</h3>' +
        '<p class="muted">Your conversations with other players will appear here.</p>' +
      '</div>';
    return;
  }
}
async function loadConversationPlayers() {
  var button = $("btnNewConversation");
  var list = $("conversationPlayerList");

  if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID || !button || !list) return;

  button.disabled = true;
  list.innerHTML = '<p class="muted">Loading players…</p>';

  try {
    var path = "/api/account/games/" +
      encodeURIComponent(ACCOUNT_GAME_ID) + "/moments";
    var data = await accountRequest(path, null);
    var me = String((ME && ME.name) || "").toLowerCase();

    var names = (data.cast || [])
      .filter(function (name) {
        return typeof name === "string" &&
          name.trim() &&
          name.toLowerCase() !== me;
      });

    list.innerHTML = names.length
      ? names.map(function (name) {
          return '<button type="button" class="btn" data-conversation-player="' +
            esc(name) + '">' + esc(name) + '</button>';
        }).join("")
      : '<p class="muted">No other players are available.</p>';

    button.disabled = names.length === 0;
  } catch (error) {
    list.innerHTML = '<p class="muted">Unable to load players.</p>';
    toast(error.message);
  }
}
async function loadMoments() {
  var names = [], archivistName = "";
  try {
    if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) return;
    var gamePath = "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID);
    var p = await accountRequest(gamePath + "/moments", null);
    var me = String((ME && ME.name) || "").toLowerCase();
    var playerList = p.cast || [];
    names = playerList.map(function (x) { return typeof x === "string" ? x : x.name; }).filter(function (n) { return n && n.toLowerCase() !== me; });
    archivistName = p.archivist && String(p.archivist).toLowerCase() !== me ? String(p.archivist) : "";
  } catch (e) { toast(e.message); }
  var opts = '<option value="">Choose\u2026</option>' + names.map(function (n) { return '<option value="' + esc(n) + '">' + esc(n) + "</option>"; }).join("");
  ["suspectA", "suspectB", "finalVote"].forEach(function (id) { var el = $(id); if (el) el.innerHTML = opts; });
  var exposable = names.map(function (n) { return { value: n, label: n }; });
  if (archivistName) exposable.push({ value: archivistName, label: archivistName + " (the Archivist)" });
  setHtml("finalExposed", exposable.length ? '<p class="muted small">Whose secrets did you uncover? (optional)</p>' + exposable.map(function (o) {
    return '<label class="check-row"><input type="checkbox" value="' + esc(o.value) + '"><span>' + esc(o.label) + "</span></label>";
  }).join("") : "");
  var m = {}, fv = null;
  try {
    m = (await accountRequest(gamePath + "/moments", null)) || {};
  } catch (e) {}
  try {
    fv = await accountRequest(gamePath + "/final-vote", null);
  } catch (e) {}
  var locks = m.locks || {};
  var sus = m.suspects;
  if (sus) {
    var a = Array.isArray(sus) ? sus[0] : (sus.suspect_a || sus.a || "");
    var b = Array.isArray(sus) ? sus[1] : (sus.suspect_b || sus.b || "");
    if ($("suspectA")) $("suspectA").value = a || "";
    if ($("suspectB")) $("suspectB").value = b || "";
  }
  gate("momentSuspects", 3, !!sus, locks.suspects);
  var ch = m.challenge;
  if (ch != null && $("challengeNo")) $("challengeNo").value = typeof ch === "object" ? (ch.evidence_no || ch.no || "") : ch;
  gate("momentChallenge", 4, ch != null, locks.challenge);
  var sub = (fv && fv.submission) || {};
  if (sub.vote && $("finalVote")) $("finalVote").value = sub.vote;
  (sub.exposed || []).forEach(function (n) {
    document.querySelectorAll("#finalExposed input").forEach(function (i) { if (i.value === n) i.checked = true; });
  });
  if ($("finalLookoutWrap")) $("finalLookoutWrap").hidden = !(fv && fv.needs_lookout_path);
  if (sub.lookout_path && $("finalLookoutPath")) $("finalLookoutPath").value = sub.lookout_path;
  var receipt = fv ? (fv.receipt || (fv.majority ? "A majority needs " + fv.majority + " of " + fv.voters + " votes. You can change your ballot until voting closes." : (fv.message || ""))) : "";
  setText("finalReceipt", receipt);
  gate("momentFinal", 5, fv && fv.submitted, fv && fv.locked);
  if (ME && ME.is_archivist) {
    document.querySelectorAll(".moment-card").forEach(function (c) { c.querySelectorAll("select,input,button").forEach(function (el) { el.disabled = true; }); var st = c.querySelector(".moment-state"); if (st) st.textContent = "PLAYERS ONLY"; });
  }
}
async function submitSuspects() {
  var a = ($("suspectA") || {}).value || "", b = ($("suspectB") || {}).value || "";
  if (!a || !b) { toast("Choose two suspects"); return; }
  if (a === b) { toast("Choose two different people"); return; }
  try {
    if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) return;
    await accountRequest(
      "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/suspects",
      { suspect_a: a, suspect_b: b }
    );
    toast("Suspects recorded");
    loadMoments();
  } catch (e) { toast(e.message); }
}

async function submitChallenge() {
  var n = parseInt(($("challengeNo") || {}).value || "", 10);
  if (!n || n < 1) { toast("Enter the exhibit number from the Evidence tab"); return; }
  try {
    if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) return;
    await accountRequest(
      "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/challenge",
      { evidence_no: n }
    );
    toast("Challenge recorded");
    loadMoments();
  } catch (e) { toast(e.message); }
}
async function submitFinal() {
  var vote = ($("finalVote") || {}).value || "";
  if (!vote) { toast("Choose who you think the Killer is"); return; }
  var wrap = $("finalLookoutWrap");
  var path = wrap && !wrap.hidden ? (($("finalLookoutPath") || {}).value || "") : "";
  if (wrap && !wrap.hidden && !path) { toast("Choose your Lookout path"); return; }
  var exposed = Array.prototype.map.call(document.querySelectorAll("#finalExposed input:checked"), function (i) { return i.value; });
  try {
    if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) return;
    var r = await accountRequest(
      "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/final-vote",
      {
        vote: vote,
        exposed: exposed,
        lookout_path: path || null
      }
    );
    toast((r && r.message) || "Ballot sealed");
    loadMoments();
  } catch (e) { toast(e.message); }
}

/* ---------- Account-based Notebook ---------- */

var NOTEBOOK_NOTES = [];
var NOTEBOOK_LOADING = false;
var NOTEBOOK_AVAILABLE = false;

async function loadNotebook() {
  var host = $("notebookList");
  if (!host) return;

  NOTEBOOK_NOTES = [];
  NOTEBOOK_AVAILABLE = false;

  if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) {
    host.textContent = "Open your active game to access your notebook.";
    return;
  }

  if (NOTEBOOK_LOADING) return;
  NOTEBOOK_LOADING = true;
  host.textContent = "Loading your notebook…";

  try {
    var result = await accountRequest(
      "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/notebook",
      null
    );

    NOTEBOOK_NOTES = Array.isArray(result.notes) ? result.notes : [];
    NOTEBOOK_AVAILABLE = true;
    renderNotebook();
  } catch (error) {
    NOTEBOOK_NOTES = [];
    host.textContent =
      "Your notebook is unavailable because this game is no longer active.";
  } finally {
    NOTEBOOK_LOADING = false;
  }
}

function nbClearForm() {
  if ($("nbTitle")) $("nbTitle").value = "";
  if ($("nbBody")) $("nbBody").value = "";
  if ($("nbEditId")) $("nbEditId").value = "";
  setText("btnNbSave", "Save note");
}

function renderNotebook() {
  var host = $("notebookList");
  if (!host) return;

  if (!NOTEBOOK_AVAILABLE) {
    host.textContent = "Your notebook is unavailable.";
    return;
  }

  host.innerHTML = NOTEBOOK_NOTES.length
    ? NOTEBOOK_NOTES.map(function (n) {
        return '<article class="card notebook-entry"><h3 class="card-title">' +
          esc(n.title || "Untitled") +
          '</h3><p class="notebook-body">' +
          esc(n.body || "").replace(/\n/g, "<br>") +
          '</p><div class="row gap"><button type="button" class="btn secondary" data-nb-edit="' +
          esc(n.id) +
          '">Edit</button><button type="button" class="btn secondary" data-nb-del="' +
          esc(n.id) +
          '">Delete</button></div></article>';
      }).join("")
    : '<div class="card muted">Your notebook is empty. Jot down theories, timelines and questions. Only you can see these notes in this game.</div>';
}

async function saveNotebookChanges(list) {
  if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID || !NOTEBOOK_AVAILABLE) {
    toast("Your notebook is unavailable.");
    return false;
  }

  try {
    await accountRequest(
      "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/notebook",
      { notes: list }
    );

    NOTEBOOK_NOTES = list;
    renderNotebook();
    return true;
  } catch (error) {
    toast(error.message || "Could not save your notebook.");
    return false;
  }
}

async function nbSubmit() {
  var title = (($("nbTitle") || {}).value || "").trim();
  var body = (($("nbBody") || {}).value || "").trim();

  if (!title && !body) {
    toast("Write something first");
    return;
  }

  var list = NOTEBOOK_NOTES.slice();
  var id = ($("nbEditId") || {}).value || "";

  if (id) {
    list = list.map(function (n) {
      return n.id === id
        ? { id: n.id, title: title || "Untitled", body: body }
        : n;
    });
  } else {
    list.unshift({
      id: "n_" + Date.now().toString(36) +
        Math.random().toString(36).slice(2, 6),
      title: title || "Untitled",
      body: body
    });
  }

  if (await saveNotebookChanges(list)) {
    nbClearForm();
    toast("Note saved");
  }
}

/* ---------- House Chat ---------- */

var HOUSE_CHAT_TIMER = null;
var HOUSE_CHAT_LOADING = false;
var HOUSE_CHAT_FIRST_LOAD = true;
var HOUSE_ANNOUNCEMENTS_LOADING = false;

function releaseStorageKey() {
  return "lockin_releases_v1:" +
    (ACCOUNT_GAME_ID || "") + ":" +
    encodeURIComponent($("activePlayerName").textContent.trim().toLowerCase());
}

function saveReleaseState() {
  try {
    localStorage.setItem(releaseStorageKey(), JSON.stringify({
      known: Object.keys(RELEASES_KNOWN),
      unread: Object.keys(RELEASES_UNREAD),
      baselined: RELEASES_BASELINED
    }));
  } catch (e) {
    console.warn("Could not save release state:", e);
  }
}

function loadReleaseState() {
  try {
    var saved = JSON.parse(
      localStorage.getItem(releaseStorageKey()) || "{}"
    );

    RELEASES_KNOWN = {};
    RELEASES_UNREAD = {};

    (saved.known || []).forEach(function(id) {
      RELEASES_KNOWN[id] = true;
    });

    (saved.unread || []).forEach(function(id) {
      RELEASES_UNREAD[id] = true;
    });

    RELEASES_BASELINED = !!saved.baselined;
    RELEASE_UNREAD_COUNT = Object.keys(RELEASES_UNREAD).length;
  } catch (e) {
    console.warn("Could not load release state:", e);
  }
}

function announcementStorageKey() {
  return "lockin_announcements_v2:" +
    (ACCOUNT_GAME_ID || "") + ":" +
    encodeURIComponent($("activePlayerName").textContent.trim().toLowerCase());
}

function saveAnnouncementState() {
  try {
    localStorage.setItem(announcementStorageKey(), JSON.stringify({
      known: Object.keys(ANNOUNCEMENTS_KNOWN),
      unread: Object.keys(ANNOUNCEMENTS_UNREAD),
      baselined: ANNOUNCEMENTS_BASELINED
    }));
  } catch (e) {
    console.warn("Could not save announcement state:", e);
  }
}

function loadAnnouncementState() {
  try {
    var saved = JSON.parse(
      localStorage.getItem(announcementStorageKey()) || "{}"
    );
    ANNOUNCEMENTS_KNOWN = {};
    ANNOUNCEMENTS_UNREAD = {};
    (saved.unread || []).forEach(function(id) {
      ANNOUNCEMENTS_UNREAD[id] = true;
    });
    (saved.known || []).forEach(function(id) {
      ANNOUNCEMENTS_KNOWN[id] = true;
    });
    ANNOUNCEMENTS_BASELINED = !!saved.baselined;
  } catch (e) {
    ANNOUNCEMENTS_KNOWN = {};
    ANNOUNCEMENTS_UNREAD = {};
    
    ANNOUNCEMENTS_BASELINED = false;
  }
}
function houseChatStorageKey() {
  return "lockin_house_chat_v1:" +
    (ACCOUNT_GAME_ID || "") + ":" +
    encodeURIComponent(
      $("activePlayerName").textContent.trim().toLowerCase()
    );
}

function saveHouseChatState() {
  try {
    localStorage.setItem(houseChatStorageKey(), JSON.stringify({
      known: Object.keys(HOUSE_CHAT_KNOWN),
      unread: Object.keys(HOUSE_CHAT_UNREAD),
      baselined: HOUSE_CHAT_BASELINED
    }));
  } catch (e) {
    console.warn("Could not save House Chat state:", e);
  }
}

function loadHouseChatState() {
  try {
    var saved = JSON.parse(
      localStorage.getItem(houseChatStorageKey()) || "{}"
    );

    HOUSE_CHAT_KNOWN = {};
    HOUSE_CHAT_UNREAD = {};

    (saved.known || []).forEach(function(id) {
      HOUSE_CHAT_KNOWN[id] = true;
    });

    (saved.unread || []).forEach(function(id) {
      HOUSE_CHAT_UNREAD[id] = true;
    });

    HOUSE_CHAT_BASELINED = !!saved.baselined;
    HOUSE_CHAT_UNREAD_COUNT = Object.keys(HOUSE_CHAT_UNREAD).length;
  } catch (e) {
    HOUSE_CHAT_KNOWN = {};
    HOUSE_CHAT_UNREAD = {};
    HOUSE_CHAT_BASELINED = false;
    HOUSE_CHAT_UNREAD_COUNT = 0;
  }
}

async function loadHouseAnnouncements() {
  if (HOUSE_ANNOUNCEMENTS_LOADING) return;

  var host = $("playerHouseAnnouncements");
  if (!host) return;

  HOUSE_ANNOUNCEMENTS_LOADING = true;

  try {
    var result;

    if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) {
      host.innerHTML =
        '<p class="muted">Sign in and open a game to see official notices.</p>';
      return;
    }

    result = await accountRequest(
      "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/announcements",
      null
    );

    var announcements = result.announcements || [];
        if (!ANNOUNCEMENTS_BASELINED) {
          announcements.forEach(function(a) {
            if (a.id) {
              ANNOUNCEMENTS_KNOWN[a.id] = true;
              ANNOUNCEMENTS_UNREAD[a.id] = true;
            }
          });
          ANNOUNCEMENTS_BASELINED = true;
          saveAnnouncementState();
        } else {
          announcements.forEach(function(a) {
            if (a.id && !ANNOUNCEMENTS_KNOWN[a.id]) {
              ANNOUNCEMENTS_KNOWN[a.id] = true;
              ANNOUNCEMENTS_UNREAD[a.id] = true;
            }
          });
          saveAnnouncementState();
        }

        ANNOUNCEMENT_UNREAD_COUNT =
          Object.keys(ANNOUNCEMENTS_UNREAD).length;
        renderInbox();

    if (!announcements.length) {
      host.innerHTML =
        '<p class="muted">There are no official notices at present.</p>';
    } else {
      host.innerHTML = announcements.map(function (a) {
        var date = new Date(a.created_at);
        if (typeof a.created_at === "number") {
          date = new Date(a.created_at * 1000);
        }

        var timestamp = isNaN(date.getTime())
          ? ""
          : date.toLocaleDateString([], {
              day: "numeric",
              month: "short"
            }) + " · " + date.toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit"
            });

        return '<article class="official-house-notice">' +
          '<div class="official-house-notice-meta">' +
          '<strong>' + esc(a.author || "THE HOUSE") + '</strong>' +
          '<time>' + esc(timestamp) + '</time>' +
          '</div>' +
          '<p>' + esc(a.message).replace(/\n/g, "<br>") + '</p>' +
          '</article>';
      }).join("");
    }
    if (
      !$("appShell").hidden &&
      !$("tab-home").hidden &&
      !document.hidden
    ) {
      ANNOUNCEMENTS_UNREAD = {};
      ANNOUNCEMENT_UNREAD_COUNT = 0;
      saveAnnouncementState();
      renderInbox();
    }

  } catch (e) {
    host.innerHTML = errHtml(e);
  } finally {
    HOUSE_ANNOUNCEMENTS_LOADING = false;
  }
}

async function refreshHouseChatNotifications() {
  if (
    !ACCOUNT_TOKEN ||
    !ACCOUNT_GAME_ID ||
    !$("tab-chat").hidden
  ) return;

  try {
    var result = await accountRequest(
      "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/house-chat",
      null
    );

    var messages = result.messages || [];

    if (!HOUSE_CHAT_BASELINED) {
      messages.forEach(function(m) {
        if (m.id != null && (!ME || m.player_name !== ME.name)) {
          HOUSE_CHAT_KNOWN[m.id] = true;
          HOUSE_CHAT_UNREAD[m.id] = true;
        }
      });
      HOUSE_CHAT_BASELINED = true;
    } else {
      messages.forEach(function(m) {
        if (
          m.id != null &&
          (!ME || m.player_name !== ME.name) &&
          !HOUSE_CHAT_KNOWN[m.id]
        ) {
          HOUSE_CHAT_KNOWN[m.id] = true;
          HOUSE_CHAT_UNREAD[m.id] = true;
        }
      });
    }

    HOUSE_CHAT_UNREAD_COUNT =
      Object.keys(HOUSE_CHAT_UNREAD).length;

    saveHouseChatState();
    renderInbox();

  } catch (e) {
    console.warn("House Chat notification check failed:", e);
  }
}
async function loadHouseChat() {
  if (HOUSE_CHAT_LOADING || $("tab-chat").hidden) return;

  HOUSE_CHAT_LOADING = true;

  var host = $("houseChatMessages");
  if (!host) {
    HOUSE_CHAT_LOADING = false;
    return;
  }

  var wasNearBottom =
    host.scrollHeight - host.scrollTop - host.clientHeight < 100;

  try {
    if (!ACCOUNT_TOKEN || !ACCOUNT_GAME_ID) {
      throw new Error("Your account game session is unavailable.");
    }

    var result = await accountRequest(
      "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/house-chat",
      null
    );
    var messages = result.messages || [];
    // Opening House Chat marks the displayed incoming messages as read.
    messages.forEach(function(m) {
      if (m.id == null || (ME && m.player_name === ME.name)) return;

      HOUSE_CHAT_KNOWN[m.id] = true;
      delete HOUSE_CHAT_UNREAD[m.id];
    });

    HOUSE_CHAT_UNREAD_COUNT = Object.keys(HOUSE_CHAT_UNREAD).length;
    saveHouseChatState();
    renderInbox();

    if (!messages.length) {
      host.innerHTML =
        '<div class="house-chat-empty">' +
        '<span>✦</span>' +
        '<h3>The house is quiet.</h3>' +
        '<p>Start the discussion. What do you think happened?</p>' +
        '</div>';
    } else {
      host.innerHTML = messages.map(function (m) {
        var mine = ME && m.player_name === ME.name;
        var date = new Date(m.created_at);
        if (typeof m.created_at === "number") {
          date = new Date(m.created_at * 1000);
        }
        var time = isNaN(date.getTime())
          ? ""
          : date.toLocaleDateString([], {
              day: "numeric",
              month: "short"
            }) + " · " + date.toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit"
            });

        return '<article class="house-chat-message' +
          (mine ? ' mine' : '') + '">' +
          '<div class="house-chat-message-meta">' +
          '<strong>' + esc(m.player_name) + '</strong>' +
          '<time>' + esc(time) + '</time>' +
          '</div>' +
          '<p>' + esc(m.message).replace(/\n/g, "<br>") + '</p>' +
          '</article>';
      }).join("");
    }

    if (HOUSE_CHAT_FIRST_LOAD || wasNearBottom) {
      host.scrollTop = host.scrollHeight;
    }

    HOUSE_CHAT_FIRST_LOAD = false;

  } catch (e) {
    if (host.children.length === 0) {
      host.innerHTML = errHtml(e);
    }
  } finally {
    HOUSE_CHAT_LOADING = false;
  }
}

function openHouseChat() {
  HOUSE_CHAT_FIRST_LOAD = true;
  loadHouseChat();
  loadHouseAnnouncements();

  if (HOUSE_CHAT_TIMER) clearInterval(HOUSE_CHAT_TIMER);

  HOUSE_CHAT_TIMER = setInterval(function () {
    if (!$("tab-chat").hidden) {
      loadHouseChat();
      loadHouseAnnouncements();
    }
  }, 5000);
}

async function sendHouseChat() {
  var input = $("houseChatInput");
  var button = $("btnHouseChatSend");
  var message = (input && input.value || "").trim();

  if (!message) {
    toast("Write a message first.");
    return;
  }

  if (message.length > 500) {
    toast("Messages must be 500 characters or fewer.");
    return;
  }

  if (button) button.disabled = true;

  try {
    await accountRequest(
       "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/house-chat",
      { message: message }
    );

    input.value = "";
    setText("houseChatCount", "0 / 500");

    await loadHouseChat();
    toast("Message sent");

  } catch (e) {
    toast(e.message || "Could not send your message.");
  } finally {
    if (button) button.disabled = false;
    if (input) input.focus();
  }
}


/* ---------- wiring ---------- */
function on(id, fn) { var el = $(id); if (el) el.addEventListener("click", fn); }
function wire() {
  document.addEventListener("click", async function (e) {
        
    if (e.target.closest("#btnNotificationLater")) {
      var invite = $("notificationInvite");
      if (invite) invite.hidden = true;
      return;
    }
    var t = e.target;
    var el;
    if ((el = t.closest("#btnCancelConversation"))) {
      document.getElementById("conversationRecipients").hidden = true;
      document.getElementById("conversationList").hidden = false;
      return;
    }
    if ((el = t.closest("#btnNewConversation"))) {
      document.getElementById("conversationList").hidden = true;
      document.getElementById("conversationRecipients").hidden = false;
      loadConversationPlayers();
      return;
    }

    if ((el = t.closest("[data-conversation-player]"))) {
      document.getElementById("conversationRecipients").hidden = true;
      document.getElementById("conversationThread").hidden = false;
      document.getElementById("conversationList").hidden = true;
      document.getElementById("conversationPlayerName").textContent =
        el.getAttribute("data-conversation-player");
      return;
    }
    if ((el = t.closest("#btnBackToConversations"))) {
      document.getElementById("conversationThread").hidden = true;
      document.getElementById("conversationList").hidden = false;
      return;
    }
    if ((el = t.closest("#btnLogout"))) {
      e.preventDefault();
      accountSignOut();
      return;
    }
    if ((el = t.closest("[data-close-sheet]"))) { closeSheets(); return; }
    if ((el = t.closest("[data-tab]"))) { tab(el.getAttribute("data-tab")); return; }
    if ((el = t.closest("[data-go]"))) { tab(el.getAttribute("data-go")); return; }
    if ((el = t.closest("[data-go-evidence]"))) { setFilter(el.getAttribute("data-go-evidence")); tab("evidence"); return; }
    if ((el = t.closest("[data-open-inbox]"))) {
  openInbox();
  return;
}

if ((el = t.closest("[data-inbox-item]"))) {
  openInboxItem(el.getAttribute("data-inbox-item"));
  return;
}
    if ((el = t.closest("[data-ev-idx]"))) { openEvidence(Number(el.getAttribute("data-ev-idx"))); return; }
    if ((el = t.closest("[data-ev-filter]"))) { setFilter(el.getAttribute("data-ev-filter")); renderEvidence(); return; }
    if ((el = t.closest("[data-ev-status]"))) {
      var was = el.getAttribute("aria-pressed") === "true";
      document.querySelectorAll("[data-ev-status]").forEach(function (b) { b.setAttribute("aria-pressed", "false"); });
      el.setAttribute("aria-pressed", was ? "false" : "true");
      return;
    }
    if ((el = t.closest("[data-ability]"))) { selectAbility(el); return; }
       if ((el = t.closest("[data-nb-edit]"))) {
      var id = el.getAttribute("data-nb-edit");
      var n = NOTEBOOK_NOTES.filter(function (x) {
        return x.id === id;
      })[0];

      if (!n) return;

      $("nbTitle").value = n.title || "";
      $("nbBody").value = n.body || "";
      $("nbEditId").value = n.id;
      setText("btnNbSave", "Update note");
      $("nbTitle").focus();
      window.scrollTo(0, 0);
      return;
    }

    if ((el = t.closest("[data-nb-del]"))) {
      if (!confirm("Delete this note?")) return;

      var did = el.getAttribute("data-nb-del");
      var remaining = NOTEBOOK_NOTES.filter(function (x) {
        return x.id !== did;
      });

      if (await saveNotebookChanges(remaining)) {
        nbClearForm();
        toast("Note deleted");
      }
      return;
    }
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeSheets(); });
  on("btnAccountLogin", function () { accountLogin(false); });
  on("btnAccountSignOut", accountSignOut);
  on("btnAccountRegister", function () { accountLogin(true); });


  
  on("btnAccountDoubleDealerCommitment", function() {
    submitAccountCommitment(
      "double_dealer",
      ($("accountDoubleDealerCommitmentChoice") || {}).value || "",
      "accountSuspectsError"
    );
  });
  on("btnPasswordChange", submitPasswordChange);
  on("btnPasswordChangeSignOut", accountSignOut);
  on("btnAbilityRun", function () { runAbility(false); });
  on("btnAbilityPreview", function () { runAbility(true); });
  on("btnOfficeHours", sendQuestion);
  on("btnHouseChatSend", sendHouseChat);

  var chatInput = $("houseChatInput");
  if (chatInput) {
    chatInput.addEventListener("input", function () {
      setText("houseChatCount", chatInput.value.length + " / 500");
    });
  }
  on("btnSubmitSuspects", submitSuspects);
  on("btnChallenge", submitChallenge);
  on("btnFinalVote", submitFinal);
  on("btnSaveEvidenceNote", saveEvidenceNote);
  on("btnNbSave", nbSubmit);
  on("btnNbClear", nbClearForm);
}


/* Brand art: web/player/images/brand/logo-wordmark.* (full logo, header + sign-in)
   and logo-seal.* (small mark for accents). Each is optional; the text logo stays
   until a file loads. */
function probeImage(base) {
  var exts = ["png", "PNG", "webp", "svg", "jpg"];
  return new Promise(function (resolve) {
    (function next(i) {
      if (i >= exts.length) return resolve(null);
      var url = base + "." + exts[i] + "?v=56", im = new Image();
      im.onload = function () { resolve(im.naturalWidth > 8 ? url : null); };
      im.onerror = function () { next(i + 1); };
      im.src = url;
    })(0);
  });
}
function loadBrand() {
  var root = document.documentElement;
  probeImage("/player/images/brand/logo-wordmark").then(function (url) {
    if (!url) return;
    root.classList.add("has-wordmark-art");
    document.querySelectorAll(".lockin-wordmark").forEach(function (im) { im.src = url; im.hidden = false; });
  });
  probeImage("/player/images/brand/logo-seal").then(function (url) {
    if (!url) return;
    root.style.setProperty("--brand-seal", 'url("' + url + '")');
    root.classList.add("has-seal-art");
  });
}

var deferredInstallPrompt = null;

(function setupInstallExperience() {
  var panel = $("installAppPanel");
  var button = $("btnInstallApp");
  var help = $("installAppHelp");

  if (!panel || !button) return;

  var isInstalled =
    window.matchMedia("(display-mode: standalone)").matches ||
    navigator.standalone === true;

  if (isInstalled) return;

  var isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);

  if (isIOS) {
    panel.hidden = false;
  }

  window.addEventListener("beforeinstallprompt", function (event) {
    event.preventDefault();
    deferredInstallPrompt = event;
    panel.hidden = false;
    button.hidden = false;
    if (help) help.hidden = true;
  });

  button.addEventListener("click", async function () {
    if (!deferredInstallPrompt) {
      if (help) help.hidden = false;
      return;
    }

    deferredInstallPrompt.prompt();
    await deferredInstallPrompt.userChoice;
    deferredInstallPrompt = null;
    panel.hidden = true;
  });

  window.addEventListener("appinstalled", function () {
    panel.hidden = true;
    deferredInstallPrompt = null;
  });
})();
async function boot() {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/player/sw.js", { scope: "/player/" })
      .catch(function (error) {
        console.warn("The Lock-In service worker could not be registered:", error);
      });
  }
  loadBrand();
  wire();
  showJoin();

  try {
    ACCOUNT_TOKEN = localStorage.getItem(ACCOUNT_TOKEN_KEY);
  } catch (e) {
    ACCOUNT_TOKEN = null;
  }

  if (ACCOUNT_TOKEN) {
    try {
      var account = await accountRequest("/api/account/me", null);
      accountPanel(true);
        await loadUpcomingGames();
        await loadActiveGame();
        await loadAccountArchivistGames();

    } catch (e) {
      saveAccountToken(null);
      accountPanel(false);
    }
  }

}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
