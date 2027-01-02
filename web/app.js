"use strict";
/* One page, hash routes, no build step: it runs from a folder as well as from a server. */
const ART = window.ART || {}, ALL = window.CHARACTERS;
const UNI = { __proto__: null, marvel: "Marvel", dc: "DC", anime: "Anime", manhwa: "Manhwa" };
const SIDE = { h: "Hero", v: "Villain", n: "In between" };
const STAT = ["Intelligence", "Strength", "Speed", "Durability", "Power", "Combat"];
const by = new Map(ALL.map(c => [c.id, c])), orig = new Map(ALL.filter(c => c.orig).map(c => [c.orig, c]));
const span = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => a + i);

/* The line-ups and matchups of the original desktop app. */
const TEAMS = {
  __proto__: null,
  "justice-league": ["Justice League", "dc", span(1001, 1007)], "legion-of-doom": ["Legion of Doom", "dc", span(2001, 2007)],
  "teen-titans": ["Teen Titans", "dc", span(1008, 1015)], "fearsome-five": ["Fearsome Five", "dc", span(2008, 2012)],
  "suicide-squad": ["Suicide Squad", "dc", span(1016, 1021)],
  "avengers": ["Avengers", "marvel", span(1022, 1027)], "black-order": ["Black Order", "marvel", span(2013, 2018)],
  "defenders": ["Defenders", "marvel", span(1028, 1032)], "carnage-family": ["Carnage Family", "marvel", span(2019, 2023)],
  "the-pillars": ["The Pillars", "anime", span(1033, 1041)], "upper-moon": ["Upper Moon", "anime", span(2024, 2029)],
  "gotei-13": ["Gotei 13", "anime", span(1042, 1054)], "espada": ["Espada", "anime", span(2030, 2039)],
  "yonko": ["Yonko", "anime", span(1055, 1059)], "navy-admirals": ["Navy Admirals", "anime", span(2040, 2044)],
  "fug-slayers": ["FUG Slayers", "manhwa", span(1060, 1066)], "jahads-army": ["Jahad's Army", "manhwa", span(2045, 2051)],
};
for (const [id, t] of Object.entries(TEAMS)) TEAMS[id] = { id, name: t[0], u: t[1], cast: t[2].map(n => orig.get(n)) };
const CLASHES = [["justice-league", "legion-of-doom"], ["teen-titans", "fearsome-five"], ["avengers", "black-order"], ["defenders", "carnage-family"], ["the-pillars", "upper-moon"], ["gotei-13", "espada"], ["yonko", "navy-admirals"], ["fug-slayers", "jahads-army"]];
const DUELS = [[1001, 2001], [1008, 2008], [1016, 1001], [1022, 2013], [1028, 2019], [1033, 2024], [1049, 2030], [1056, 2041]].map(p => p.map(n => orig.get(n).id));
const CROSS = [["goku", "superman"], ["sung-jinwoo", "batman"], ["saitama", "hulk"], ["monkey-d-luffy", "spider-man"], ["satoru-gojo", "doctor-strange"], ["jue-viole-grace", "ichigo-kurosaki"]];

