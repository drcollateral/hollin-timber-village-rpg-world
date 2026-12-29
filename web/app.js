const $ = s => document.querySelector(s), story = $("#story"), say = $("#say");
let ws, state = null, live = null, busy = false, tab = "people", scale = "village", almanac = "", tries = 0, table = null;

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const near = () => story.scrollHeight - story.scrollTop - story.clientHeight < 160;
function put(node) { const n = near(); story.append(node); if (n) story.scrollTop = story.scrollHeight; return node; }
function voice(name, text = "") { const d = el("div", "voice"); d.append(el("b", "", name), el("span", "", text.replaceAll("*", ""))); return d; }

function drawLog(rows) {
  story.replaceChildren();
  for (const r of rows) put(r.kind === "voice_seen" ? voice(r.speaker, r.text) : el("div", { you: "you", roll: "roll", act: "deed" }[r.kind] || "narration", r.text));
  if (!rows.length && !state?.dead) put(el("div", "empty", "It is early. You are in the loft over the woodshop, and the village is getting up. Type what you do, in your own words: go down the ladder, say good morning to Odrun, look out of the window."));
  story.scrollTop = story.scrollHeight;
}
function ended(d) { // the life just finished, and the way into the next
  story.querySelector(".life")?.remove();
  const n = put(el("div", "life")), b = el("button", "", "Somebody new"), fill = (s, rows) => $(s).replaceChildren(...rows.map(([v, t]) => { const o = el("option", "", t); o.value = v; return o; }));
  n.append(el("h2", "", d.life.name), el("p", "", d.life.account), el("small", "", d.life.stats.join(". ") + "."), b);
  $("#lost").textContent = d.life.name; fill("#where2", d.starts.map(s => [s.id, s.name])); $("#where2").onchange = () => fill("#trade2", [["any", "pick for me"], ...d.starts.find(s => s.id === $("#where2").value).trades.map(t => [t, t])]); $("#where2").onchange();
  b.onclick = () => $("#again").showModal(); n.scrollIntoView({ block: "start" });
}
function setBusy(b, why) {
  busy = b; $("#go").disabled = b;
  document.querySelectorAll(".waiting").forEach(e => e.remove());
  if (b) put(el("div", "aside waiting wait", why || ""));
}

const on = {
  hello(m) { almanac = m.almanac; table = m.table; drawLog(m.log); draw(m.state); if (m.trouble) put(el("div", "notice", "Before you can play: " + m.trouble)); setBusy(m.busy); if (!m.state.begun) $("#start").showModal(); else askLook(); if (m.state.dead?.life) ended(m.state.dead); },
  epitaph_start(m) { quiet(); const d = put(el("div", "life")); d.append(el("h2", "", m.name)); live = el("p", "wait"); d.append(live); },
  fresh(m) { drawLog(m.log); lookNext = true; },
  look_no(m) { $("#lookno").textContent = m.text; $("#lookno").hidden = false; if (!$("#look").open) $("#look").showModal(); },
  begin_turn(m) { story.querySelector(".empty")?.remove(); put(el("div", "you", m.text)); setBusy(true); story.scrollTop = story.scrollHeight; },
  narration_start() { quiet(); live = put(el("div", "narration wait")); },
  voice_start(m) { quiet(); const v = put(voice(m.name)); live = v.lastChild; live.classList.add("wait"); },
  delta(m) { if (!live) return; const n = near(); live.textContent += m.text.replaceAll("*", ""); if (n) story.scrollTop = story.scrollHeight; },
  replace(m) { if (live) live.textContent = m.text.replaceAll("*", ""); },
  end() { live?.classList.remove("wait"); live = null; if (busy) setBusy(true); },
  deed(m) { quiet(); put(el("div", "deed", m.text)); setBusy(true); },
  roll(m) { quiet(); put(el("div", "roll", m.text)); setBusy(true); },
  aside(m) { quiet(); put(el("div", "aside", m.text)); setBusy(true); },
  busy(m) { setBusy(true, m.text + " "); },
  notice(m) { put(el("div", "notice", m.text)); },
  open() { setBusy(false); if (state.dead?.life) return ended(state.dead); say.focus(); },
  unsaid() { setBusy(false); },
  void(m) { const typed = [...story.querySelectorAll(".you")].pop()?.textContent; live = null; drawLog(m.log); put(el("div", "notice", m.text)); setBusy(false); if (state.dead?.life) return ended(state.dead); if (typed && !say.value) say.value = typed; },
  state(m) { almanac = m.almanac || almanac; draw(m.state); if (lookNext && m.state.begun) { lookNext = false; askLook(); } },
  table(m) { table = m; if (state) draw(state); },
};
let lookNext = false;
const askLook = () => { if (!state.me.look && !state.dead && !$("#look").open) { $("#lookno").hidden = true; $("#look").showModal(); } };
const quiet = () => document.querySelectorAll(".waiting").forEach(e => e.remove());

