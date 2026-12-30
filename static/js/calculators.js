/* PipeData calculators. The formulas mirror calc.py; keep the two in step and
   run scripts/check_calculators.js after changing either. */
(function (root) {
  "use strict";

  var C = {
    STEEL_W: 10.69, KGM: 1.48816, WATER_LB_GAL: 8.3454,
    GPM: 12 * 60 / 231, G: 32.174, CP: 6.7197e-4, MM: 25.4,
    weight: function (od, t, k) { return C.STEEL_W * t * (od - t) * k; },
    area: function (d) { return Math.PI / 4 * d * d; },
    gal: function (d) { return C.area(d) * 12 / 231; },
    velocity: function (q, d) { return q / (C.GPM * C.area(d)); },
    frictionFactor: function (re, rel) {
      if (re < 2000) return 64 / re;
      var x = -2 * Math.log10(rel / 3.7 + 5.74 / Math.pow(re, 0.9));
      for (var i = 0; i < 40; i++) x = -2 * Math.log10(rel / 3.7 + 2.51 * x / re);
      return 1 / (x * x);
    },
    friction: function (q, d, rho, cp, eps) {
      var v = C.velocity(q, d), dft = d / 12;
      var re = rho * v * dft / (cp * C.CP);
      var f = C.frictionFactor(re, eps / d);
      return { v: v, re: re, f: f,
        dp: f * (100 / dft) * rho * v * v / (2 * C.G) / 144 };
    },
    wallRequired: function (od, p, s, e, w, y, c, tol) {
      var t = p * od / (2 * (s * e * w + p * y));
      if (t >= od / 6 || p / (s * e) > 0.385) return null;
      return { t: t, min: t + c, nom: (t + c) / (1 - tol) };
    },
    pressureAllowed: function (od, t, s, e, w, y, c, tol) {
      var left = t * (1 - tol) - c;
      if (left <= 0) return 0;
      if (left >= od / 6) return null;
      return 2 * s * e * w * left / (od - 2 * y * left);
    }
  };

  if (typeof module !== "undefined" && module.exports) { module.exports = C; return; }

  var form = document.getElementById("calc");
  if (!form) return;
  var sizes = JSON.parse(document.getElementById("pipe-data").textContent);
  var out = document.getElementById("calc-out");
  var say = document.getElementById("calc-say");
  var body = document.getElementById("calc-rows");

  /* Thousands separators on the integer part only. */
  function num(v, dp) {
    var p = v.toFixed(dp).split(".");
    p[0] = p[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return p.join(".");
  }
  function el(name) { return form.elements[name]; }
  function val(name) { return parseFloat(String(el(name).value).replace(",", ".")); }
  function size() {
    var n = el("nps").value;
    return sizes.filter(function (s) { return s.n === n; })[0];
  }
  function label(k) { return /^\d/.test(k) ? "Sch " + k : k; }
  function groups(s) {
    var g = [];
    s.w.forEach(function (kv) {
      var hit = g.filter(function (x) { return x.t === kv[1]; })[0];
      if (hit) hit.k.push(kv[0]); else g.push({ t: kv[1], k: [kv[0]] });
    });
    g.sort(function (a, b) { return a.t - b.t; });
    g.forEach(function (x) { x.name = x.k.map(label).join(" / "); });
    return g;
  }
  function wall(s, sched) {
    var hit = s.w.filter(function (kv) { return kv[0] === sched; })[0];
    return hit ? hit[1] : null;
  }
  function facts(rows) {
    out.innerHTML = rows.map(function (r) {
      return "<div><dt>" + r[0] + "</dt><dd>" + r[1] + "</dd></div>";
    }).join("");
  }
  function rowsHtml(rows) {
    body.innerHTML = rows.map(function (r) {
      return "<tr" + (r.pick ? ' class="pick"' : "") + ">" + r.c.map(function (c) {
        return "<td>" + c + "</td>";
      }).join("") + "</tr>";
    }).join("");
  }
  function fail(msg) {
    say.innerHTML = msg; out.innerHTML = ""; if (body) body.innerHTML = "";
  }
  /* A field is usable if it is a number inside [lo, hi]; the message names it. */
  function bad(name, lo, hi) {
    var v = val(name);
    if (isFinite(v) && v >= lo && v <= hi) return false;
    fail("Check <strong>" + el(name).getAttribute("data-label") +
      "</strong>: enter a number from " + num(lo, 0) + " to " + num(hi, 0) + ".");
    return true;
  }

  var kinds = {
    weight: function () {
      if (bad("piece", 0, 1e6) || bad("qty", 0, 1e5) || bad("sg", 0, 25)) return;
      var s = size(), t = parseFloat(el("wall").value);
      var name = el("wall").options[el("wall").selectedIndex].getAttribute("data-name");
      var ft = val("piece") * (el("lunit").value === "m" ? 1 / 0.3048 : 1) * val("qty");
      var w = C.weight(s.o, t, parseFloat(el("mat").value));
      var d = s.o - 2 * t;
      var fill = C.gal(d) * C.WATER_LB_GAL * val("sg");
      say.innerHTML = "<strong>" + num(w * ft, 0) + " lb (" + num(w * ft * 0.45359237, 0) +
        " kg)</strong> empty for " + num(ft, 1) + " ft of NPS " + s.n + " " + name + " pipe.";
      facts([
        ["Weight per foot", num(w, 2) + " lb/ft"],
        ["Weight per metre", num(w * C.KGM, 2) + " kg/m"],
        ["Contents per foot", num(fill, 2) + " lb/ft"],
        ["Full, per foot", num(w + fill, 2) + " lb/ft"],
        ["Total, full", num((w + fill) * ft, 0) + " lb (" + num((w + fill) * ft * 0.45359237, 0) + " kg)"],
        ["Volume held", num(C.gal(d) * ft, 1) + " US gal (" + num(C.gal(d) * ft * 3.785411784, 0) + " L)"],
        ["Outside surface", num(Math.PI * s.o / 12 * ft, 1) + " ft² (" + num(Math.PI * s.o / 12 * ft * 0.09290304, 1) + " m²)"]
      ]);
    },

    flow: function () {
      if (bad("flow", 0.01, 1e6) || bad("vmax", 0.1, 100) || bad("len", 0, 1e6) ||
          bad("rho", 1, 200) || bad("cp", 0.01, 1e5)) return;
      var q = val("flow") * parseFloat(el("funit").value), vmax = val("vmax");
      var dpmax = el("dpmax").value.trim() === "" ? Infinity : val("dpmax");
      if (!(dpmax > 0)) { fail("Check <strong>Maximum friction loss</strong>: leave it empty or enter a number above 0."); return; }
      var eps = parseFloat(el("eps").value), sched = el("sched").value;
      var list = [];
      sizes.forEach(function (s) {
        var t = wall(s, sched);
        if (t === null || (el("odd").checked && s.odd)) return;
        var r = C.friction(q, s.o - 2 * t, val("rho"), val("cp"), eps);
        r.s = s; r.d = s.o - 2 * t; list.push(r);
      });
      var i = -1;
      for (var j = 0; j < list.length; j++) {
        if (list[j].v <= vmax && list[j].dp <= dpmax) { i = j; break; }
      }
      if (i < 0) { fail("No size listed in " + label(sched) + " is large enough for that flow within those limits."); return; }
      var p = list[i], ft = val("len");
      say.innerHTML = "<strong>NPS " + p.s.n + " " + label(sched) + "</strong> is the smallest size that meets the limits, at " +
        num(p.v, 1) + " ft/s and " + num(p.dp, 2) + " psi per 100 ft.";
      facts([
        ["Bore", num(p.d, 3) + " in"],
        ["Velocity", num(p.v, 2) + " ft/s (" + num(p.v * 0.3048, 2) + " m/s)"],
        ["Reynolds number", num(p.re, 0)],
        ["Flow regime", p.re < 2000 ? "Laminar" : p.re < 4000 ? "Critical zone, uncertain" : "Turbulent"],
        ["Friction factor (Darcy)", num(p.f, 4)],
        ["Loss over " + num(ft, 0) + " ft", num(p.dp * ft / 100, 2) + " psi"],
        ["Head loss", num(p.dp * ft / 100 * 144 / val("rho"), 1) + " ft"]
      ]);
      rowsHtml(list.slice(Math.max(0, i - 2), i + 4).map(function (r) {
        return { pick: r === p, c: ["NPS " + r.s.n, num(r.d, 3) + " in", num(r.v, 2) + " ft/s",
          num(r.dp, 2), num(r.dp * ft / 100, 2) + " psi",
          r.v <= vmax && r.dp <= dpmax ? '<span class="yes">Yes</span>' : '<span class="na">No</span>'] };
      }));
    },

    wall: function () {
      if (bad("p", 0, 1e5) || bad("s", 100, 1e5) || bad("w", 0.1, 1) || bad("y", 0, 0.7) ||
          bad("c", 0, 2) || bad("tol", 0, 50)) return;
      var z = size(), P = val("p") * parseFloat(el("punit").value);
      var S = val("s"), E = parseFloat(el("e").value), W = val("w"), Y = val("y"), c = val("c"), tol = val("tol") / 100;
      var r = C.wallRequired(z.o, P, S, E, W, Y, c, tol);
      if (!r) {
        fail("That pressure needs a wall of D/6 or more, or P/SE above 0.385. The equation does not apply there and ASME B31.3 calls for special consideration.");
        return;
      }
      var g = groups(z), pick = null;
      g.forEach(function (x) { if (!pick && x.t >= r.nom) pick = x; });
      say.innerHTML = pick ? "<strong>" + pick.name + "</strong> (" + num(pick.t, 3) + " in) is the lightest listed NPS " + z.n +
          " wall that meets " + num(P, 0) + " psig on these inputs."
        : "No listed NPS " + z.n + " wall is heavy enough. The order would need a wall of at least " + num(r.nom, 3) + " in.";
      facts([
        ["Pressure design thickness", num(r.t, 4) + " in"],
        ["Plus allowance", num(r.min, 4) + " in"],
        ["Nominal wall needed", num(r.nom, 4) + " in (" + num(r.nom * C.MM, 2) + " mm)"],
        ["Barlow, for comparison", num(P * z.o / (2 * S * E), 4) + " in"]
      ]);
      rowsHtml(g.map(function (x) {
        var a = C.pressureAllowed(z.o, x.t, S, E, W, Y, c, tol);
        return { pick: x === pick, c: [x.name, num(x.t, 3) + " in", num(x.t * (1 - tol) - c, 4) + " in",
          a === null ? '<span class="na">wall over D/6</span>' : num(a, 0) + " psig",
          x.t >= r.nom ? '<span class="yes">Yes</span>' : '<span class="na">No</span>'] };
      }));
    }
  };

  function fillWalls(keep) {
    var sel = el("wall");
    if (!sel) return;
    var g = groups(size()), want = null;
    g.forEach(function (x) { if (keep && x.k.indexOf(keep) >= 0) want = x; });
    sel.innerHTML = g.map(function (x) {
      return '<option value="' + x.t + '" data-name="' + x.name + '" data-k="' + x.k[0] + '"' +
        (x === want ? " selected" : "") + ">" + x.name + " — " + num(x.t, 3) + " in</option>";
    }).join("");
  }
  function run() { kinds[form.getAttribute("data-kind")](); }

  form.addEventListener("submit", function (e) { e.preventDefault(); });
  form.addEventListener("input", function (e) {
    if (e.target.name === "nps" && el("wall")) {
      var o = el("wall").options[el("wall").selectedIndex];
      fillWalls(o ? o.getAttribute("data-k") : "40");
    }
    if (e.target.name === "fluid" && e.target.value) {
      var f = e.target.value.split("|");
      el("rho").value = f[0]; el("cp").value = f[1];
    }
    if (e.target.name === "rho" || e.target.name === "cp") el("fluid").value = "";
    run();
  });

  /* A size page links here as #nps=4 or #nps=1-1-2. */
  function fromHash() {
    var m = /nps=([0-9-]+)/.exec(window.location.hash);
    if (!m || !el("nps")) return;
    var s = sizes.filter(function (x) { return x.n.replace(/[ \/]/g, "-") === m[1]; })[0];
    if (!s) return;
    el("nps").value = s.n;
    fillWalls("40");
    run();
  }
  window.addEventListener("hashchange", fromHash);
  fromHash();
  run();
})(this);
