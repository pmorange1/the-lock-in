(function () {
  "use strict";
  function $(id) { return document.getElementById(id); }

  async function callUse(preview) {
    var key = window.selectedAbility || window.LOCKIN_SELECTED_ABILITY || window.__lastAbilityKey;
    if (!key) {
      var active = document.querySelector("#abilityList .card.active, #abilityList button.active, #abilityList [aria-pressed='true'], #abilityList [data-key]");
      if (active) key = active.getAttribute("data-key") || active.dataset.key;
    }
    if (!key) {
      if (window.toast) window.toast("Select an ability first");
      return;
    }
    var argEl = $("abilityArg");
    var arg = argEl ? argEl.value : "";
    var token = window.TOKEN || localStorage.getItem("player_token") || localStorage.getItem("lockin_token") || "";
    try {
      var res = await fetch("/api/me/abilities/use", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: token ? "Bearer " + token : "",
        },
        body: JSON.stringify({ key: key, arg: arg || null, preview: !!preview }),
      });
      var text = await res.text();
      var data = null;
      try { data = JSON.parse(text); } catch (e) {}
      if (!res.ok) {
        var msg = (data && (data.detail || data.message)) || text || res.statusText;
        if (typeof msg === "object") msg = JSON.stringify(msg);
        if (window.toast) window.toast(String(msg).slice(0, 220));
        var out = $("abilityResult");
        if (out) {
          out.hidden = false;
          out.innerHTML = '<p class="error">' + String(msg).replace(/</g, "<") + "</p>";
        }
        return;
      }
      var out2 = $("abilityResult");
      if (out2 && data) {
        out2.hidden = false;
        var html = String(data.reply || "").replace(/\n/g, "<br>").replace(/\*(.*?)\*/g, "<b>$1</b>");
        if (data.public) {
          html += '<p class="eyebrow red" style="margin-top:.8rem">POSTED TO THE GROUP</p>' +
            String(data.public).replace(/\n/g, "<br>");
        }
        out2.innerHTML = html;
      }
      if (window.toast) window.toast(preview ? "Preview ready" : "Ability used");
    } catch (err) {
      if (window.toast) window.toast(err.message || "Network error");
    }
  }

  function bind() {
    var list = $("abilityList");
    if (list) {
      list.addEventListener("click", function (e) {
        var t = e.target;
        while (t && t !== list) {
          var k = t.getAttribute && (t.getAttribute("data-key") || (t.dataset && t.dataset.key));
          if (k) {
            window.__lastAbilityKey = k;
            window.selectedAbility = k;
            break;
          }
          if (t.classList && t.classList.contains("card")) {
            var btn = t.querySelector("[data-key]");
            if (btn) {
              window.__lastAbilityKey = btn.getAttribute("data-key");
              window.selectedAbility = window.__lastAbilityKey;
            }
          }
          t = t.parentNode;
        }
      });
    }
    var run = $("btnAbilityRun");
    var prev = $("btnAbilityPreview");
    if (run) {
      run.addEventListener("click", function (e) {
        e.preventDefault();
        e.stopPropagation();
        callUse(false);
      }, true);
    }
    if (prev) {
      prev.addEventListener("click", function (e) {
        e.preventDefault();
        e.stopPropagation();
        callUse(true);
      }, true);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