function list(title, rows) {
  if (!rows.length) return [];
  const ul = el("ul");
  for (const [a, b, pct] of rows) { const li = el("li", "", a); if (b) { li.append(" "); li.append(el("span", "", b)); } if (pct != null) { const o = el("div", "bar"), i = el("i"); i.style.width = pct + "%"; o.append(i); li.append(o); } ul.append(li); }
  return [el("h3", "", title), ul];
}
const lookButton = () => { const b = el("button", "", "Say how you look"); b.onclick = askLook; return b; };
const span = m => m < 60 ? `${m} min` : `${(m / 60).toFixed(1).replace(".0", "")} h`;
function draw(s) {
  state = s;
  $("#place").textContent = s.place.name; $("#when").textContent = s.when + (s.rest_day ? ", rest day" : ""); $("#weather").textContent = `${s.weather}. ${s.light[0].toUpperCase() + s.light.slice(1)}.`;
  $("#scene").replaceChildren(
    ...list("With you", s.present.map(p => [p.name, p.doing])),
    ...list("In hand", s.hands.map(h => [h.name, h.where])),
    ...list("Working on", s.work.map(w => [w.name, `about ${w.left} h left`, w.done])),
    ...list("On you", [...s.belt.map(x => [x, "belt"]), ...s.back.map(x => [x, "back"]), ...s.bag.map(x => [x, "bag"]), ...s.worn.map(x => [x, "worn"])]),
    ...list("Purse", [[s.me.coin], ...(s.me.owed ? [[s.me.owed, "owed by the shop"]] : [])]),
    ...list("You are", s.me.body.map(b => [b])),
    ...(s.me.look ? list("You look", [[s.me.look.text, `about ${s.me.look.age}`], [s.me.look.today.join(", ")]]) : [...list("You look", [[s.me.today.join(", ")]]), ...(s.begun && !s.dead ? [lookButton()] : [])]),
    ...list("Skills", s.skills.filter(k => k.used).map(k => [(k.under ? "\u2003" : "") + k.name[0].toUpperCase() + k.name.slice(1), `${k.level}, ${k.word}`, k.done])),
    ...list("Not tried yet", s.skills.some(k => !k.used) ? [[s.skills.filter(k => !k.used).map(k => k.name).join(", ")]] : []),
    ...list("Things here", s.here.map(x => [x])),
    ...list("Ways out", s.ways.map(w => [w.name, span(w.minutes)])),
    ...list("Asked of Claude", s.calls ? [[`${s.calls} replies`, "on your plan"]] : []),
    ...list("Round Table", table ? [[table.text, `${table.written} written so far`]] : []));
  if ($("#journal").open) drawJournal(); if ($("#map").open) drawMap();
}
function drawJournal() {
  const bar = $("#journal .tabs"), body = $("#journal .body");
  bar.replaceChildren(...state.journal.map(t => { const b = el("button", "", t.name); b.role = "tab"; b.ariaSelected = t.id === tab; b.onclick = () => { tab = t.id; drawJournal(); body.scrollTop = 0; }; return b; }));
  const rows = state.journal.find(t => t.id === tab).entries;
  body.replaceChildren(...(rows.length ? rows.map(e => { const d = el("div", "entry"); d.append(el("b", "", e.title)); if (e.sub) d.append(el("span", "", e.sub)); if (e.body) d.append(el("p", "", e.body)); if (e.notes.length) { const u = el("ul"); e.notes.forEach(n => u.append(el("li", "", n))); d.append(u); } return d; }) : [el("p", "empty", "Nothing written here yet.")]));
}
function drawMap() {
  document.querySelectorAll("#map [data-scale]").forEach(b => b.ariaSelected = b.dataset.scale === scale);
  const v = scale === "village", pts = state.map.places.filter(p => v ? p.kind === "village" && p.vx != null : true).map(p => ({ ...p, X: v ? p.vx : p.x, Y: v ? p.vy : p.y }));
  const shown = v ? pts : pts.filter(p => p.kind !== "village" || p.name === "the yard").map(p => p.name === "the yard" ? { ...p, name: "Hollin", here: p.here || state.map.places.some(q => q.here && q.kind === "village") } : p);
  const xs = shown.map(p => p.X), ys = shown.map(p => p.Y), pad = v ? 25 : 1.5, x0 = Math.min(...xs) - pad, x1 = Math.max(...xs) + pad, y0 = Math.min(...ys) - pad, y1 = Math.max(...ys) + pad;
  const W = 800, k = (W - 60) / Math.max(x1 - x0, (y1 - y0) * 1.35), H = Math.max(260, (y1 - y0) * k + 40), ox = (W - (x1 - x0) * k) / 2, px = p => ox + (p.X - x0) * k, py = p => 20 + (y1 - p.Y) * k;
  const ns = "http://www.w3.org/2000/svg", mk = (t, a) => { const e = document.createElementNS(ns, t); for (const i in a) e.setAttribute(i, a[i]); return e; }, svg = mk("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img", "aria-label": "Map of places you know" });
  const by = Object.fromEntries(shown.map(p => [p.n, p])), hub = shown.find(p => p.name === "Hollin");
  const all = Object.fromEntries(state.map.places.map(p => [p.n, p])), at = n => by[n] || (!v && all[n]?.kind === "village" ? hub : null);
  for (const [a, b] of state.map.links) { const p = at(a), q = at(b); if (p && q && p !== q) svg.append(mk("line", { x1: px(p), y1: py(p), x2: px(q), y2: py(q) })); }
  const boxes = shown.map(p => [px(p) - 5, py(p) - 5, px(p) + 5, py(p) + 5]);
  for (const p of [...shown].sort((a, b) => b.here - a.here)) {
    const X = px(p), Y = py(p), g = mk("g", {}), c = mk("circle", { cx: X, cy: Y, r: p.here ? 6 : 4 }); if (p.here) c.setAttribute("class", "here");
    const t = mk("title", {}); t.textContent = p.name; g.append(c);
    const w = p.name.length * 5.9;
    for (const [dx, dy, anchor] of [[9, 4, "start"], [-9, 4, "end"], [0, -10, "middle"], [0, 18, "middle"], [9, 16, "start"], [-9, 16, "end"], [9, -9, "start"], [-9, -9, "end"]]) {
      const l = X + dx - (anchor === "end" ? w : anchor === "middle" ? w / 2 : 0), b = [l, Y + dy - 10, l + w, Y + dy + 3];
      if (b[0] < 0 || b[2] > W || b[1] < 0 || b[3] > H || boxes.some(o => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1])) continue;
      boxes.push(b); const s = mk("text", { x: X + dx, y: Y + dy, "text-anchor": anchor }); s.textContent = p.name; g.append(s); break;
    }
    g.append(t); svg.append(g);
  }
  $("#map .body").replaceChildren(svg);
}
function md(src) { // just enough Markdown for the almanac, built as nodes, never as HTML
  const out = document.createDocumentFragment(); let ul, tb;
  const inline = (n, s) => { s.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/).forEach(x => n.append(x.startsWith("**") ? el("strong", "", x.slice(2, -2)) : x.startsWith("*") && x.length > 2 ? el("em", "", x.slice(1, -1)) : x)); return n; };
  for (const l of src.split("\n")) {
    if (!l.startsWith("- ")) ul = null; if (!l.startsWith("|")) tb = null;
    if (/^#{1,2} /.test(l)) out.append(inline(el(l.startsWith("##") ? "h2" : "h1"), l.replace(/^#+ /, "")));
    else if (l.startsWith("- ")) { if (!ul) out.append(ul = el("ul")); ul.append(inline(el("li"), l.slice(2))); }
    else if (l.startsWith("|")) { if (/^[|\s-]+$/.test(l)) continue; if (!tb) { const s = el("div", "scroll"); s.append(tb = el("table")); out.append(s); } const r = el("tr"); l.slice(1, -1).split("|").forEach(c => r.append(inline(el("td"), c.trim()))); tb.append(r); }
    else if (l.trim()) out.append(inline(el("p"), l));
  }
  return out;
}

