// A ball covered by six square faces of n x n cells. Finding the cell under any direction is plain arithmetic.
"use strict";
const T = Math.PI / 4;
// face axes: [forward, right, up], in the order WebGL wants its cube maps (+x -x +y -y +z -z)
function dirOf(f, a, b) { // a,b in -1..1 on the face, already un-warped
  switch (f) {
    case 0: return [1, -b, -a]; case 1: return [-1, -b, a]; case 2: return [a, 1, b];
    case 3: return [a, -1, -b]; case 4: return [a, -b, 1]; default: return [-a, -b, -1];
  }
}
class Grid {
  constructor(n) {
    this.n = n; this.N = 6 * n * n; const N = this.N;
    this.x = new Float32Array(N); this.y = new Float32Array(N); this.z = new Float32Array(N);
    for (let f = 0, i = 0; f < 6; f++) for (let r = 0; r < n; r++) for (let c = 0; c < n; c++, i++) {
      const d = this.at(f, (c + .5) / n * 2 - 1, (r + .5) / n * 2 - 1);
      this.x[i] = d[0]; this.y[i] = d[1]; this.z[i] = d[2];
    }
  }
  at(f, u, v) { const d = dirOf(f, Math.tan(u * T), Math.tan(v * T)), l = 1 / Math.hypot(d[0], d[1], d[2]); return [d[0] * l, d[1] * l, d[2] * l]; }
  // continuous place on the face: writes f,u,v (cell units, centres at whole numbers)
  find(x, y, z) {
    const n = this.n, ax = Math.abs(x), ay = Math.abs(y), az = Math.abs(z); let f, a, b;
    if (ax >= ay && ax >= az) { if (x > 0) { f = 0; a = -z / ax; b = -y / ax; } else { f = 1; a = z / ax; b = -y / ax; } }
    else if (ay >= az) { if (y > 0) { f = 2; a = x / ay; b = z / ay; } else { f = 3; a = x / ay; b = -z / ay; } }
    else if (z > 0) { f = 4; a = x / az; b = -y / az; } else { f = 5; a = -x / az; b = -y / az; }
    this.f = f; this.u = (Math.atan(a) / T + 1) * .5 * n - .5; this.v = (Math.atan(b) / T + 1) * .5 * n - .5;
  }
  idx(x, y, z) {
    this.find(x, y, z); const n = this.n; let c = Math.round(this.u), r = Math.round(this.v);
    c = c < 0 ? 0 : c >= n ? n - 1 : c; r = r < 0 ? 0 : r >= n ? n - 1 : r;
    return (this.f * n + r) * n + c;
  }
  // smooth reading between cells (across a face edge it holds the edge cell, which is under half a cell out)
  read(A, x, y, z) {
    this.find(x, y, z); const n = this.n, u = Math.min(n - 1, Math.max(0, this.u)), v = Math.min(n - 1, Math.max(0, this.v));
    const c = Math.min(n - 2, u | 0), r = Math.min(n - 2, v | 0), s = u - c, t = v - r, i = (this.f * n + r) * n + c;
    return (A[i] * (1 - s) + A[i + 1] * s) * (1 - t) + (A[i + n] * (1 - s) + A[i + n + 1] * s) * t;
  }
  neighbours() { // eight each, going round
    const { n, N } = this, out = new Int32Array(N * 8), D = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];
    for (let f = 0, i = 0; f < 6; f++) for (let r = 0; r < n; r++) for (let c = 0; c < n; c++, i++) for (let k = 0; k < 8; k++) {
      const cc = c + D[k][0], rr = r + D[k][1];
      if (cc >= 0 && rr >= 0 && cc < n && rr < n) out[i * 8 + k] = (f * n + rr) * n + cc;
      else { const d = this.at(f, (cc + .5) / n * 2 - 1, (rr + .5) / n * 2 - 1); out[i * 8 + k] = this.idx(d[0], d[1], d[2]); }
    }
    return out;
  }
}
function rng(seed) { let s = seed >>> 0; return () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
function noise(seed) { // smooth 3D gradient noise, about -1..1
  const r = rng(seed), P = new Uint8Array(512), p = [...Array(256).keys()];
  for (let i = 255; i > 0; i--) { const j = r() * (i + 1) | 0;[p[i], p[j]] = [p[j], p[i]]; }
  for (let i = 0; i < 512; i++) P[i] = p[i & 255];
  const g = (h, x, y, z) => { h &= 15; const u = h < 8 ? x : y, v = h < 4 ? y : h === 12 || h === 14 ? x : z; return ((h & 1) ? -u : u) + ((h & 2) ? -v : v); };
  const n3 = (x, y, z) => {
    const X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z); x -= X; y -= Y; z -= Z;
    const u = x * x * x * (x * (x * 6 - 15) + 10), v = y * y * y * (y * (y * 6 - 15) + 10), w = z * z * z * (z * (z * 6 - 15) + 10), a = X & 255, b = Y & 255, c = Z & 255;
    const A = P[a] + b, B = P[a + 1] + b, aa = P[A] + c, ab = P[A + 1] + c, ba = P[B] + c, bb = P[B + 1] + c, L = (s, t, k) => s + (t - s) * k;
    return L(L(L(g(P[aa], x, y, z), g(P[ba], x - 1, y, z), u), L(g(P[ab], x, y - 1, z), g(P[bb], x - 1, y - 1, z), u), v),
      L(L(g(P[aa + 1], x, y, z - 1), g(P[ba + 1], x - 1, y, z - 1), u), L(g(P[ab + 1], x, y - 1, z - 1), g(P[bb + 1], x - 1, y - 1, z - 1), u), v), w);
  };
  const fbm = (x, y, z, o, gain = .5) => { let s = 0, a = 1, t = 0; for (let i = 0; i < o; i++) { s += a * n3(x, y, z); t += a; a *= gain; const q = x; x = y * 2.03 + 11.3; y = z * 2.03 + 5.7; z = q * 2.03 + 3.1; } return s / t; };
  return { n3, fbm };
}
module.exports = { Grid, rng, noise };
