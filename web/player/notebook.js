(function () {
  "use strict";
  var KEY = "lockin_notebook_v1";

  function load() {
    try {
      return JSON.parse(localStorage.getItem(KEY) || "[]");
    } catch (e) {
      return [];
    }
  }
  function save(list) {
    localStorage.setItem(KEY, JSON.stringify(list));
  }
  function uid() {
    return "n_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 7);
  }
  function esc(s) {
    return String(s || "")
      .replace(/&/g, "&")
      .replace(/</g, "<")
      .replace(/>/g, ">")
      .replace(/"/g, """);
  }

  function render() {
    var host = document.getElementById("notebookList");
    if (!host) return;
    var list = load();
    if (!list.length) {
      host.innerHTML =
        '<div class="card muted">Your private notebook is empty. Jot theories, timelines, or questions here — only this device can see them.</div>';
      return;
    }
    host.innerHTML = list
      .map(function (n) {
        return (
          '<article class="card notebook-entry" data-id="' +
          esc(n.id) +
          '">' +
          "<h3 class=\"card-title\">" +
          esc(n.title || "Untitled") +
          "</h3>" +
          '<p class="notebook-body">' +
          esc(n.body || "").replace(/\n/g, "<br>") +
          "</p>" +
          '<p class="muted small">' +
          esc(n.updated || n.created || "") +
          "</p>" +
          '<div class="row gap">' +
          '<button type="button" class="btn secondary nb-edit" data-id="' +
          esc(n.id) +
          '">Edit</button>' +
          '<button type="button" class="btn secondary nb-del" data-id="' +
          esc(n.id) +
          '">Delete</button>' +
          "</div></article>"
        );
      })
      .join("");
  }

  function bind() {
    var titleEl = document.getElementById("nbTitle");
    var bodyEl = document.getElementById("nbBody");
    var idEl = document.getElementById("nbEditId");
    var saveBtn = document.getElementById("btnNbSave");
    var clearBtn = document.getElementById("btnNbClear");
    var host = document.getElementById("notebookList");
    if (!saveBtn) return;

    saveBtn.addEventListener("click", function () {
      var title = (titleEl && titleEl.value) || "";
      var body = (bodyEl && bodyEl.value) || "";
      if (!title.trim() && !body.trim()) {
        if (window.toast) window.toast("Write something first");
        return;
      }
      var list = load();
      var editId = idEl && idEl.value;
      var now = new Date().toISOString().slice(0, 16).replace("T", " ");
      if (editId) {
        list = list.map(function (n) {
          if (n.id === editId) {
            return { id: n.id, title: title.trim(), body: body.trim(), created: n.created, updated: now };
          }
          return n;
        });
      } else {
        list.unshift({
          id: uid(),
          title: title.trim() || "Untitled",
          body: body.trim(),
          created: now,
          updated: now,
        });
      }
      save(list);
      if (titleEl) titleEl.value = "";
      if (bodyEl) bodyEl.value = "";
      if (idEl) idEl.value = "";
      if (saveBtn) saveBtn.textContent = "Save note";
      render();
      if (window.toast) window.toast("Note saved");
    });

    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        if (titleEl) titleEl.value = "";
        if (bodyEl) bodyEl.value = "";
        if (idEl) idEl.value = "";
        if (saveBtn) saveBtn.textContent = "Save note";
      });
    }

    if (host) {
      host.addEventListener("click", function (ev) {
        var t = ev.target;
        if (!t || !t.getAttribute) return;
        var id = t.getAttribute("data-id");
        if (!id) return;
        if (t.classList.contains("nb-del")) {
          save(load().filter(function (n) { return n.id !== id; }));
          render();
          if (window.toast) window.toast("Note deleted");
        }
        if (t.classList.contains("nb-edit")) {
          var n = load().find(function (x) { return x.id === id; });
          if (!n) return;
          if (titleEl) titleEl.value = n.title || "";
          if (bodyEl) bodyEl.value = n.body || "";
          if (idEl) idEl.value = n.id;
          if (saveBtn) saveBtn.textContent = "Update note";
          if (titleEl) titleEl.focus();
        }
      });
    }

    document.querySelectorAll('[data-go="notebook"]').forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (typeof window.showTab === "function") window.showTab("notebook");
        else {
          document.querySelectorAll(".tab-panel").forEach(function (p) {
            p.hidden = p.id !== "tab-notebook";
          });
          render();
        }
      });
    });

    var orig = window.showTab;
    if (typeof orig === "function") {
      window.showTab = function (name) {
        orig(name);
        if (name === "notebook") render();
      };
    }
    render();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
  window.renderNotebook = render;
})();