document.querySelectorAll("[data-open]").forEach(b => b.onclick = e => {
  const id = b.dataset.open; if (id === "scene") { e.stopPropagation(); return $("#scene").classList.toggle("open"); }
  if (!state) return; $("#" + id).showModal(); if (id === "journal") drawJournal(); if (id === "map") drawMap(); if (id === "almanac") $("#almanac .body").replaceChildren(md(almanac));
});
document.querySelectorAll("[data-close]").forEach(b => b.onclick = () => b.closest("dialog").close());
document.querySelectorAll("[data-scale]").forEach(b => b.onclick = () => { scale = b.dataset.scale; drawMap(); });
document.addEventListener("click", e => { if (!e.target.closest("#scene")) $("#scene").classList.remove("open"); });
$("#start").addEventListener("cancel", e => e.preventDefault());
$("#start form").onsubmit = () => { ws.send(JSON.stringify({ type: "begin", name: $("#name").value, pronouns: $("#pron").value })); lookNext = true; say.focus(); };
$("#look form").onsubmit = () => ws.send(JSON.stringify({ type: "look", age: $("#age").value, text: $("#looktext").value }));
$("#again form").onsubmit = () => { busy = true; ws.send(JSON.stringify({ type: "new_life", name: $("#name2").value, pronouns: $("#pron2").value, trade: $("#trade2").value, where: $("#where2").value })); };
const grow = () => { say.style.height = "auto"; say.style.height = say.scrollHeight + 2 + "px"; };
say.oninput = grow;
say.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#bar").requestSubmit(); } };
$("#bar").onsubmit = e => { e.preventDefault(); const t = say.value.trim(); if (!t || busy || ws.readyState !== 1) return; ws.send(JSON.stringify({ type: "act", text: t })); say.value = ""; grow(); busy = true; };

function connect() {
  ws = new WebSocket(`ws://${location.host}/ws`);
  ws.onopen = () => { tries = 0; };
  ws.onmessage = e => { const m = JSON.parse(e.data); on[m.type]?.(m); };
  ws.onclose = () => { if (tries++ === 0) put(el("div", "notice", "Lost the game server. Start it again with python play.py; this page will reconnect.")); setTimeout(connect, Math.min(1000 * tries, 5000)); };
}
connect();