const main = document.getElementById("main"), status = document.getElementById("status");
const esc = s => String(s).replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[m]);
const fold = s => s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const I = {
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>', swap: '<path d="M8 3 4 7l4 4M4 7h16M16 21l4-4-4-4M20 17H4"/>',
  dice: '<rect width="12" height="12" x="2" y="10" rx="2"/><path d="m17.92 14 3.5-3.5a2.24 2.24 0 0 0 0-3l-5-4.92a2.24 2.24 0 0 0-3 0L10 6M6 18h.01M10 14h.01M15 6h.01M18 9h.01"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M6.3 17.7l-1.4 1.4M19.1 4.9l-1.4 1.4"/>', moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
};
const icon = n => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${I[n]}</svg>`;
const sub = c => c.series || (c.real && fold(c.real) !== fold(c.name) && !c.name.includes(c.real) ? c.real : UNI[c.u]);
for (const c of ALL) { c.f = fold(c.name); c.hay = " " + [c.name, c.real, c.series, ...(c.aka || [])].filter(Boolean).map(fold).join(" ") }

/* Pictures you add yourself live in this browser only. */
const own = new Map();
const store = new Promise(done => {
  try { const r = indexedDB.open("portal", 1); r.onupgradeneeded = () => r.result.createObjectStore("art"); r.onsuccess = () => done(r.result); r.onerror = () => done(null) } catch (e) { done(null) }
});
const loaded = store.then(db => db && new Promise(done => {
  const q = db.transaction("art").objectStore("art").openCursor();
  q.onsuccess = () => { const c = q.result; if (!c) return done(); own.set(c.key, URL.createObjectURL(c.value)); c.continue() }; q.onerror = () => done();
}));
async function keep(id, file) {
  const bmp = await createImageBitmap(file), k = Math.min(1, 960 / Math.max(bmp.width, bmp.height)), cv = document.createElement("canvas");
  cv.width = bmp.width * k; cv.height = bmp.height * k; cv.getContext("2d").drawImage(bmp, 0, 0, cv.width, cv.height);
  const blob = await new Promise(r => cv.toBlob(r, "image/webp", .86)), db = await store;
  if (db) await new Promise((ok, no) => { const t = db.transaction("art", "readwrite"); t.objectStore("art").put(blob, id); t.oncomplete = ok; t.onerror = no });
  own.set(id, URL.createObjectURL(blob));
}
async function forget(id) { const db = await store; if (db) db.transaction("art", "readwrite").objectStore("art").delete(id); own.delete(id) }

const has = c => own.has(c.id) || ART[c.id];
const letters = (s, gap = /[\s-]+/) => `<b style="--n:${Math.max(4, ...s.split(gap).map(w => w.length))}">${esc(s)}</b>`;
/* --r is width over height and --ih the real height, so a panel can fit the whole picture and never blow up a small one. */
const shape = c => { const a = !own.has(c.id) && ART[c.id]; return a ? `--r:${(a.w / a.h).toFixed(3)};--ih:${a.h}` : "--r:.75" };
function pic(c, big, alt = "", eager) {
  const a = ART[c.id], mine = own.get(c.id);
  if (!a && !mine) return `<span class="pic none ${c.u}"${alt ? ` role="img" aria-label="${esc(alt)}, no picture"` : ' aria-hidden="true"'}>${letters(c.name.replace(/ \(.*\)$/, ""))}</span>`;
  const src = mine || `private/art/${c.id}${big ? "" : ".s"}.webp`;
  return `<span class="pic ${c.u}${a && a.cut && !mine ? " cut" : ""}"${big ? ` style="${shape(c)}"` : ""}><img src="${src}" alt="${esc(alt)}"${eager ? "" : ' loading="lazy"'} decoding="async"></span>`;
}
const strips = (list, big) => list.map(c => `<span class="strip">${pic(c, big, "", true)}</span>`).join("");
const faces = (ids, n) => ids.map(i => by.get(i)).slice(0, n);
const tile = c => `<li><a class="tile" href="#/c/${c.id}">${pic(c)}<strong>${esc(c.name)}</strong><span class="sub">${esc(sub(c))}</span></a></li>`;
const pips = (n, u) => `<span class="pips ${u}" role="img" aria-label="Tier ${n} of 7">${span(1, 7).map(i => `<i${i <= n ? ' class="on"' : ""}></i>`).join("")}</span>`;
const bout = (href, a, b, title, line) => `<a class="bout${a.length + b.length > 2 ? " four" : ""}" href="${href}"><div>${strips([...a, ...b])}</div><h3>${esc(title)}</h3><p>${esc(line)}</p></a>`;
const duel = ([a, b]) => { const x = by.get(a), y = by.get(b), d = compare(x, y); return bout(`#/versus/${a}/${b}`, [x], [y], `${x.name} vs ${y.name}`, verdict(x, y, d)) };
const clash = ([a, b]) => { const x = side(TEAMS[a]), y = side(TEAMS[b]); return bout(`#/clash/${a}/${b}`, lineup(x.cast, 2), lineup(y.cast, 2), `${x.name} vs ${y.name}`, verdict(x, y, compare(x, y))) };
const lineup = (cast, n) => [...cast].sort((a, b) => !!has(b) - !!has(a)).slice(0, n);

