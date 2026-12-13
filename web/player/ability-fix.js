(function () {
  "use strict";
  function $(id) { return document.getElementById(id); }

  function toast(msg) {
    if (window.toast) return window.toast(msg);
    var el = $("toast");
    if (!el) return;
    el.hidden = false;
    el.textContent = String(msg || "");
    clearTimeout(el._t);
    el._t = setTimeout(function () { el.hidden = true; }, 3200);
  }

  function currentKey() {
    return (
      window.selectedAbility ||
      window.LOCKIN_SELECTED_ABILITY ||
      window.__lastAbilityKey ||
      null
    );
  }

  async function callUse(preview) {
    var key = currentKey();
    if (!key) {
      var active = document.querySelector(
        "#abilityList [data-ability], #abilityList [data-key], #abilityList .card.active"
      );
      if (active) {
        key =
          active.getAttribute("data-ability") ||
          active.getAttribute("data-key") ||
          (active.dataset && (active.dataset.ability || active.dataset.key));
      }
    }
    if (!key) {
      toast("Select an ability first");
      var out0 = $("abilityResult");
      if (out0) {
        out0.hidden = false;
        out0.innerHTML = '<p class="error">Select an ability from the list above, then try again.</p>';
      }
      return;
    }

    var argEl = $("abilityArg");
    var arg = argEl ? (argEl.value || "").trim() : "";
    var token =
      window.TOKEN ||
      localStorage.getItem("player_token") ||
      localStorage.getItem("lockin_token") ||
      "";

    var out = $("abilityResult");
    if (out) {
      out.hidden = false;
      out.innerHTML = '<p class="muted">Working…</p>';
    }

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
        msg = String(msg).slice(0, 280);
        toast(msg);
        if (out) out.innerHTML = '<p class="error">' + msg.replace(/</g, "&lt;") + "</p>";
        return;
      }

      if (out && data) {
        var html = String(data.reply || "Done.")
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/\n/g, "<br>")
          .replace(/\*(.*?)\*/g, "<b>$1</b>");
        if (data.public) {
          html +=
            '<p class="eyebrow red" style="margin-top:.8rem">POSTED TO THE GROUP</p>' +
            String(data.public)
              .replace(/&/g, "&amp;")
              .replace(/</g, "&lt;")
              .replace(/\n/g, "<br>");
        }
        out.innerHTML = html;
      }
      toast(preview ? "Preview ready" : "Ability used");
      if (!preview && typeof window.loadAbilities === "function") {
        try { window.loadAbilities(); } catch (e) {}
      }
    } catch (err) {
      var em = (err && err.message) || "Network error";
      toast(em);
      if (out) out.innerHTML = '<p class="error">' + String(em).replace(/</g, "&lt;") + "</p>";
    }
  }

  function bindSelect() {
    var list = $("abilityList");
    if (!list || list._abilityBound) return;
    list._abilityBound = true;
    list.addEventListener("click", function (e) {
      var t = e.target;
      while (t && t !== list) {
        var k =
          (t.getAttribute &&
            (t.getAttribute("data-ability") || t.getAttribute("data-key"))) ||
          (t.dataset && (t.dataset.ability || t.dataset.key));
        if (k) {
          window.__lastAbilityKey = k;
          window.selectedAbility = k;
          window.LOCKIN_SELECTED_ABILITY = k;
          list.querySelectorAll(".card").forEach(function (c) {
            c.classList.remove("active");
          });
          var card = t.closest(".card");
          if (card) card.classList.add("active");
          if ($("abilityRunner")) $("abilityRunner").hidden = false;
          if ($("abilityArg")) $("abilityArg").value = "";
          if ($("abilityResult")) {
            $("abilityResult").hidden = true;
            $("abilityResult").innerHTML = "";
          }
          break;
        }
        t = t.parentNode;
      }
    });
  }

  function bindButtons() {
    var run = $("btnAbilityRun");
    var prev = $("btnAbilityPreview");
    if (run && !run._abilityBound) {
      run._abilityBound = true;
      run.addEventListener(
        "click",
        function (e) {
          e.preventDefault();
          e.stopPropagation();
          callUse(false);
        },
        true
      );
    }
    if (prev && !prev._abilityBound) {
      prev._abilityBound = true;
      prev.addEventListener(
        "click",
        function (e) {
          e.preventDefault();
          e.stopPropagation();
          callUse(true);
        },
        true
      );
    }
  }

  function boot() {
    bindSelect();
    bindButtons();
    var list = $("abilityList");
    if (list && !list._abilityObs) {
      var obs = new MutationObserver(function () {
        bindSelect();
      });
      obs.observe(list, { childList: true, subtree: true });
      list._abilityObs = obs;
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
  window.LOCKIN_ABILITY_FIX = { use: callUse, bind: boot };
})();
