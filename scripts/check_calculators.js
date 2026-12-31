/* Compare static/js/calculators.js with calc.py over a grid of inputs.
   Run from the repository root: node scripts/check_calculators.js */
"use strict";
const { execFileSync } = require("child_process");
const C = require("../static/js/calculators.js");

const py = `
import itertools, json, calc
out = {"weight": [], "friction": [], "wall": [], "hold": []}
pipes = [(0.405, .068), (1.315, .133), (2.375, .436), (4.5, .237), (6.625, .28),
         (6.625, .864), (10.75, .365), (16, .188), (24, .375), (36, 1.0)]
for (od, t), k in itertools.product(pipes, (1, 1.015)):
    out["weight"].append([[od, t, k], calc.weight(od, t, k)])
for (od, t), q, (rho, cp), e in itertools.product(
        pipes, (.5, 5, 50, 400, 3000, 20000),
        list(calc.WATER.values()) + [(56.0, 100.0), (54.0, 2000.0)],
        calc.ROUGHNESS.values()):
    d = calc.bore(od, t)
    out["friction"].append([[q, d, rho, cp, e], calc.friction(q, d, rho, cp, e)])
for (od, t), p, s, e, c, tol in itertools.product(
        pipes, (50, 285, 900, 3000, 9000), (12000, 17300, 20000), (1, .85, .6),
        (0, .0625, .125), (0, .125)):
    out["wall"].append([[od, p, s, e, 1, .4, c, tol],
                        calc.wall_required(od, p, s, e, 1, .4, c, tol)])
    out["hold"].append([[od, t, s, e, 1, .4, c, tol],
                        calc.pressure_allowed(od, t, s, e, 1, .4, c, tol)])
print(json.dumps(out))
`;
const ref = JSON.parse(execFileSync("python3", ["-c", py],
  { encoding: "utf8", maxBuffer: 1 << 26 }));

const run = {
  weight: a => C.weight(...a),
  friction: a => { const r = C.friction(...a); return [r.v, r.re, r.f, r.dp]; },
  wall: a => { const r = C.wallRequired(...a); return r && [r.t, r.min, r.nom]; },
  hold: a => C.pressureAllowed(...a),
};
let bad = 0, n = 0;
for (const kind of Object.keys(run)) {
  for (const [args, want] of ref[kind]) {
    const got = [].concat(run[kind](args)), w = [].concat(want);
    n++;
    const same = got.length === w.length && got.every((g, i) =>
      g === w[i] || Math.abs(g - w[i]) <= 1e-9 * Math.max(1, Math.abs(w[i])));
    if (!same) { bad++; if (bad < 10) console.error(kind, args, got, w); }
  }
}
console.log(`${n} cases compared, ${bad} differ`);
process.exit(bad ? 1 : 0);