/* A team scores the average of its members. */
function side(t) { const v = STAT.map((_, i) => Math.round(t.cast.reduce((s, c) => s + c.v[i], 0) / t.cast.length)); return { ...t, v, tier: Math.round(t.cast.reduce((s, c) => s + c.tier, 0) / t.cast.length) } }
function compare(a, b) { const A = [...a.v, a.tier], B = [...b.v, b.tier]; return { a: A.filter((x, i) => x > B[i]).length, b: A.filter((x, i) => x < B[i]).length } }
function verdict(a, b, d) { return d.a === d.b ? `Level, ${d.a} stats each` : d.a > d.b ? `${a.name} leads in ${d.a} of 7` : `${b.name} leads in ${d.b} of 7` }

function search(q, list = ALL) {
  const words = fold(q).split(" ").filter(Boolean); if (!words.length) return list;
  const full = words.join(" ");
  return list.filter(c => words.every(w => c.hay.includes(" " + w) || (w.length > 2 && c.hay.includes(w))))
    .map(c => [c.f === full ? 0 : c.f.startsWith(full) ? 1 : (" " + c.f).includes(" " + full) ? 2 : 3, c]).sort((a, b) => a[0] - b[0] || b[1].tier - a[1].tier || a[1].f.localeCompare(b[1].f)).map(x => x[1]);
}

let uid = 0;
function combo(host, label, value, choose, clear) {
  const id = "q" + ++uid;
  host.innerHTML = `<div class="combo">${icon("search")}<input id="${id}" type="text" role="combobox" aria-expanded="false" aria-controls="${id}l" aria-autocomplete="list" autocomplete="off" spellcheck="false" aria-label="${esc(label)}" placeholder="${esc(label)}" value="${esc(value)}"><ul id="${id}l" role="listbox" aria-label="Matches" hidden></ul></div>`;
  const input = host.querySelector("input"), list = host.querySelector("ul"); let hits = [], at = -1;
  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); at = -1 };
  const mark = n => { at = n; [...list.children].forEach((li, i) => li.setAttribute("aria-selected", i === n)); if (n >= 0) { input.setAttribute("aria-activedescendant", list.children[n].id); list.children[n].scrollIntoView({ block: "nearest" }) } };
  const take = c => { close(); input.value = clear ? "" : c.name; choose(c) };
  const draw = () => {
    if (!input.value.trim()) return close();
    hits = search(input.value).slice(0, 8);
    list.innerHTML = hits.length ? hits.map((c, i) => `<li role="option" id="${id}o${i}" aria-selected="false">${pic(c)}<div><strong>${esc(c.name)}</strong><span>${esc(sub(c))}</span></div></li>`).join("") : '<li class="none">Nobody by that name here</li>';
    list.hidden = false; input.setAttribute("aria-expanded", "true"); at = -1; if (hits.length) mark(0);
  };
  input.addEventListener("input", draw); input.addEventListener("focus", () => input.select()); input.addEventListener("blur", () => { close(); if (!clear) input.value = value });
  input.addEventListener("keydown", e => {
    if (e.key === "Escape") return close();
    if (list.hidden || !hits.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); mark((at + (e.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length) }
    if (e.key === "Enter") { e.preventDefault(); take(hits[Math.max(at, 0)]); if (clear) input.blur() }
  });
  list.addEventListener("mousedown", e => { e.preventDefault(); const li = e.target.closest("[role=option]"); if (li) { take(hits[[...list.children].indexOf(li)]); input.blur() } });
}

function surprise() {
  const pool = ALL.filter(c => c.tier > 1 && (has(c) || !Object.keys(ART).length)), a = pool[Math.random() * pool.length | 0];
  const near = pool.filter(c => c !== a && Math.abs(c.tier - a.tier) <= 1 && c.u !== a.u), b = near[Math.random() * near.length | 0];
  location.hash = `#/versus/${a.id}/${b.id}`;
}

