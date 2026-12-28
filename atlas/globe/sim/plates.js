// plates.js SEED OUT : a couple of hundred million years of drifting plates. After Cortial and others, "Procedural Tectonic Planets" (2019):
// each plate carries its own crust in its own turning frame. Sea floor is made where plates part and goes under where they meet;
// land that meets land crumples and thickens. Heights in km, distances in km, times in millions of years.
"use strict";
const fs = require("fs"), { Grid, rng, noise } = require("./grid.js");
const seed = +process.argv[2] || 1, out = process.argv[3], EARTH = 6371, G = new Grid(200), { N, x: X, y: Y, z: Z } = G, NB = G.neighbours();
const r = rng(seed), { fbm, n3 } = noise(seed + 7), KM = EARTH * Math.PI / 2 / G.n, DT = 1.25, STEPS = 170, ball = () => { const z = r() * 2 - 1, a = r() * 2 * Math.PI, q = Math.sqrt(1 - z * z); return [q * Math.cos(a), z, q * Math.sin(a)]; };
const rot = (a, t) => { const [x, y, z] = a, c = Math.cos(t), s = Math.sin(t), k = 1 - c; return [c + x * x * k, x * y * k - z * s, x * z * k + y * s, y * x * k + z * s, c + y * y * k, y * z * k - x * s, z * x * k - y * s, z * y * k + x * s, c + z * z * k]; };
const mul = (a, b) => { const o = Array(9); for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) o[i * 3 + j] = a[i * 3] * b[j] + a[i * 3 + 1] * b[3 + j] + a[i * 3 + 2] * b[6 + j]; return o; };

// first land: a few old cores that lie close together, a third of the ball
const cores = [], c0 = ball();
for (let i = 0; i < 9; i++) { const b = ball(), k = i < 6 ? 1.15 : .1, v = [b[0] + c0[0] * k, b[1] + c0[1] * k, b[2] + c0[2] * k], l = Math.hypot(...v); cores.push([...v.map(q => q / l), .3 + r() * .34]); }
const land0 = new Float32Array(N);
for (let i = 0; i < N; i++) { let m = -9; for (const c of cores) m = Math.max(m, c[3] - Math.acos(Math.min(1, X[i] * c[0] + Y[i] * c[1] + Z[i] * c[2]))); land0[i] = m + fbm(X[i] * 2.2, Y[i] * 2.2, Z[i] * 2.2, 5) * .42; }
const cut = Float32Array.from(land0).sort()[Math.floor(N * .655)];

// plates: patches round scattered middles, with crooked edges, big ones and small ones
const plates = [];
function plate(axis, cm) { const p = { R: [1, 0, 0, 0, 1, 0, 0, 0, 1], ax: axis, w: cm * 10 / EARTH, on: new Uint8Array(N), cont: new Uint8Array(N), e: new Float32Array(N), born: new Float32Array(N), oro: new Float32Array(N).fill(-900), df: new Float32Array(N).fill(-1), grain: new Float32Array(N) }; plates.push(p); return p; }
const mids = []; for (let i = 0; i < 15; i++) mids.push([...ball(), i < 7 ? .30 : r() * .16]);
mids.forEach(() => plate(ball(), 2 + r() * 5.5)); // cm a year
for (let i = 0; i < N; i++) {
  const a = 1.6, wx = X[i] + .33 * fbm(X[i] * a + 9, Y[i] * a, Z[i] * a, 5), wy = Y[i] + .33 * fbm(X[i] * a, Y[i] * a + 19, Z[i] * a, 5), wz = Z[i] + .33 * fbm(X[i] * a, Y[i] * a, Z[i] * a + 29, 5); let b = 0, m = 9;
  mids.forEach((c, k) => { const d = Math.hypot(wx - c[0], wy - c[1], wz - c[2]) - c[3]; if (d < m) { m = d; b = k; } });
  const p = plates[b]; p.on[i] = 1; p.cont[i] = land0[i] > cut ? 1 : 0; p.e[i] = p.cont[i] ? .35 + .35 * fbm(X[i] * 3, Y[i] * 3, Z[i] * 3 + 40, 4) : -4.6; p.born[i] = -40 - 90 * r(); p.grain[i] = 0;
}
// the old plates part at first, as when a great land breaks up
plates.forEach((p, k) => { const c = mids[k], v = [c[0] - c0[0] * .2, c[1] - c0[1] * .2, c[2] - c0[2] * .2], a = [c0[1] * v[2] - c0[2] * v[1], c0[2] * v[0] - c0[0] * v[2], c0[0] * v[1] - c0[1] * v[0]], l = Math.hypot(...a) || 1, j = ball(); const m = a.map((q, i) => q / l + j[i] * .75), n = Math.hypot(...m); p.ax = m.map(q => q / n); });

