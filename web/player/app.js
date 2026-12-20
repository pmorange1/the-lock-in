/* The Lock-In — player app (single script; replaces the v52–v54 patch scripts). */
(function () {
"use strict";

var TOKEN = null, ME = null, DAY = 1, selectedAbility = null;
var EVIDENCE = [], EV_NOTES = {}, OPEN_EV = null, PUBLIC_ITEMS = [];

var INBOX_ITEMS = [];
var INBOX_READ = {};
var INBOX_KNOWN = {};
var INBOX_BASELINED = false;
var INBOX_TIMER = null;
var HOUSE_ANNOUNCEMENTS_TIMER = null;
var SUB_TABS = ["abilities", "ask", "chat", "moments", "notebook", "schedule"];
var TABS = ["home", "dossier", "evidence", "more"].concat(SUB_TABS);
var TOKEN_KEY = "lockin_token";

var ACCOUNT_TOKEN_KEY = "lockin_account_token";
var ACCOUNT_TOKEN = null;
var ACCOUNT_GAME_ID = null;
var ACCOUNT_RELEASES_TIMER = null;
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
    await loadAccountMoments(result.game_id);

    if (ACCOUNT_RELEASES_TIMER) {
      clearInterval(ACCOUNT_RELEASES_TIMER);
    }

    ACCOUNT_RELEASES_TIMER = setInterval(function () {
      if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) {
        loadAccountGameReleases(ACCOUNT_GAME_ID);
        loadAccountFinalVote(ACCOUNT_GAME_ID);
        loadAccountMoments(ACCOUNT_GAME_ID);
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
  }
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
    var pending = null;
    try { pending = sessionStorage.getItem(PENDING_KEY); } catch (e) {}
    if (pending) {
      await startSession(pending);
      return;
    }

    accountPanel(true);
      await loadUpcomingGames();
      await loadActiveGame();
      await loadAccountArchivistGames();

    var memberships = result.memberships || [];
    var activeMembership = memberships.find(function (m) {
      return m.status === "active";
    });

    if (activeMembership && $("accountRoomCode")) {
      $("accountRoomCode").value = activeMembership.room_code || "";
      accountMessage("accountJoinStatus",
        "Your account is linked to a previous game. Try resuming it.");
    } else {
      accountMessage("accountJoinStatus",
        "Account ready. Enter the room details supplied by the Archivist.");
    }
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
async function accountResume() {
  var roomCode = (($("accountRoomCode") || {}).value || "")
    .trim().toUpperCase();

  accountMessage("accountJoinErr", "");
  accountMessage("accountJoinStatus", "");

  if (!roomCode) {
    accountMessage("accountJoinErr", "Enter your room code.");
    return;
  }

  var button = $("btnAccountResume");
  if (button) button.disabled = true;
  accountMessage("accountJoinStatus", "Checking your game…");

  try {
    var result = await accountRequest("/api/account/resume", {
      room_code: roomCode
    });

    if (!result.game_token) throw new Error("No game session was returned.");
    await startSession(result.game_token);
  } catch (e) {
    accountMessage("accountJoinStatus", "");
    accountMessage("accountJoinErr", e.message || "Could not resume this game.");
  } finally {
    if (button) button.disabled = false;
  }
}
async function loadAccountRoster() {
  var roomCode = (($("accountRoomCode") || {}).value || "")
    .trim().toUpperCase();

  var select = $("accountPlayerName");
  var status = $("accountRosterStatus");

  if (!select) return;

  select.innerHTML = '<option value="">Loading characters…</option>';
  select.disabled = true;

  if (status) {
    status.textContent = "";
  }

  if (!roomCode) {
    select.innerHTML = '<option value="">Enter your room code first</option>';
    if (status) {
      status.textContent = "Enter your room code to load the available characters.";
    }
    return;
  }

  try {
    var result = await accountRequest(
      "/api/account/roster?room_code=" + encodeURIComponent(roomCode),
      null
    );

    var players = result.players || [];

    if (!players.length) {
      select.innerHTML = '<option value="">No characters available</option>';
      if (status) {
        status.textContent =
          "No unclaimed characters are available. If you have already joined, use Resume my game.";
      }
      return;
    }

    select.innerHTML =
      '<option value="">Choose your character…</option>' +
      players.map(function(name) {
        return '<option value="' + esc(name) + '">' +
          esc(name) +
          '</option>';
      }).join("");

    select.disabled = false;

    if (status) {
      status.textContent =
        players.length + " available character" +
        (players.length === 1 ? "" : "s") + ".";
    }

  } catch (error) {
    select.innerHTML = '<option value="">Roster unavailable</option>';

    if (status) {
      status.textContent =
        error.message || "Could not load the game roster.";
    }
  }
}
async function accountJoinGame() {
  var roomCode = (($("accountRoomCode") || {}).value || "")
    .trim().toUpperCase();
  var name = (($("accountPlayerName") || {}).value || "").trim();
  var pin = ($("accountPlayerPin") || {}).value || "";

  accountMessage("accountJoinErr", "");
  accountMessage("accountJoinStatus", "");

  if (!roomCode || !name || !pin) {
    accountMessage("accountJoinErr",
      "Enter the room code, character name and player PIN.");
    return;
  }

  var button = $("btnAccountJoin");
  if (button) button.disabled = true;
  accountMessage("accountJoinStatus", "Linking your character…");

  try {
    var result = await accountRequest("/api/account/join", {
      room_code: roomCode,
      name: name,
      pin: pin
    });

    if (!result.game_token) throw new Error("No game session was returned.");
    await startSession(result.game_token);
  } catch (e) {
    accountMessage("accountJoinStatus", "");
    accountMessage("accountJoinErr", e.message || "Could not link this character.");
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
  saveAccountToken(null);
  NOTEBOOK_NOTES = [];
  NOTEBOOK_AVAILABLE = false;
  nbClearForm();
  PASSWORD_CHANGE_TOKEN = null;
  try { sessionStorage.removeItem(PENDING_KEY); } catch (e) {}
  accountPanel(false);
  accountMessage("accountJoinErr", "");
  accountMessage("accountJoinStatus", "");
  if ($("accountPassword")) $("accountPassword").value = "";
  if ($("newAccountPassword")) $("newAccountPassword").value = "";
  if ($("confirmAccountPassword")) $("confirmAccountPassword").value = "";
  if ($("passwordChangePanel")) $("passwordChangePanel").hidden = true;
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

async function api(path, opts) {
  opts = opts || {};
  var headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
  if (TOKEN) headers.Authorization = "Bearer " + TOKEN;
  if (ACCOUNT_TOKEN) headers["X-Account-Token"] = ACCOUNT_TOKEN;
  var res = await fetch(path, Object.assign({}, opts, { headers: headers }));
  var text = await res.text();
  var data = null;
  try { data = text ? JSON.parse(text) : null; } catch (e) { data = null; }
  if (!res.ok) {
    var msg = (data && (data.detail || data.message)) || text || res.statusText;
    if (typeof msg === "object") msg = Array.isArray(msg) ? msg.map(function (m) { return m.msg || JSON.stringify(m); }).join("; ") : JSON.stringify(msg);
    var err = new Error(String(msg).slice(0, 300));
    err.status = res.status;
    if (res.status === 401 && TOKEN) { logout("Your session expired. Please sign in again."); }
    throw err;
  }
  return data;
}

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
    if (TOKEN) loadHouseAnnouncements();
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
function cleanUrl() {
  try {
    var u = new URL(location.href);
    ["i", "invite", "token", "t", "code", "case_code", "name", "pin"].forEach(function (k) { u.searchParams.delete(k); });
    history.replaceState({}, document.title, u.pathname + u.search + u.hash);
  } catch (e) {}
}
var PENDING_KEY = "lockin_pending_game";

/* A game opens only once its character is linked to a signed-in account. */
async function startSession(token) {
  if (!token) throw new Error("No login token was returned.");
  try { ACCOUNT_TOKEN = localStorage.getItem(ACCOUNT_TOKEN_KEY) || ACCOUNT_TOKEN; } catch (e) {}
  if (!ACCOUNT_TOKEN) return holdInvite(token, "Create an account or sign in to open your character.");
  try {
    await accountRequest("/api/account/link-current", { game_token: token });
  } catch (e) {
    if (/account (login|session|token)|sign ?in|expired/i.test(e.message)) {
      saveAccountToken(null);
      return holdInvite(token, "Sign in again to open your character.");
    }
    try { sessionStorage.removeItem(PENDING_KEY); localStorage.removeItem(TOKEN_KEY); } catch (x) {}
    showJoin(); accountPanel(true); cleanUrl();
    accountMessage("accountJoinErr", e.message);
    return;
  }
  TOKEN = token;
  try { localStorage.setItem(TOKEN_KEY, TOKEN); sessionStorage.removeItem(PENDING_KEY); } catch (e) {}
  await loadMe();
  cleanUrl();
  joinError("");
  showApp();
  tab("home");
}

function holdInvite(token, message) {
  TOKEN = null;
  try { sessionStorage.setItem(PENDING_KEY, token); localStorage.removeItem(TOKEN_KEY); } catch (e) {}
  showJoin(); accountPanel(false); cleanUrl(); joinStatus("");
  accountMessage("accountStatus", message);
}

/* A link failed: show why, open the PIN form with what the link carried. */
function showLinkProblem(msg, q) {
  var d = document.querySelector("details.legacy-login");
  if (d) d.open = true;
  if (q.get("code") && $("caseCode")) $("caseCode").value = q.get("code");
  if (q.get("name") && $("joinName")) $("joinName").value = q.get("name");
  if (q.get("pin") && $("joinPin")) $("joinPin").value = q.get("pin");
  joinError(msg);
  var e = $("joinErr");
  if (e && e.scrollIntoView) e.scrollIntoView({ block: "center" });
}

function logout(msg) {
  stopInboxWatcher();
    if (HOUSE_ANNOUNCEMENTS_TIMER) {
    clearInterval(HOUSE_ANNOUNCEMENTS_TIMER);
    HOUSE_ANNOUNCEMENTS_TIMER = null;
  }
  TOKEN = null;
  ME = null;

  try {
    localStorage.removeItem(TOKEN_KEY);
    ACCOUNT_TOKEN = localStorage.getItem(ACCOUNT_TOKEN_KEY);
  } catch (e) {
    ACCOUNT_TOKEN = null;
  }

  showJoin();
  accountPanel(!!ACCOUNT_TOKEN);

  if (ACCOUNT_TOKEN) {
    accountMessage(
      "accountJoinStatus",
      "Your account is still signed in. Enter your room code to resume."
    );
  }

  if (msg) joinError(msg);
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
  } else {
    ME = await api("/api/me");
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
      } else {
        dossier = await api("/api/me/dossier");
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
  var badge = $("evidenceInboxBadge");
  var alert = $("inboxAlert");
  var alertText = $("inboxAlertText");

  if (badge) {
    badge.textContent = count > 99 ? "99+" : String(count);
    badge.hidden = count === 0;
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
      '<span>✉</span>' +
      '<strong>Your inbox is clear</strong>' +
      '<p>New evidence and messages will appear here when the house releases them.</p>' +
      '</div>';
    return;
  }

  host.innerHTML = INBOX_ITEMS.slice().reverse().map(function (item) {
    var unread = !INBOX_READ[item.id];

    return (
      '<button type="button" class="inbox-item' +
        (unread ? ' is-unread' : '') +
        '" data-inbox-item="' + esc(item.id) + '">' +

        '<span class="inbox-item-icon">' +
          (item.type === "message" ? "✉" : "▤") +
        '</span>' +

        '<span class="inbox-item-copy">' +
          '<span class="inbox-item-type">' +
            esc(item.type === "message" ? "HOUSE MESSAGE" : "NEW EXHIBIT") +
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
      type: "message",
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
  if (!TOKEN || !ME) return;

  try {
    var results = await Promise.all([
      api(
        ACCOUNT_GAME_ID
          ? "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/today"
          : "/api/public/today"
      ),
      api(
        ACCOUNT_GAME_ID
          ? "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/public-evidence"
          : "/api/public/evidence"
      )
    ]);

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

    // First visit: establish a baseline, rather than flagging
    // the entire existing case file as new.
    if (!INBOX_BASELINED) {
      items.forEach(function (item) {
        INBOX_KNOWN[item.id] = true;
        INBOX_READ[item.id] = true;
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
  }
}

function startInboxWatcher() {
  if (INBOX_TIMER) clearInterval(INBOX_TIMER);

  inboxLoadState();
  refreshInbox();

  // Check for newly released items while the player app is open.
  INBOX_TIMER = setInterval(refreshInbox, 25000);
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

  if (item.type === "message") {
    setText("intelKind", "HOUSE MESSAGE");
    setText("intelTitle", item.title);
    setHtml("intelBody", fmt(item.text || item.preview || ""));
    openSheet("intelModal");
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
    } else {
      loadMoments();
    }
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
    } else {
      d = await api("/api/public/today");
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
    } else {
      d = await api("/api/me/dossier");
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
  dashMeta("dashEvidenceMeta", list.length ? list.length + (list.length === 1 ? " item" : " items") : "");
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
    } else {
      var res = await Promise.all([
        api("/api/public/evidence"),
        api("/api/me/evidence-notes").catch(function () {
          return { notes: {} };
        })
      ]);

      list = res[0];
      notes = res[1] || { notes: {} };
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
    } else {
      await api("/api/me/evidence-notes", {
        method: "POST",
        body: JSON.stringify(body)
      });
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
    var a = ACCOUNT_GAME_ID
      ? await accountRequest(
          "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/abilities",
          null
        )
      : await api("/api/me/abilities");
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

    var res = ACCOUNT_GAME_ID
      ? await accountRequest(
          "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/abilities/use",
          abilityPayload
        )
      : await api("/api/me/abilities/use", {
          method: "POST",
          body: JSON.stringify(abilityPayload)
        });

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
async function loadMoments() {
  var names = [];
  try {
    var gamePath = "/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID);
    var p = ACCOUNT_TOKEN && ACCOUNT_GAME_ID
      ? await accountRequest(gamePath + "/moments", null)
      : await api("/api/me/players");
    var me = String((ME && ME.name) || "").toLowerCase();
    var playerList = ACCOUNT_TOKEN && ACCOUNT_GAME_ID ? (p.cast || []) : (p.players || []);
    names = playerList.map(function (x) { return typeof x === "string" ? x : x.name; }).filter(function (n) { return n && n.toLowerCase() !== me; });
  } catch (e) { toast(e.message); }
  var opts = '<option value="">Choose\u2026</option>' + names.map(function (n) { return '<option value="' + esc(n) + '">' + esc(n) + "</option>"; }).join("");
  ["suspectA", "suspectB", "finalVote"].forEach(function (id) { var el = $(id); if (el) el.innerHTML = opts; });
  setHtml("finalExposed", names.length ? '<p class="muted small">Whose secrets did you uncover? (optional)</p>' + names.map(function (n) {
    return '<label class="check-row"><input type="checkbox" value="' + esc(n) + '"><span>' + esc(n) + "</span></label>";
  }).join("") : "");
  var m = {}, fv = null;
  try {
    m = ACCOUNT_TOKEN && ACCOUNT_GAME_ID
      ? await accountRequest(gamePath + "/moments", null)
      : (await api("/api/me/moments")) || {};
  } catch (e) {}
  try {
    fv = ACCOUNT_TOKEN && ACCOUNT_GAME_ID
      ? await accountRequest(gamePath + "/final-vote", null)
      : await api("/api/me/final-vote");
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
    await (ACCOUNT_TOKEN && ACCOUNT_GAME_ID
      ? accountRequest("/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/suspects", { suspect_a: a, suspect_b: b })
      : api("/api/me/suspects", { method: "POST", body: JSON.stringify({ suspect_a: a, suspect_b: b }) }));
    toast("Suspects recorded");
    loadMoments();
  } catch (e) { toast(e.message); }
}

async function submitChallenge() {
  var n = parseInt(($("challengeNo") || {}).value || "", 10);
  if (!n || n < 1) { toast("Enter the exhibit number from the Evidence tab"); return; }
  try {
    await (ACCOUNT_TOKEN && ACCOUNT_GAME_ID
      ? accountRequest("/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/challenge", { evidence_no: n })
      : api("/api/me/challenge", { method: "POST", body: JSON.stringify({ evidence_no: n }) }));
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
    var r = await (ACCOUNT_TOKEN && ACCOUNT_GAME_ID
      ? accountRequest("/api/account/games/" + encodeURIComponent(ACCOUNT_GAME_ID) + "/final-vote", {
          vote: vote,
          exposed: exposed,
          lookout_path: path || null
        })
      : api("/api/me/final-vote", {
          method: "POST",
          body: JSON.stringify({ vote: vote, exposed: exposed, lookout_path: path || null })
        }));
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

async function loadHouseAnnouncements() {
  if (HOUSE_ANNOUNCEMENTS_LOADING) return;

  var host = $("playerHouseAnnouncements");
  if (!host) return;

  HOUSE_ANNOUNCEMENTS_LOADING = true;

  try {
    var result;

    if (ACCOUNT_TOKEN && ACCOUNT_GAME_ID) {
      result = await accountRequest(
        "/api/account/games/" +
        encodeURIComponent(ACCOUNT_GAME_ID) +
        "/announcements",
        null
      );
    } else if (TOKEN) {
      result = await api("/api/me/announcements");
    } else {
      host.innerHTML =
        '<p class="muted">Sign in and open a game to see official notices.</p>';
      return;
    }

    var announcements = result.announcements || [];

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

  } catch (e) {
    host.innerHTML = errHtml(e);
  } finally {
    HOUSE_ANNOUNCEMENTS_LOADING = false;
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
async function join() {
  var code = (($("caseCode") || {}).value || "").trim();
  var name = (($("joinName") || {}).value || "").trim();
  var pin = (($("joinPin") || {}).value || "").trim();
  if (!code || !name || !pin) { joinError("Enter the case code, your name and your PIN."); return; }
  var btn = $("btnJoin"); if (btn) btn.disabled = true;
  joinError(""); joinStatus("Checking your details\u2026");
  try {
    var r = await api("/api/auth/join", { method: "POST", body: JSON.stringify({ case_code: code, name: name, pin: pin }) });
    await startSession(r.token || r.access_token);
  } catch (e) { joinError(e.message || "Could not join"); }
  finally { joinStatus(""); if (btn) btn.disabled = false; }
}
function wire() {
  document.addEventListener("click", async function (e) {
    var t = e.target;
    var el;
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
  on("btnJoin", join);
  on("btnAccountLogin", function () { accountLogin(false); });
  on("btnAccountRegister", function () { accountLogin(true); });
  on("btnAccountResume", accountResume);
  on("btnAccountJoin", accountJoinGame);
    var accountRoomCode = $("accountRoomCode");

  if (accountRoomCode) {
    accountRoomCode.addEventListener("change", loadAccountRoster);

    accountRoomCode.addEventListener("blur", function() {
      if (accountRoomCode.value.trim()) {
        loadAccountRoster();
      }
    });
  }
  on("btnAccountSignOut", accountSignOut);
  on("btnAccountFinalVote", submitAccountFinalVote);
  on("btnAccountSuspects", submitAccountSuspects);
  on("btnAccountChallenge", submitAccountChallenge);

  on("btnAccountLookoutCommitment", function() {
    submitAccountCommitment(
      "lookout_path",
      ($("accountLookoutCommitmentChoice") || {}).value || "",
      "accountSuspectsError"
    );
  });

  on("btnAccountDoubleDealerCommitment", function() {
    submitAccountCommitment(
      "double_dealer",
      ($("accountDoubleDealerCommitmentChoice") || {}).value || "",
      "accountSuspectsError"
    );
  });
  on("btnPasswordChange", submitPasswordChange);
  on("btnPasswordChangeSignOut", accountSignOut);

  ["caseCode", "joinName", "joinPin"].forEach(function (id) {
    var el = $(id); if (el) el.addEventListener("keydown", function (e) { if (e.key === "Enter") join(); });
  });
  on("btnLogout", function () { logout(); });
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
async function boot() {
  loadBrand();
  wire();
  var q = new URLSearchParams(location.search);
  var code = q.get("code") || q.get("case_code");
  if (code && $("caseCode")) $("caseCode").value = code;
  if (q.get("name") && $("joinName")) $("joinName").value = q.get("name");
  if (q.get("pin") && $("joinPin")) $("joinPin").value = q.get("pin");
  var invite = (q.get("i") || q.get("invite") || "").trim();
  var magic = (q.get("token") || q.get("t") || "").trim();
  var linkCode = (code || "").trim(), linkName = (q.get("name") || "").trim(), linkPin = (q.get("pin") || "").trim();
  if (invite || magic || (linkCode && linkName && linkPin)) {
    showJoin(); joinStatus("Opening your case file\u2026");
    var lastErr = null;
    var attempts = [];
    if (invite) attempts.push(function () { return api("/api/auth/invite?i=" + encodeURIComponent(invite), { method: "POST", body: "{}" }); });
    if (magic) attempts.push(function () { return api("/api/auth/magic?token=" + encodeURIComponent(magic), { method: "POST", body: "{}" }); });
    if (linkCode && linkName && linkPin) attempts.push(function () {
      return api("/api/auth/join", { method: "POST", body: JSON.stringify({ case_code: linkCode, name: linkName, pin: linkPin }) });
    });
    for (var ai = 0; ai < attempts.length; ai++) {
      try {
        var res = await attempts[ai]();
        await startSession(res.token || res.access_token);
        return;
      } catch (e) { lastErr = e; }
    }
    joinStatus("");
    showLinkProblem(((lastErr && lastErr.message) ? String(lastErr.message).replace(/[.\s]+$/, "") + ". " : "") +
      "This link is from an earlier game or has expired. Ask the Archivist for a fresh link, or check the details below.", q);
    cleanUrl();
    return;
  }
  
  try { TOKEN = localStorage.getItem(TOKEN_KEY); } catch (e) { TOKEN = null; }

  if (TOKEN) {
    try {
      await startSession(TOKEN);
      return;
    } catch (e) {
      logout();
    }
  }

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

      var memberships = account.memberships || [];
      var activeMembership = memberships.find(function (m) {
        return m.status === "active";
      });

      if (activeMembership && $("accountRoomCode")) {
        $("accountRoomCode").value = activeMembership.room_code || "";
        accountMessage("accountJoinStatus",
          "Welcome back. You can resume your linked game.");
      }
    } catch (e) {
      saveAccountToken(null);
      accountPanel(false);
    }
  }

}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
