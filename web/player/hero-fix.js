(function () {
  "use strict";
  function applyHero() {
    var hero = document.getElementById("caseHero");
    if (!hero) return;
    var art = hero.querySelector(".case-hero-art");
    if (!art) return;
    var bg = art.style.backgroundImage || "";
    // If no image set, or broken tiny shard path, use the full manor photo
    var needs =
      !bg ||
      bg === "none" ||
      bg.indexOf("locations/manor") !== -1 ||
      bg.indexOf("locations/cotswolds") !== -1 ||
      bg.indexOf("locations/farmhouse") !== -1 ||
      bg.indexOf("locations/meadowbrook") !== -1;
    if (needs) {
      art.style.backgroundImage =
        'url("/player/images/evidence/Manor.house.jpg")';
      art.style.backgroundSize = "cover";
      art.style.backgroundPosition = "center 40%";
      hero.hidden = false;
    }
  }
  // Run after app paints Today
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      setTimeout(applyHero, 400);
      setTimeout(applyHero, 1200);
    });
  } else {
    setTimeout(applyHero, 400);
    setTimeout(applyHero, 1200);
  }
  // Also when switching to Today tab
  document.addEventListener(
    "click",
    function (e) {
      var t = e.target;
      if (t && t.getAttribute && t.getAttribute("data-tab") === "home") {
        setTimeout(applyHero, 200);
      }
    },
    true
  );
  window.LOCKIN_FORCE_HERO = applyHero;
})();
