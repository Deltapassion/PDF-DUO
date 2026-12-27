/* PDF DUO — vitrine des fonctions : onglets par thème, liste qui se déroule et grande capture qui suit.
   Défile toute seule quand elle est à l'écran, s'arrête sous la souris ; au téléphone, les cartes glissent au doigt. */
(function () {
  "use strict";
  var root = document.getElementById("vt"); if (!root) return;
  var REDUCE = matchMedia("(prefers-reduced-motion: reduce)").matches, SMALL = matchMedia("(max-width: 900px)");
  var tabs = [].slice.call(root.querySelectorAll(".vt-tab")), groups = [].slice.call(root.querySelectorAll(".vt-list")), stage = root.querySelector(".vt-stage"), frame = root.querySelector(".vt-frame");
  var g = 0, k = 0, seen = false, hover = false, turn = 0;
  root.classList.add("js");
  function lang() { return document.documentElement.lang || "fr"; }
  function items(n) { return [].slice.call(groups[n].children); }
  function src(v, l) {
    var a = v.slice(0, 2), n = v.slice(2); l = l || lang();
    return a === "s:" ? "captures/site/" + l + "-" + n + ".jpg" : a === "n:" ? "notice/img/" + l + "/" + n + ".jpg" : n;
  }
  function look(it) {                                       // la capture arrive en fondu, une fois chargée
    var v = it.dataset.v, me = ++turn, el, big = /^(s:|f:)/.test(v) || it.dataset.big;
    function put(node) {
      if (me !== turn) return;
      node.className += " vt-view" + (big ? " big" : ""); frame.appendChild(node); void node.offsetWidth; node.classList.add("in");
      [].slice.call(frame.children).forEach(function (o) { if (o !== node) { o.classList.remove("in"); setTimeout(function () { o.remove(); }, 650); } });
    }
    stage.classList.toggle("zoomable", v.slice(0, 2) !== "x:");
    if (v.slice(0, 2) === "x:") { el = document.createElement("div"); el.innerHTML = document.getElementById(v.slice(2)).innerHTML; put(el); return; }
    el = new Image(); el.alt = it.querySelector("h3").textContent; el.draggable = false;
    el.onload = function () { if (!big) { el.style.maxWidth = "min(90%," + Math.round(el.naturalWidth * 1.35) + "px)"; } put(el); };
    el.onerror = function () { var e = src(v, "en"); if (el.getAttribute("src") !== e) el.src = e; };
    el.src = src(v);
  }
  function show(a, b, byHand) {
    var ch = a !== g; g = a; k = b;
    tabs.forEach(function (t, i) { t.classList.toggle("on", i === g); t.setAttribute("aria-selected", i === g); t.tabIndex = i === g ? 0 : -1; });
    groups.forEach(function (l, i) { l.classList.toggle("on", i === g); });
    items(g).forEach(function (it, i) { it.classList.toggle("on", i === k); it.setAttribute("aria-expanded", i === k); });
    var it = items(g)[k]; stage.style.setProperty("--ac", getComputedStyle(it).getPropertyValue("--ac")); look(it);
    if (SMALL.matches && (ch || byHand)) { var L = groups[g], d = it.getBoundingClientRect().left + it.offsetWidth / 2 - L.getBoundingClientRect().left - L.clientWidth / 2; L.scrollBy({ left: d, behavior: REDUCE || ch ? "auto" : "smooth" }); }
    // précharge la suivante
    var n = items(g)[k + 1]; if (n && n.dataset.v.slice(0, 2) !== "x:") new Image().src = src(n.dataset.v);
  }
  function next() { if (k + 1 < items(g).length) show(g, k + 1); else show((g + 1) % groups.length, 0); }
  function run() { root.classList.toggle("run", seen && !hover && !document.hidden && !REDUCE && !SMALL.matches); }

  tabs.forEach(function (t, i) {
    t.onclick = function () { show(i, 0, true); };
    t.onkeydown = function (e) { var d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (!d) return; if (document.documentElement.dir === "rtl") d = -d; var j = (i + d + tabs.length) % tabs.length; show(j, 0, true); tabs[j].focus(); e.preventDefault(); };
  });
  groups.forEach(function (l, a) {
    items(a).forEach(function (it, b) {
      it.tabIndex = 0; it.setAttribute("role", "button");
      it.onclick = function () { show(a, b, true); };
      it.onkeydown = function (e) { if (e.key === "Enter" || e.key === " ") { show(a, b, true); e.preventDefault(); } };
    });
    l.addEventListener("animationend", function (e) { if (e.animationName === "vtbar") next(); });
    var st; l.addEventListener("scroll", function () {        // téléphone : la carte au milieu commande la capture
      if (!SMALL.matches || !l.classList.contains("on")) return; clearTimeout(st);
      st = setTimeout(function () {
        var r = l.getBoundingClientRect(), m = r.left + r.width / 2, best = 0, bd = 1e9;
        items(a).forEach(function (it, i) { var q = it.getBoundingClientRect(), d = Math.abs(q.left + q.width / 2 - m); if (d < bd) { bd = d; best = i; } });
        if (best !== k) show(a, best);
      }, 110);
    }, { passive: true });
  });
  root.addEventListener("mouseenter", function () { hover = true; run(); });
  root.addEventListener("mouseleave", function () { hover = false; frame.style.transform = ""; run(); });
  root.addEventListener("focusin", function (e) { if (e.target.matches(":focus-visible")) { hover = true; run(); } });
  root.addEventListener("focusout", function () { hover = root.matches(":hover"); run(); });
  if (!REDUCE) stage.addEventListener("mousemove", function (e) { var r = stage.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5; frame.style.transform = "rotateY(" + (x * 7).toFixed(2) + "deg) rotateX(" + (-y * 6).toFixed(2) + "deg)"; });
  stage.onclick = function () {
    var im = frame.querySelector("img.in"), lb = document.getElementById("lb"); if (!im || !lb) return;
    lb.querySelector("img").src = im.src; lb.querySelector("img").alt = im.alt; lb.querySelector("figcaption").textContent = im.alt; lb.classList.add("on");
  };
  document.addEventListener("visibilitychange", run); SMALL.addEventListener("change", function () { run(); show(g, k); });
  document.addEventListener("sitelang", function () { show(g, k); });
  if ("IntersectionObserver" in window) new IntersectionObserver(function (e) { seen = e[0].isIntersecting; run(); }, { threshold: .35 }).observe(root);
  show(0, 0);
})();