const pages = {
  home() {
    const count = u => ALL.filter(c => c.u === u).length, cell = (href, name, line, ids, big) => `<a class="cell" href="${href}"><span class="strips">${strips(faces(ids, 4), big)}</span><span class="cap"><span class="big">${name}</span><span>${line}</span></span></a>`;
    main.innerHTML = `<h1 class="sr">Comic Character Portal</h1>
      <section class="page" aria-label="Where to go">
        <div class="row top">${cell("#/versus/goku/superman", "Versus", "Put any two side by side", ["goku", "superman"], true)}${cell("#/marvel", "Marvel", `${count("marvel")} characters`, ["spider-man", "wolverine"], true)}</div>
        <div class="row low">${cell("#/dc", "DC", `${count("dc")} characters`, ["batman", "wonder-woman"])}${cell("#/anime", "Anime", `${count("anime")} characters`, ["monkey-d-luffy", "ichigo-kurosaki"])}${cell("#/manhwa", "Manhwa", `${count("manhwa")} characters`, ["sung-jinwoo", "khun-aguero-agnes"])}${cell("#/teams", "Teams", `${Object.keys(TEAMS).length} line-ups`, ["iron-man", "captain-america"])}</div>
      </section>
      <section class="wrap"><div class="head"><h2>Across universes</h2><button class="btn alt" type="button" data-surprise>${icon("dice")}Surprise me</button></div><div class="bouts">${CROSS.map(duel).join("")}</div></section>
      <section class="wrap" style="padding-top:0"><div class="head"><h2>Old rivals</h2></div><div class="bouts">${DUELS.map(duel).join("")}</div></section>`;
    return "";
  },
  universe(u, params) {
    const base = u === "all" ? ALL : ALL.filter(c => c.u === u), series = [...new Set(base.map(c => c.series).filter(Boolean))].sort();
    const s = { q: params.get("q") || "", series: params.get("series") || "", side: params.get("side") || "", sort: params.get("sort") || "tier" };
    const opt = (v, t, cur) => `<option value="${esc(v)}"${v === cur ? " selected" : ""}>${esc(t)}</option>`;
    main.innerHTML = `<div class="wrap"><h1>${UNI[u] || "Everyone"}</h1><p class="lede" id="count" role="status"></p>
      <form class="tools" role="search"><label class="grow">Name<input name="q" type="search" value="${esc(s.q)}" autocomplete="off" spellcheck="false"></label>
      ${series.length ? `<label>Series<select name="series">${opt("", "All series", s.series)}${series.map(x => opt(x, x, s.series)).join("")}</select></label>` : ""}
      <label>Side<select name="side">${opt("", "Everyone", s.side)}${Object.entries(SIDE).map(([k, v]) => opt(k, { h: "Heroes", v: "Villains", n: v }[k], s.side)).join("")}</select></label>
      <label>Sort by<select name="sort">${opt("tier", "Strongest first", s.sort)}${opt("name", "Name", s.sort)}${STAT.map((x, i) => opt(String(i), x, s.sort)).join("")}</select></label></form>
      <ul class="grid"></ul><div class="empty" hidden><h2>No one matches</h2><p class="lede">Try a shorter name, or clear the filters.</p><button class="btn" type="button">Clear filters</button></div></div>`;
    const form = main.querySelector("form"), grid = main.querySelector(".grid"), none = main.querySelector(".empty"), count = main.querySelector("#count");
    const total = c => c.v.reduce((a, b) => a + b, 0);
    const draw = first => {
      const f = Object.fromEntries(new FormData(form));
      let list = search(f.q, base).filter(c => (!f.series || c.series === f.series) && (!f.side || c.side === f.side));
      if (!f.q || f.sort !== "tier") list = [...list].sort(f.sort === "name" ? (a, b) => a.f.localeCompare(b.f) : f.sort === "tier" ? (a, b) => b.tier - a.tier || total(b) - total(a) : (a, b) => b.v[f.sort] - a.v[f.sort] || total(b) - total(a));
      grid.innerHTML = list.map(tile).join(""); none.hidden = !!list.length;
      count.textContent = list.length === base.length ? `${base.length} characters` : `${list.length} of ${base.length} characters`;
      if (!first) { const p = new URLSearchParams(Object.entries(f).filter(([k, v]) => v && !(k === "sort" && v === "tier"))); history.replaceState(null, "", `#/${u}${p.size ? "?" + p : ""}`); here = location.hash }
    };
    let wait; form.addEventListener("input", e => { clearTimeout(wait); wait = setTimeout(draw, e.target.name === "q" ? 110 : 0) }); form.addEventListener("submit", e => e.preventDefault());
    none.querySelector("button").onclick = () => { for (const el of form.elements) el.value = el.name === "sort" ? "tier" : ""; draw(); form.elements.q.focus() };
    draw(true); return UNI[u] || "Everyone";
  },
  c(id) {
    const c = by.get(id); if (!c) return pages.lost();
    const a = ART[id], mine = own.has(id), team = Object.values(TEAMS).filter(t => t.cast.includes(c));
    const gap = x => x.v.reduce((s, v, i) => s + Math.abs(v - c.v[i]), 0);
    const near = ALL.filter(x => x !== c && x.u !== c.u).sort((x, y) => gap(x) - gap(y)).slice(0, 6);
    const aka = (c.aka || []).filter(x => fold(x) !== c.f).join(", ");
    const facts = [["Real name", c.real && fold(c.real) !== c.f && c.real], ["Also called", aka], ["Series", c.series && c.series + (c.year ? `, since ${c.year}` : "")], ["Species", c.race], ["First appeared in", c.first], ["Height", c.height], ["Weight", c.weight], ["Work", c.job], ["Based in", c.base], ["Belongs to", c.group]].filter(x => x[1]);
    main.innerHTML = `<article class="who ${c.u}" style="${shape(c)}"><div style="position:relative">${pic(c, true, c.name, true)}
        <div class="add">${a && !mine ? "" : mine ? '<button class="btn" type="button" data-drop>Remove my picture</button>' : '<label class="btn">Add a picture<input class="sr" type="file" accept="image/*"></label>'}</div></div>
      <div class="in"><p class="from"><a href="#/${c.u}">${UNI[c.u]}</a>${c.series ? `<a href="#/${c.u}?series=${encodeURIComponent(c.series)}">${esc(c.series)}</a>` : ""}<span>${SIDE[c.side]}</span></p>
        <h1>${esc(c.name)}</h1>${c.known ? `<p class="known">${esc(c.known)}</p>` : ""}
        <ul class="stats">${STAT.map((s, i) => `<li><span>${s}</span><span class="meter"><i style="width:${c.v[i]}%"></i></span><span class="v">${c.v[i]}</span></li>`).join("")}<li><span>Tier</span>${pips(c.tier, c.u)}<span class="v">${c.tier}</span></li></ul>
        <p class="note">${c.src ? "Published scores" : "Our estimate, on the same scale"}. <a href="#/scores">How the scores work</a></p>
        <div class="btns"><a class="btn" href="#/versus/${c.id}">Pick an opponent</a>${team.map(t => `<a class="btn alt" href="#/team/${t.id}">${esc(t.name)}</a>`).join("")}</div></div></article>
      ${facts.length ? `<section class="wrap"><h2 style="margin-bottom:20px">On file</h2><dl class="facts">${facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl></section>` : ""}
      <section class="wrap"${facts.length ? ' style="padding-top:0"' : ""}><div class="head"><h2>Closest matches elsewhere</h2></div><div class="bouts">${near.map(x => duel([c.id, x.id])).join("")}</div>
      ${a && !mine ? `<p class="note" style="margin-top:30px">Picture from <a href="${esc(a.page)}" rel="noreferrer">${esc(a.by)}</a></p>` : ""}</section>`;
    const input = main.querySelector("input[type=file]"), again = () => { const y = scrollY; pages.c(id); scrollTo(0, y) };
    if (input) input.onchange = async () => { try { await keep(id, input.files[0]); again(); status.textContent = "Picture added" } catch (e) { status.textContent = "That file could not be read as a picture"; input.parentElement.firstChild.data = "Not a picture, try another" } };
    const drop = main.querySelector("[data-drop]"); if (drop) drop.onclick = async () => { await forget(id); again() };
    return c.name;
  },
  teams() {
    main.innerHTML = `<div class="wrap"><h1>Teams</h1><p class="lede">${CLASHES.length} rivalries. A team scores the average of its members.</p><div class="bouts" style="margin-top:30px">${CLASHES.map(clash).join("")}${(t => bout("#/team/suicide-squad", lineup(t.cast, 4), [], t.name, `${t.cast.length} members, no fixed rival`))(TEAMS["suicide-squad"])}</div></div>`;
    return "Teams";
  },
  team(id) {
    const t = TEAMS[id]; if (!t) return pages.lost();
    const pair = CLASHES.find(p => p.includes(id)), foe = pair && TEAMS[pair.find(x => x !== id)];
    main.innerHTML = `<div class="wrap ${t.u}"><p class="from"><a href="#/${t.u}">${UNI[t.u]}</a></p><div class="head"><h1>${esc(t.name)}</h1>${foe ? `<a class="btn" href="#/clash/${pair.join("/")}">${icon("swap")}Face ${esc(foe.name)}</a>` : ""}</div><ul class="grid">${t.cast.map(tile).join("")}</ul></div>`;
    return t.name;
  },
  versus(a, b) {
    const x = by.get(a), y = by.get(b), go = (p, q) => { location.hash = "#/versus/" + [p, q].map(c => c ? c.id : "-").join("/").replace(/\/-$/, "") };
    const keepShell = main.querySelector(".pick");
    if (!keepShell) main.innerHTML = '<div class="pick"><div><label>First</label><div></div></div><button class="icon" type="button" aria-label="Swap sides">' + icon("swap") + '</button><div><label>Second</label><div></div></div></div><div class="fight"></div>';
    const [l, r] = main.querySelectorAll(".pick > div > div");
    combo(l, "First character", x ? x.name : "", c => go(c, y)); combo(r, "Second character", y ? y.name : "", c => go(x, c));
    main.querySelectorAll(".pick label").forEach((el, i) => el.htmlFor = [l, r][i].querySelector("input").id);
    const swap = main.querySelector(".pick .icon"); swap.onclick = () => go(y, x); swap.disabled = !(x && y);
    const fight = main.querySelector(".fight");
    if (x && y) { show(fight, x, y, [x], [y], [x, y].filter(c => !c.src)); return `${x.name} vs ${y.name}` }
    const one = x || y;
    fight.innerHTML = `<div class="wrap"><h1>${one ? `Who faces ${esc(one.name)}?` : "Pick two characters"}</h1><p class="lede">Search by name, or start from one of these.</p><div class="btns" style="margin:20px 0 34px"><button class="btn alt" type="button" data-surprise>${icon("dice")}Surprise me</button></div>
      <div class="bouts">${one ? ALL.filter(c => c !== one && c.tier === one.tier && has(c)).sort((p, q) => Math.abs(p.v[5] - one.v[5]) - Math.abs(q.v[5] - one.v[5])).slice(0, 9).map(c => duel([one.id, c.id])).join("") : [...CROSS, ...DUELS].map(duel).join("")}</div></div>`;
    return "Versus";
  },
  clash(a, b) {
    if (!TEAMS[a] || !TEAMS[b]) return pages.lost();
    const x = side(TEAMS[a]), y = side(TEAMS[b]); main.innerHTML = '<div class="fight"></div>';
    show(main.firstChild, x, y, lineup(x.cast, 3), lineup(y.cast, 3), [...x.cast, ...y.cast].filter(c => !c.src), true);
    main.insertAdjacentHTML("beforeend", `<section class="wrap two" style="padding-top:0">${[x, y].map(t => `<div><h2><a href="#/team/${t.id}">${esc(t.name)}</a></h2><ul class="grid">${t.cast.map(tile).join("")}</ul></div>`).join("")}</section>`);
    return `${x.name} vs ${y.name}`;
  },
  scores() {
    const p = ALL.filter(c => c.src).length, seen = Object.values(ART).length;
    main.innerHTML = `<div class="wrap prose"><h1>How the scores work</h1><p class="lede">Everyone is on one scale from 0 to 100, so a swordsman from Bleach can stand next to a Green Lantern.</p>
      <h2>Published scores</h2><p>${p} characters, nearly all of Marvel and DC, use the numbers in <a href="https://github.com/akabab/superhero-api">superhero-api</a>, an open database of comic characters.</p>
      <h2>Our estimates</h2><p>No comparable numbers exist for most anime and manhwa, so the other ${ALL.length - p} were scored by hand. Each was set against published entries, such as Batman with 40 strength, Spider-Man with 55 and Goku with 100. They are opinions, and the character's page says so.</p>
      <h2>Tier</h2><p>Tier runs from 1 to 7 and is worked out the same way for everyone: power counts for 35%, strength for 25%, speed and durability for 20% each. Intelligence and combat skill are left out, because tier is about force.</p>
      <h2>Sources</h2><ul><li>Comics facts and scores: <a href="https://github.com/akabab/superhero-api">superhero-api</a>, MIT License</li><li>Dragon Ball species: <a href="https://dragonball-api.com/">Dragon Ball API</a></li>${seen ? '<li>Pictures: superhero-api, <a href="https://www.tvmaze.com/">TVmaze</a> and <a href="https://bgm.tv/">Bangumi</a> (both CC BY-SA), Dragon Ball API, <a href="https://www.demonslayer-api.com/">Demon Slayer API</a> and Wikipedia</li>' : ""}<li>Fonts and icons: Barlow and Lucide. <a href="LICENSES.txt">Licences</a></li></ul>
      <p>${seen ? "Each character's page links to where its picture came from." : "This copy carries no artwork. You can add your own picture on any character's page, and it stays in your browser."}</p></div>`;
    return "How the scores work";
  },
  lost() { main.innerHTML = '<div class="wrap"><h1>Nothing here</h1><p class="lede">That page does not exist.</p><div class="btns" style="margin-top:20px"><a class="btn" href="#/all">See everyone</a></div></div>'; return "Not found" },
};

/* The chart stays in place between fights, so the bars move from the old score to the new. */
function show(box, x, y, left, right, guessed, team) {
  const d = compare(x, y), A = [...x.v, x.tier], B = [...y.v, y.tier], names = [...STAT, "Tier"];
  const title = (name, line) => `<span class="name"><span>${letters(name.replace(/ \(.*\)$/, ""), " ")}<small>${esc((name.match(/ \((.*)\)$/) || [0, line])[1])}</small></span></span>`;
  const panel = (s, cast) => team ? `<a class="cell ${s.u}" href="#/team/${s.id}"><span class="strips">${strips(cast, true)}</span>${title(s.name, `${s.cast.length} members`)}</a>`
    : `<a class="cell ${s.u}" href="#/c/${s.id}">${has(s) ? pic(s, true, "", true) : ""}${title(s.name, sub(s))}</a>`;
  const line = `<div class="stage${team ? " teams" : ""}"><div class="row">${panel(x, left)}${panel(y, right)}</div></div>`;
  const note = !guessed.length ? "Both sides use published scores." : team ? "Team scores include our own estimates." : guessed.length === 2 ? "Both sets of scores are our estimates." : `The scores for ${guessed[0].name} are our estimate.`;
  let chart = box.querySelector(".duel");
  if (!chart) {
    box.innerHTML = `<div class="top"></div><div class="result"><h1></h1><p class="tally"></p><ul class="duel">${names.map(n => `<li><span class="v"></span><span class="bar2 l"><i style="width:0"></i></span><span class="n">${n}</span><span class="bar2"><i style="width:0"></i></span><span class="v"></span></li>`).join("")}</ul><p class="note"></p>${team ? "" : `<div class="btns"><button class="btn" type="button" data-surprise>${icon("dice")}Surprise me</button></div>`}</div>`;
    chart = box.querySelector(".duel");
  }
  box.querySelector(".top").innerHTML = line;
  box.querySelector("h1").textContent = d.a === d.b ? "Too close to call" : `${(d.a > d.b ? x : y).name} ${team ? "come out" : "comes out"} ahead`;
  box.querySelector(".tally").textContent = d.a === d.b ? `${d.a} stats each${d.a * 2 < 7 ? `, ${7 - d.a * 2} tied` : ""}` : `Ahead in ${Math.max(d.a, d.b)} of 7 stats${d.a + d.b < 7 ? `, ${7 - d.a - d.b} tied` : ""}`;
  box.querySelector(".note").innerHTML = `${esc(note)} <a href="#/scores">How the scores work</a>`;
  const set = () => [...chart.children].forEach((li, i) => {
    const [va, ba, , bb, vb] = li.children, top = i === 6 ? 7 : 100;
    [[va, ba, A[i], B[i], x.u], [vb, bb, B[i], A[i], y.u]].forEach(([v, bar, n, m, u]) => { v.textContent = n; v.classList.toggle("win", n >= m); bar.className = `bar2 ${bar === ba ? "l " : ""}${u}`; const f = bar.firstChild; f.style.width = n / top * 100 + "%"; f.classList.toggle("win", n >= m) });
  });
  chart.offsetWidth; set();
}

/* Routes: #/marvel, #/c/batman, #/versus/batman/bane … */
let last = null; const spots = new Map();
function route() {
  const [path, query] = (location.hash.slice(2) || "home").split("?"), [name, ...rest] = path.split("/").map(s => { try { return decodeURIComponent(s) } catch (e) { return s } });
  const same = last && last.split("/")[0] === name && name === "versus" && rest[1] && main.querySelector(".duel");
  if (!same && name !== "versus") main.innerHTML = "";
  if (name === "versus" && !(rest[0] && rest[1])) main.innerHTML = "";
  const title = UNI[name] || name === "all" ? pages.universe(name, new URLSearchParams(query)) : Object.hasOwn(pages, name) && name !== "universe" ? pages[name](...rest) : pages.lost();
  document.title = title ? `${title} | Comic Character Portal` : "Comic Character Portal";
  const team = name === "c" ? (by.get(rest[0]) || {}).u : name === "team" || name === "clash" ? "teams" : name;
  document.querySelectorAll(".bar nav a").forEach(a => a.getAttribute("href") === "#/" + team ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  if (last !== null && !same) { scrollTo(0, back ? spots.get(location.hash) || 0 : 0); main.focus({ preventScroll: true }) }
  if (last !== null) status.textContent = title || "Home";
  last = path; back = false;
}
let back = false, here = location.hash;
history.scrollRestoration = "manual";
addEventListener("scroll", () => spots.set(here, scrollY), { passive: true });
addEventListener("popstate", () => { back = spots.has(location.hash) && !clicked; clicked = false });
let clicked = false; addEventListener("click", e => { const a = e.target.closest("a[href^='#/']"); if (a) { clicked = a.hash !== location.hash; setTimeout(() => clicked = false, 50) } if (e.target.closest("[data-surprise]")) { clicked = true; surprise() } const s = e.target.closest(".skip"); if (s) { e.preventDefault(); main.focus(); main.scrollIntoView() } });
addEventListener("hashchange", () => { here = location.hash; route() });

const theme = document.getElementById("theme"), paint = () => { const dark = document.documentElement.dataset.theme !== "light"; theme.innerHTML = icon(dark ? "sun" : "moon"); theme.setAttribute("aria-label", dark ? "Use the light theme" : "Use the dark theme") };
theme.onclick = () => { const t = document.documentElement.dataset.theme === "light" ? "dark" : "light"; document.documentElement.dataset.theme = t; try { localStorage.theme = t } catch (e) {} paint() };
paint(); combo(document.getElementById("find"), "Find a character", "", c => { clicked = true; location.hash = "#/c/" + c.id }, true);
addEventListener("keydown", e => { if (e.key === "/" && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); document.querySelector("#find input").focus() } });
route(); loaded.then(() => { if (own.size) route() });