const spots = Array.from({ length: 9 }, () => [...ball(), .6 + r() * .8]); // deep plumes that stay put while the plates slide over them
const own = new Int16Array(N), loc = new Int32Array(N), under = new Int16Array(N), up = new Float32Array(N), dist = new Float32Array(N), kind = new Uint8Array(N), src = new Float32Array(N), qd = new Int32Array(N * 2);
let last = null;
for (let step = 0, t = 0; step < STEPS; step++, t += DT) {
  // now and then a big plate tears in two
  if (step % 28 === 14) {
    const size = plates.map(p => { let s = 0, l = 0; for (let i = 0; i < N; i++) if (p.on[i]) { s++; l += p.cont[i]; } return [s, l]; });
    let b = 0; size.forEach((s, k) => { if (s[0] + s[1] > size[b][0] + size[b][1]) b = k; });
    const p = plates[b], cells = []; for (let i = 0; i < N; i += 7) if (p.on[i]) cells.push(i);
    const m = [0, 0, 0]; cells.forEach(i => { m[0] += X[i]; m[1] += Y[i]; m[2] += Z[i]; }); const l = Math.hypot(...m), mm = m.map(v => v / l), h = ball(), q = [mm[1] * h[2] - mm[2] * h[1], mm[2] * h[0] - mm[0] * h[2], mm[0] * h[1] - mm[1] * h[0]], ql = Math.hypot(...q); q.forEach((_, i) => q[i] /= ql);
    const o = plate(p.ax.slice(), 0); o.R = p.R.slice(); o.w = p.w;
    for (let i = 0; i < N; i++) if (p.on[i] && X[i] * q[0] + Y[i] * q[1] + Z[i] * q[2] + .28 * fbm(X[i] * 2.1 + step, Y[i] * 2.1, Z[i] * 2.1, 5) > 0) { for (const f of ["on", "cont", "e", "born", "oro", "df", "grain"]) o[f][i] = p[f][i]; p.on[i] = 0; }
    const wax = [mm[1] * q[2] - mm[2] * q[1], mm[2] * q[0] - mm[0] * q[2], mm[0] * q[1] - mm[1] * q[0]], push = (3 + r() * 2) * 10 / EARTH; // parting across the tear
    for (const [pl, s] of [[p, -1], [o, 1]]) { const R = pl.R, a = wax, wv = [R[0] * a[0] + R[1] * a[1] + R[2] * a[2], R[3] * a[0] + R[4] * a[1] + R[5] * a[2], R[6] * a[0] + R[7] * a[1] + R[8] * a[2]], v = pl.ax.map((c, i) => c * pl.w * .5 + s * wv[i] * push), n = Math.hypot(...v); pl.ax = v.map(c => c / n); pl.w = n; }
  }
  for (const p of plates) p.R = mul(rot(p.ax, p.w * DT), p.R);
  // who lies on top at every spot
  own.fill(-1); under.fill(-1);
  plates.forEach((p, k) => {
    const R = p.R; for (let i = 0; i < N; i++) {
      const x = X[i], y = Y[i], z = Z[i], j = G.idx(R[0] * x + R[3] * y + R[6] * z, R[1] * x + R[4] * y + R[7] * z, R[2] * x + R[5] * y + R[8] * z);
      if (!p.on[j]) continue;
      if (own[i] < 0) { own[i] = k; loc[i] = j; continue; }
      const o = plates[own[i]], a = loc[i], win = p.cont[j] !== o.cont[a] ? p.cont[j] > o.cont[a] : p.cont[j] ? p.e[j] > o.e[a] : p.born[j] > o.born[a]; // land over sea, younger sea floor over older
      if (win) { under[i] = own[i]; own[i] = k; loc[i] = j; } else under[i] = k;
    }
  });
  // gaps: new sea floor, handed to whichever plate is beside it
  let gaps = []; for (let i = 0; i < N; i++) if (own[i] < 0) gaps.push(i);
  while (gaps.length) {
    const set = [], rest = []; for (const i of gaps) { let k = -1, c = 0, a = 0, s = null, m = 0; for (let q = 0; q < 8; q++) { const j = NB[i * 8 + q]; if (own[j] >= 0) { m++; if (own[j] === k) c++; else if (!c) { k = own[j]; c = 1; } else c--; } } if (k < 0) rest.push(i); else set.push([i, k, m]); }
    if (!set.length) break;
    for (const [i, k, m] of set) {
      const p = plates[k], R = p.R, x = X[i], y = Y[i], z = Z[i], j = G.idx(R[0] * x + R[3] * y + R[6] * z, R[1] * x + R[4] * y + R[7] * z, R[2] * x + R[5] * y + R[8] * z);
      let from = -1; if (m >= 7) for (let q = 0; q < 8; q++) { const b = NB[i * 8 + q]; if (own[b] === k) { from = loc[b]; break; } } // a pinhole, not a rift
      own[i] = k; loc[i] = j; p.on[j] = 1;
      if (from >= 0) for (const f of ["cont", "e", "born", "oro", "df", "grain"]) p[f][j] = p[f][from]; else { p.cont[j] = 0; p.born[j] = t; p.e[j] = -2.6; p.oro[j] = -900; p.df[j] = -1; }
    } gaps = rest;
  }
  // fronts: 1 sea under land, 2 sea under sea, 3 land against land. src is how fast they close.
  dist.fill(1e9); kind.fill(0); src.fill(0); let n = 0; const drag = plates.map(() => [0, 0, 0, 0]);
  const vel = (k, i) => { const p = plates[k], a = p.ax, w = p.w * EARTH; return [w * (a[1] * Z[i] - a[2] * Y[i]), w * (a[2] * X[i] - a[0] * Z[i]), w * (a[0] * Y[i] - a[1] * X[i])]; };
  for (let i = 0; i < N; i++) if (under[i] >= 0) {
    const a = plates[own[i]], u = plates[under[i]], R = u.R, x = X[i], y = Y[i], z = Z[i], j = G.idx(R[0] * x + R[3] * y + R[6] * z, R[1] * x + R[4] * y + R[7] * z, R[2] * x + R[5] * y + R[8] * z), va = vel(own[i], i), vu = vel(under[i], i), v = Math.hypot(va[0] - vu[0], va[1] - vu[1], va[2] - vu[2]);
    const lc = a.cont[loc[i]], uc = u.cont[j]; kind[i] = uc && lc ? 3 : lc ? 1 : 2; src[i] = v; dist[i] = 0; qd[n++] = i;
    if (uc && lc) { const d = drag[own[i]], e = drag[under[i]], ua = u.ax, aa = a.ax; for (let q = 0; q < 3; q++) { d[q] += ua[q] * u.w; e[q] += aa[q] * a.w; } d[3]++; e[3]++; }
    u.on[j] = 0; // gone under, or taken up into the thickened land above
  }
  drag.forEach((d, k) => { if (d[3] > 25) { const p = plates[k], f = Math.min(.09, d[3] / 6000), v = p.ax.map((c, q) => c * p.w * (1 - f) + d[q] / d[3] * f), l = Math.hypot(...v); p.ax = v.map(c => c / l); p.w = l * .997; } }); // land jams the plates together
  // how far each spot is behind a front, on the upper plate only
  for (let h = 0; h < n && h < qd.length; h++) { const i = qd[h], d = dist[i]; if (d > 1500) continue; for (let q = 0; q < 8; q++) { const j = NB[i * 8 + q]; if (own[j] !== own[i] && kind[i] !== 3) continue; const e = d + Math.acos(Math.min(1, X[i] * X[j] + Y[i] * Y[j] + Z[i] * Z[j])) * EARTH; if (e < dist[j] - 1) { const fresh = dist[j] > 1e8; dist[j] = e; kind[j] = kind[i]; src[j] = src[i]; if (n < qd.length) qd[n++] = j; } } }
  up.fill(0); const bump = (d, m, a, b) => d < m ? Math.exp(-(((d - m) / a) ** 2)) : Math.exp(-(((d - m) / b) ** 2));
  for (let i = 0; i < N; i++) if (dist[i] < 1500) {
    const s = Math.min(2, src[i] / 60), wob = 1 + .45 * n3(X[i] * 5 + 50, Y[i] * 5, Z[i] * 5), d = dist[i] / wob;
    up[i] = kind[i] === 1 ? .115 * s * bump(d, 230, 110, 260) : kind[i] === 2 ? .20 * s * bump(d, 190, 60, 80) * Math.max(0, .35 + 1.5 * n3(X[i] * 14, Y[i] * 14 + 80, Z[i] * 14)) : .15 * s * bump(d, 120, 160, 430);
  }
  // write it into the crust, let old mountains wear down, let the sea floor cool and sink
  for (const p of plates) {
    const R = p.R, hot = spots.map(s => [R[0] * s[0] + R[3] * s[1] + R[6] * s[2], R[1] * s[0] + R[4] * s[1] + R[7] * s[2], R[2] * s[0] + R[5] * s[1] + R[8] * s[2], s[3]]);
    for (let j = 0; j < N; j++) if (p.on[j]) {
      const x = X[j], y = Y[j], z = Z[j], i = G.idx(R[0] * x + R[1] * y + R[2] * z, R[3] * x + R[4] * y + R[5] * z, R[6] * x + R[7] * y + R[8] * z), u = up[i] * DT;
      if (u > .002) { p.e[j] += u * Math.max(0, 1 - Math.max(0, p.e[j]) / 6.5); if (dist[i] < 1400) { if (up[i] > .02) p.oro[j] = t; const w = p.df[j] < 0 ? 1 : .15; p.df[j] = p.df[j] < 0 ? dist[i] : p.df[j] * (1 - w) + dist[i] * w; } }
      for (const h of hot) { const d = x * h[0] + y * h[1] + z * h[2], puff = n3(t * .16 + h[3] * 90, h[3] * 50, 3) * 2.2; if (puff > 0 && d > .99972 + .0002 * n3(x * 30, y * 30, z * 30)) p.e[j] += (p.cont[j] ? .04 : 1.1) * puff * h[3] * DT * Math.max(0, Math.min(1, 1 - p.e[j] / 3.5)); }
      if (p.cont[j]) { if (p.e[j] > .4) p.e[j] -= (p.e[j] - .4) * DT / (t - p.oro[j] < 4 ? 95 : 70); else p.e[j] += (.25 - p.e[j]) * DT / 160; }
      else { const f = -(2.6 + .34 * Math.sqrt(Math.max(0, t - p.born[j]))); p.e[j] += (Math.max(-5.9, f) - p.e[j]) * DT / (p.e[j] > -1 ? 30 : 14); if (p.e[j] > .15) { p.cont[j] = 1; p.oro[j] = t; } }
    }
  }
  last = t;
}
// put it down on one map
const F = {}; for (const k of ["e", "cont", "age", "oro", "df", "dist", "src", "kind", "own", "div", "vx", "vy", "vz"]) F[k] = new Float32Array(N);
const fin = new Int16Array(N).fill(-1);
plates.forEach((p, k) => { const R = p.R; for (let i = 0; i < N; i++) { const x = X[i], y = Y[i], z = Z[i], j = G.idx(R[0] * x + R[3] * y + R[6] * z, R[1] * x + R[4] * y + R[7] * z, R[2] * x + R[5] * y + R[8] * z); if (!p.on[j] || fin[i] >= 0 && F.e[i] > p.e[j]) continue; fin[i] = k; F.e[i] = p.e[j]; F.cont[i] = p.cont[j]; F.age[i] = last - p.born[j]; F.oro[i] = last - p.oro[j]; F.df[i] = p.df[j]; } });
for (let pass = 0; pass < 6; pass++) for (let i = 0; i < N; i++) if (fin[i] < 0) for (let q = 0; q < 8; q++) { const j = NB[i * 8 + q]; if (fin[j] >= 0) { fin[i] = fin[j]; for (const k of ["e", "cont", "age", "oro", "df"]) F[k][i] = F[k][j]; break; } }
for (let i = 0; i < N; i++) { F.own[i] = fin[i]; F.dist[i] = Math.min(dist[i], 3000); F.src[i] = src[i]; F.kind[i] = dist[i] < 1500 ? kind[i] : 0; const p = plates[Math.max(0, fin[i])], w = p.w * EARTH, a = p.ax; F.vx[i] = w * (a[1] * Z[i] - a[2] * Y[i]); F.vy[i] = w * (a[2] * X[i] - a[0] * Z[i]); F.vz[i] = w * (a[0] * Y[i] - a[1] * X[i]); }
for (let i = 0; i < N; i++) for (let q = 0; q < 8; q++) { const j = NB[i * 8 + q]; if (fin[j] === fin[i]) continue; const dx = X[j] - X[i], dy = Y[j] - Y[i], dz = Z[j] - Z[i], l = Math.hypot(dx, dy, dz); F.div[i] = ((F.vx[j] - F.vx[i]) * dx + (F.vy[j] - F.vy[i]) * dy + (F.vz[j] - F.vz[i]) * dz) / l || .01; break; } // + parting, - closing
let landN = 0, hi = 0; for (let i = 0; i < N; i++) { if (F.e[i] > 0) landN++; hi = Math.max(hi, F.e[i]); }
fs.writeFileSync(out + ".json", JSON.stringify({ seed, n: G.n, keys: Object.keys(F), plates: new Set(fin).size, land: landN / N, high: hi }));
fs.writeFileSync(out + ".bin", Buffer.concat(Object.values(F).map(a => Buffer.from(a.buffer))));
console.log("seed", seed, "land", (landN / N).toFixed(3), "high", hi.toFixed(2), "km, plates", new Set(fin).size);
