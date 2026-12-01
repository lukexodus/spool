// spool dashboard — vanilla ES module, zero deps. Loom-family shell, spool data.
const TABS = [
  ["overview", "Overview", "i-overview", "Everything at a glance — due, retention vs tier targets, health"],
  ["decks", "Decks", "i-decks", "True retention per deck against its FSRS tier target"],
  ["forecast", "Forecast", "i-forecast", "Upcoming review workload — reviews, new cards, estimated minutes"],
  ["leeches", "Leeches", "i-leeches", "Cards that keep failing — design bugs to repair, not learner failure"],
  ["drafts", "Drafts", "i-drafts", "Draft backlog waiting for the human approval gate"],
  ["doctor", "Doctor", "i-doctor", "Stack health — AnkiConnect, DB, FSRS, addons, tiers, MCP…"],
  ["lint", "Lint", "i-lint", "Card quality linter — LEARNING-CONSTITUTION rules L1–L8"],
];
let data = null, lastPayload = "", lastOkMs = null, pending = false, deckTier = "all", doctorIssues = false;
// FUT-019: the server answers ?fast=1 from cache and names the sections it is still
// collecting (`pending`). A view whose own sections are all pending shows its skeleton
// instead of inventing zeros; anything available renders immediately.
const VIEW_SECTIONS = {
  overview: ["nudge", "stats", "doctor"],
  decks: ["stats"], forecast: ["stats"], leeches: ["nudge"],
  drafts: ["drafts"], doctor: ["doctor"], lint: ["lint"],
};
const pendingSet = () => new Set((data && data.pending) || []);
// deep-linkable views: /#decks, /#doctor …
let tab = TABS.some((t) => t[0] === location.hash.slice(1)) ? location.hash.slice(1) : "overview";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (x) => (x == null ? "-" : (x * 100).toFixed(1) + "%");
const fmt = (n) => (n == null ? "-" : Number(n).toLocaleString());
const glyph = (id) => `<svg class="gi" aria-hidden="true"><use href="/assets/brand/glyphs.svg#${esc(id)}"/></svg>`;
const errChip = (sec, name) => (sec && sec.error ? `<p class="error">${esc(name)}: ${esc(sec.error)}</p>` : "");
const note = (html) => `<div class="note">${html}</div>`;
// Anki field text keeps entity references even once tags are stripped upstream, so
// previews read "way;&nbsp;" — decode the few that occur, then collapse whitespace.
const ENTS = { "&nbsp;": " ", "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&#039;": "'" };
const tidy = (s) => String(s ?? "").replace(/&nbsp;|&amp;|&lt;|&gt;|&quot;|&#0?39;/gi, (m) => ENTS[m.toLowerCase()] ?? m).replace(/\s+/g, " ").trim();

// ---------- theme: auto → dark → light (persisted) ----------
const THEMES = ["auto", "dark", "light"];
let theme = localStorage.getItem("spool-theme") || "auto";
function applyTheme() {
  if (theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
  const b = $("theme");
  if (b) { b.textContent = theme === "auto" ? "◐" : theme === "dark" ? "●" : "○"; b.title = `theme: ${theme} (click to cycle)`; }
}
$("theme").onclick = () => { theme = THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length]; localStorage.setItem("spool-theme", theme); applyTheme(); };

// ---------- days window (?days= passthrough) ----------
const q = new URLSearchParams(location.search);
let days = Math.min(3650, Math.max(1, parseInt(q.get("days") || "30", 10) || 30));
function renderDays() {
  for (const b of document.querySelectorAll("#days button")) b.classList.toggle("on", +b.dataset.days === days);
  $("days").querySelectorAll("button").forEach((b) => (b.onclick = () => {
    days = +b.dataset.days;
    const u = new URL(location.href); u.searchParams.set("days", days); history.replaceState(null, "", u);
    renderDays(); poll(true);
  }));
}

// ---------- rail (loom-style icon rail with live badges) ----------
function badges(d) {
  const dc = (d.doctor && d.doctor.counts) || {};
  const li = (d.lint && d.lint.counts) || {};
  return {
    drafts: (d.drafts && d.drafts.drafts) || 0,
    leeches: ((d.nudge && d.nudge.leeches) || []).length,
    doctor: dc.fail || 0,
    lint: li.error || 0,
  };
}
function setTab(id) {
  tab = id;
  const u = new URL(location.href);
  u.hash = id;
  history.replaceState(null, "", u);
  renderRail();
  render();
}
function renderRail() {
  const d = data || {};
  const b = badges(d);
  const rail = $("rail");
  rail.innerHTML = "";
  for (const [id, label, icon] of TABS) {
    const btn = document.createElement("button");
    const n = b[id] || 0;
    btn.innerHTML = glyph(icon) + (n ? `<span class="bdg ${id === "leeches" ? "warn" : ""}">${n > 99 ? "99+" : n}</span>` : "");
    btn.title = label + (n ? ` · ${n}` : "");
    btn.setAttribute("aria-label", label);
    btn.className = id === tab ? "on" : "";
    btn.onclick = () => setTab(id);
    rail.appendChild(btn);
  }
}

// ---------- top bar / page head ----------
function renderChrome() {
  const d = data || {};
  const src = d.source || "";
  const dot = $("src").querySelector(".dot");
  if (!src) {                       // first paint: the source is not known yet
    $("src-label").textContent = "connecting…";
    dot.className = "dot";
    $("src").title = "waiting for the dashboard API";
  } else {
    $("src-label").textContent = `${src} · ${d.scheduler || "?"}`;
    dot.className = "dot " + (src === "ankiconnect" ? "ok" : src === "sqlite-ro" ? "warn" : "bad");
    $("src").title = src === "ankiconnect" ? "live AnkiConnect" : src === "sqlite-ro" ? "Anki closed — read-only SQLite" : "no data channel";
  }
  const [, label, icon, sub] = TABS.find((t) => t[0] === tab);
  $("ph-icon").innerHTML = glyph(icon);
  $("ph-title").textContent = label;
  $("ph-sub").textContent = sub;
  const bad = ["nudge", "stats", "drafts", "doctor", "lint"].filter((k) => d[k] && d[k].error);
  $("degraded").innerHTML = bad.length
    ? `<div class="degraded">${bad.map((k) => `<span class="chip">⚠ ${esc(k)} degraded</span>`).join("")}</div>` : "";
  // the collecting chips live in the page-head row: appearing/disappearing there never
  // moves the cards (measured: a chip above the content cost 0.02 CLS).
  const collecting = (d.pending || []).filter(Boolean);
  // one chip, not one per section: the head slot has a reserved width, so the row never
  // reflows when sections finish (measured: per-section chips cost 0.008 CLS).
  $("collecting").innerHTML = collecting.length
    ? `<span class="chip" title="still being computed server-side">◐ collecting ${esc(collecting.slice(0, 2).join(", "))}` +
      (collecting.length > 2 ? ` +${collecting.length - 2}` : "") + `</span>` : "";
}
function tickFresh() {
  if (pending) return;                       // "updating…" owns the chip mid-refresh
  if (!lastOkMs) { $("fresh").textContent = "connecting…"; return; }
  const s = Math.max(0, Math.round((Date.now() - lastOkMs) / 1000));
  $("fresh").textContent = s < 60 ? `updated ${s}s ago` : `updated ${Math.round(s / 60)}m ago`;
}
// A user-triggered refetch keeps the last good numbers on screen but dims them, so the
// page never flashes empty just because the day window changed.
function setPending(on) {
  pending = on;
  $("view").classList.toggle("is-stale", on && !!data);
  if (on) $("fresh").textContent = "updating…";
  else tickFresh();
}
setInterval(tickFresh, 1000);
$("refresh").onclick = () => poll(true);

// ---------- shared table helpers ----------
function bar(ret, target, extra = "") {
  const w = ret == null ? 0 : Math.round(ret * 100);
  const cls = target != null && ret != null ? (ret < target - 0.02 ? "bad" : ret > target + 0.02 ? "ok" : "") : "";
  const tick = target != null ? `<span class="tick" style="left:${Math.round(target * 100)}%"></span>` : "";
  return `<div class="bar ${extra}"><i class="${cls}" style="width:${w}%"></i>${tick}</div>`;
}
function tierOf(r) { return r.tier || "—"; }
function tierClasses(r) {
  if (!r.reviews || r.retention == null || r.target_retention == null) return ["", "· no reviews"];
  if (r.retention < r.target_retention - 0.02) return ["fail", "⚠ below target"];
  return ["ok", "✓ on target"];
}
function deckTable(rows) {
  return `<div class="tbl-wrap"><table><thead><tr><th>deck</th><th>tier</th><th class="num">target</th><th class="num">reviews</th><th class="num">retention</th><th style="width:170px"></th><th class="num">again</th><th class="num">due</th></tr></thead><tbody>` +
    rows.map((r) => {
      const [cls, label] = tierClasses(r);
      return `<tr><td>${esc(r.deck)}</td><td class="muted">${esc(tierOf(r))}</td><td class="num">${r.target_retention != null ? pct(r.target_retention) : "-"}</td><td class="num">${fmt(r.reviews)}</td><td class="num ${cls}">${r.reviews ? pct(r.retention) : "-"}</td><td>${bar(r.reviews ? r.retention : null, r.target_retention)}</td><td class="num">${r.reviews ? pct(r.again_rate) : "-"}</td><td class="num">${fmt(r.due_now)}</td></tr>`;
    }).join("") + `</tbody></table></div>`;
}
function forecastTable(fc) {
  const mx = Math.max(...fc.map((f) => f.due_reviews + f.due_new), 1);
  return `<div class="tbl-wrap"><table><thead><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est min</th><th style="width:220px"></th></tr></thead><tbody>` +
    fc.map((f) => `<tr><td>${f.day_offset === 0 ? "today" : "+" + f.day_offset + "d"}</td><td class="num">${fmt(f.due_reviews)}</td><td class="num">${fmt(f.due_new)}</td><td class="num">${Math.round(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round(Math.sqrt((f.due_reviews + f.due_new) / mx) * 100)}%"></i></div></td></tr>`).join("") + `</tbody></table></div>`;
}
function sparkline(fc, key) {
  const vals = fc.map((f) => f[key] || 0);
  const mx = Math.max(...vals, 1);
  const pts = vals.map((v, i) => `${(i / Math.max(1, vals.length - 1)) * 100},${28 - (v / mx) * 26}`).join(" ");
  return `<svg class="spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true" style="width:100%;height:42px"><polyline points="${pts}" fill="none" stroke="var(--accent)" stroke-width="1.6" stroke-linejoin="round"/><line x1="0" y1="29" x2="100" y2="29" stroke="var(--line)" stroke-width="1"/></svg>`;
}
function alertsTable(al) {
  if (!al.length) return `<div class="empty">none — every tier is holding ✨</div>`;
  return `<div class="tbl-wrap"><table><thead><tr><th>deck</th><th class="num">retention</th><th class="num">target</th><th class="num">reviews</th></tr></thead><tbody>` +
    al.map((a) => `<tr><td>${esc(a.deck)}</td><td class="num fail">${pct(a.retention)}</td><td class="num">${pct(a.target)}</td><td class="num">${fmt(a.reviews)}</td></tr>`).join("") + `</tbody></table></div>`;
}
function doctorTable(doc) {
  if (!doc || !doc.results) return `<div class="empty">unavailable</div>`;
  const c = doc.counts || {};
  const rows = doc.results.filter((r) => !doctorIssues || r.status !== "pass");
  return `<p class="muted">PASS ${c.pass ?? 0} · WARN ${c.warn ?? 0} · FAIL ${c.fail ?? 0} · SKIP ${c.skip ?? 0}</p>` +
    `<div class="tbl-wrap"><table><thead><tr><th>status</th><th>check</th><th>detail</th></tr></thead><tbody>` +
    rows.map((r) => `<tr><td class="${esc(r.status)}">${glyph("i-" + r.status)}${esc(String(r.status ?? "").toUpperCase())}</td><td>${esc(r.check_id)}</td><td class="detail muted">${esc(r.detail)}</td></tr>`).join("") +
    `</tbody></table></div>`;
}

// ---------- tier ladder + wafer (spool signature) ----------
function tierLadder(s) {
  const rows = s.deck_retention || [];
  const targets = data.tiers || {};
  const byTier = {};
  for (const r of rows) (byTier[tierOf(r)] ||= []).push(r);
  const ORDER = ["CVG", "Languages", "Tech", "Scriptures"];
  const tiers = Object.keys(byTier).filter((x) => x !== "—")
    .sort((a, b) => (ORDER.indexOf(a) + 1 || 99) - (ORDER.indexOf(b) + 1 || 99));
  return `<div class="ladder">` + tiers.map((t) => {
    const rs = byTier[t].filter((r) => r.reviews);
    const avg = rs.length ? rs.reduce((a, r) => a + (r.retention || 0), 0) / rs.length : null;
    const tgt = targets[t] ?? (byTier[t][0] && byTier[t][0].target_retention) ?? null;
    const below = rs.filter((r) => r.target_retention != null && r.retention < r.target_retention - 0.02).length;
    const cls = avg != null && tgt != null ? (avg < tgt - 0.02 ? "bad" : "ok") : "";
    return `<div class="lrow"><span class="name">${esc(t)}</span><div>${bar(avg, tgt)}</div>
      <span class="meta">${avg != null ? pct(avg) : "-"} / ${tgt != null ? pct(tgt) : "-"}${below ? ` · ⚠${below}` : ""}</span></div>`;
  }).join("") + `</div>`;
}
function wafer(s) {
  const rows = (s.deck_retention || []).slice(0, 120);
  return `<div class="wafer">` + rows.map((r) => {
    const [cls] = tierClasses(r);
    const c = !r.reviews ? "none" : cls === "fail" ? "warn" : cls === "ok" ? "ok" : "none";
    return `<span class="wdot ${c}" title="${esc(r.deck)} · ${r.reviews ? pct(r.retention) : "no reviews"} vs ${r.target_retention != null ? pct(r.target_retention) : "-"}"></span>`;
  }).join("") + `</div><div class="legend"><span><i class="dot ok"></i>on target</span><span><i class="dot warn"></i>below target</span><span><i class="dot" style="border:1.5px dashed var(--dim);background:transparent"></i>no reviews</span></div>`;
}

// ---------- views ----------
function renderOverview(d) {
  const n = d.nudge || {}, s = d.stats || {}, dr = d.drafts || {}, dc = (d.doctor && d.doctor.counts) || {}, li = (d.lint && d.lint.counts) || {};
  // REV-009 (S1): a pending section has no numbers yet — never print 0 as if measured
  const pend = pendingSet();
  const ph = (k, v) => (pend.has(k) ? "—" : v);
  const fc = s.forecast || [];
  return `<div class="kpis">
    <div class="kpi"><div class="v">${fmt(n.due)}</div><div class="k">due now</div></div>
    <div class="kpi"><div class="v">${fmt(s.new_now)}</div><div class="k">new</div></div>
    <div class="kpi"><div class="v">${fmt(s.total_cards)}</div><div class="k">cards</div></div>
    <div class="kpi"><div class="v">${ph("drafts", fmt(dr.drafts ?? 0))}</div><div class="k">drafts</div></div>
    <div class="kpi ${((n.leeches || []).length) ? "bad" : ""}"><div class="v">${fmt((n.leeches || []).length)}</div><div class="k">leeches</div></div>
    <div class="kpi ${dc.fail ? "bad" : ""}"><div class="v">${ph("doctor", dc.fail ?? 0)}</div><div class="k">doctor fail</div></div>
    <div class="kpi ${li.error ? "bad" : ""}"><div class="v">${ph("lint", li.error ?? 0)}<span class="muted" style="font-size:16px">/${ph("lint", li.warn ?? 0)}</span></div><div class="k">lint err/warn</div></div>
  </div>
  <div class="card"><h2>Retention vs tier target</h2>${tierLadder(s)}</div>
  <div class="card"><h2>Deck map · ${(s.deck_retention || []).length} of ${fmt(s.deck_retention_total ?? (s.deck_retention || []).length)} decks (top by reviews)</h2>${wafer(s)}</div>
  <div class="card"><h2>Workload forecast</h2>${fc.length ? sparkline(fc, "est_minutes") + forecastTable(fc) : `<div class="empty">no forecast</div>`}</div>
  <div class="card"><h2>Top decks by reviews</h2>${deckTable((s.deck_retention || []).slice(0, 10))}</div>
  <div class="card"><h2>Doctor</h2>${doctorTable(d.doctor)}</div>`;
}
function renderDecks(d) {
  const s = d.stats || {}, rows = s.deck_retention || [];
  const tiers = [...new Set(rows.map((r) => tierOf(r)))].sort();
  const filt = deckTier === "all" ? rows : rows.filter((r) => tierOf(r) === deckTier);
  const tot = s.deck_retention_total;
  const noteTxt = tot != null && tot > rows.length ? `showing ${rows.length} of ${tot}` : `all ${rows.length}`;
  return `<div class="card"><h2>Decks · ${noteTxt}</h2>
    <div class="seg" id="tier-filter" style="margin-bottom:12px">${["all", ...tiers].map((t) => `<button data-tier="${esc(t)}" class="${deckTier === t ? "on" : ""}">${esc(t)}</button>`).join("")}</div>
    ${deckTable(filt)}</div>`;
}
function renderForecast(d) {
  const fc = (d.stats || {}).forecast || [];
  if (!fc.length) return `<div class="card"><div class="empty">no forecast — is the revlog empty?</div></div>`;
  return `<div class="card"><h2>Load · last days trend</h2>${sparkline(fc, "est_minutes")}${forecastTable(fc)}</div>`;
}
function renderLeeches(d) {
  const n = d.nudge || {}, l = n.leeches || [];
  return `<div class="card"><h2>Leech hotspots · ${l.length}</h2>${l.length ? `<div class="tbl-wrap"><table><thead><tr><th class="num">note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr></thead><tbody>` +
    l.map((x) => `<tr><td class="num">${fmt(x.note_id)}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td class="preview muted"><span>${esc(tidy(x.preview))}</span></td></tr>`).join("") + `</tbody></table></div>` : `<div class="empty">no leeches — nothing is eating the thread ✨</div>`}
    ${note(`<b>Law 5</b> — leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5). Diagnose &amp; repair: split · re-cue · contrast card · dual-coding · delete via <code>spool-leech-doctor</code>.`)}</div>
    <div class="card"><h2>Retention alerts</h2>${alertsTable(n.retention_alerts || [])}</div>`;
}
function renderDrafts(d) {
  const dr = d.drafts || {};
  return `<div class="card"><h2>Draft backlog · ${dr.drafts ?? 0} drafts · ${dr.unsynced_approved ?? 0} approved-unsynced · ${dr.files ?? 0} files</h2>
    ${(dr.top || []).length ? `<div class="tbl-wrap"><table><thead><tr><th>file</th><th class="num">#</th><th>deck</th><th>preview</th></tr></thead><tbody>` +
      dr.top.map((x) => `<tr><td>${esc(String(x.file ?? "").split("/").pop())}</td><td class="num">${x.index + 1}</td><td>${esc(x.deck)}</td><td class="preview muted"><span>${esc(tidy(x.preview))}</span></td></tr>`).join("") + `</tbody></table></div>` : `<div class="empty">inbox clear — no drafts waiting</div>`}
    ${note(`Human approval gate (constitution §1): approve via <code>spool-triage</code> · sync via <code>spool-sync-md</code> — nothing enters Anki without your review.`)}</div>`;
}
function renderDoctor(d) {
  return `<div class="card"><div class="card-h">
    <h2>Health checks</h2>
    <div class="seg" id="doc-filter"><button data-only="0" class="${!doctorIssues ? "on" : ""}">all</button><button data-only="1" class="${doctorIssues ? "on" : ""}">issues only</button></div></div>
    ${doctorTable(d.doctor)}</div>`;
}
function renderLint(d) {
  const li = d.lint || {}, c = li.counts || {};
  return `<div class="card"><h2>Lint · ${c.error ?? 0} errors · ${c.warn ?? 0} warns over ${fmt(li.cards)} cards in ${li.files} files</h2>
    ${(li.top || []).length ? `<div class="tbl-wrap"><table><thead><tr><th>sev</th><th>rule</th><th>file</th><th class="num">#</th><th>message</th></tr></thead><tbody>` +
      li.top.map((x) => `<tr><td class="${esc(x.severity)}">${esc(String(x.severity ?? "").toUpperCase())}</td><td>${esc(x.rule)}</td><td>${esc(String(x.file || "").split("/").pop())}</td><td class="num">${x.index + 1}</td><td class="msg muted">${esc(x.message)}</td></tr>`).join("") + `</tbody></table></div>` : `<div class="empty">clean — no findings 🎉</div>`}</div>`;
}

// ---------- loading skeleton (first paint, before /api/data answers) ----------
const sk = (w, h = "12px") => `<span class="sk" style="width:${w};height:${h}"></span>`;
function skRows(n, cols) {
  return `<div aria-hidden="true">` + Array.from({ length: n }, () =>
    `<div class="sk-row" style="grid-template-columns:${cols}">` +
    cols.split(" ").map((c) => sk(c)).join("") + `</div>`).join("") + `</div>`;
}
const skCard = (title, body) => `<div class="card"><h2>${title}</h2>${body}</div>`;
function renderSkeleton() {
  const kpi = () => `<div class="kpi sk-kpi" aria-hidden="true">${sk("62%", "26px")}${sk("44%", "9px")}</div>`;
  if (tab === "decks") {
    return skCard("Decks", `<div class="seg" style="margin-bottom:12px">${sk("46px", "26px")}${sk("40px", "26px")}${sk("64px", "26px")}</div>` +
      skRows(10, "2.2fr 1fr 1fr 0.8fr 1.4fr 1fr 0.7fr"));
  }
  if (tab === "forecast") return skCard("Workload forecast", sk("100%", "42px") + skRows(6, "1.2fr 1fr 0.8fr 0.8fr 3fr"));
  if (tab === "leeches") return skCard("Leech hotspots", skRows(5, "1.4fr 2.2fr 0.8fr 4fr"));
  if (tab === "drafts") return skCard("Draft backlog", skRows(5, "1.8fr 0.6fr 2fr 3.6fr"));
  if (tab === "doctor") return skCard("Health checks", skRows(8, "1.2fr 2fr 5fr"));
  if (tab === "lint") return skCard("Lint", skRows(8, "0.8fr 0.8fr 2.2fr 0.6fr 5fr"));
  // overview
  return `<div class="kpis">${kpi().repeat(7)}</div>` +
    skCard("Retention vs tier target", `<div class="sk-ladder" aria-hidden="true">` +
      [0, 1, 2].map(() => `<div class="sk-row">${sk("62%", "14px")}${sk("100%", "8px")}${sk("78%")}</div>`).join("") +
      `</div>`) +
    skCard("Deck map", `<div class="wafer" aria-hidden="true">` +
      Array.from({ length: 60 }, () => `<span class="wdot none"></span>`).join("") + `</div>`) +
    skCard("Workload forecast", skRows(5, "1.2fr 1fr 0.8fr 0.8fr 3fr")) +
    skCard("Top decks by reviews", skRows(6, "2.2fr 1fr 1fr 0.8fr 1.4fr 1fr 0.7fr"));
}

function render() {
  renderChrome();
  renderRail();   // REV-009 (F9): badges are poll data too — without this they only
                  // updated on a tab click, so the rail showed stale counts forever
  const view = $("view");
  const pend = pendingSet();
  const needs = VIEW_SECTIONS[tab] || [];
  const noContent = !data || (needs.length && needs.every((s) => pend.has(s) || data[s] == null));
  if (noContent) {
    view.setAttribute("aria-busy", "true");
    view.innerHTML = renderSkeleton();
    return;
  }
  view.setAttribute("aria-busy", pend.size ? "true" : "false");
  const d = data;
  let html = errChip(d.nudge, "nudge") + errChip(d.stats, "stats") + errChip(d.drafts, "drafts") + errChip(d.doctor, "doctor") + errChip(d.lint, "lint");
  if (tab === "overview") html += renderOverview(d);
  else if (tab === "decks") html += renderDecks(d);
  else if (tab === "forecast") html += renderForecast(d);
  else if (tab === "leeches") html += renderLeeches(d);
  else if (tab === "drafts") html += renderDrafts(d);
  else if (tab === "doctor") html += renderDoctor(d);
  else if (tab === "lint") html += renderLint(d);
  view.innerHTML = html;
  // wire per-view filters (re-render on click)
  document.querySelectorAll("#tier-filter button").forEach((b) => (b.onclick = () => { deckTier = b.dataset.tier; render(); }));
  document.querySelectorAll("#doc-filter button").forEach((b) => (b.onclick = () => { doctorIssues = b.dataset.only === "1"; render(); }));
}

// ---------- polling (single timer, ?days= passthrough) ----------
// A dropped poll is routine — the browser aborts in-flight requests on reload, and the
// server can close a keep-alive socket between polls. Neither is something the reader can
// act on, so superseded requests stay silent and the banner only appears once two real
// failures in a row have happened (it clears itself on the next good payload).
let timer = null, inflight = null, fails = 0;
function showErr(msg) {
  const el = $("err");
  el.textContent = msg || "";
  el.style.display = msg ? "block" : "none";
}
function schedule() {
  if (timer) clearTimeout(timer);
  // while the server is still collecting sections, poll fast so they appear promptly;
  // steady state stays at the 10s cadence.
  const waiting = (data && data.pending || []).length > 0;
  timer = setTimeout(poll, fails ? 5000 : waiting ? 2000 : 10000);
}
async function poll(user = false) {
  if (inflight) inflight.abort();            // newer poll wins: days change, r, refresh
  if (user) setPending(true);
  const ac = new AbortController();
  inflight = ac;
  const cut = setTimeout(() => ac.abort(), 8000);   // a wedged server must not stall the loop
  try {
    const p = new URLSearchParams(location.search);
    p.set("fast", "1");            // never block on a cold collection (FUT-019)
    const r = await fetch("/api/data?" + p.toString(), { signal: ac.signal });
    if (!r.ok) throw new Error("HTTP " + r.status);
    const fresh = await r.json();
    lastOkMs = Date.now();
    fails = 0;
    showErr(null);
    // same payload (revalidation hit, or nothing changed between polls): re-rendering
    // would rebuild ~1000 nodes and repaint for nothing — and costs a long task.
    const digest = JSON.stringify(fresh);
    if (digest !== lastPayload) {
      lastPayload = digest;
      data = fresh;
      render();
    }
  } catch (e) {
    if (inflight !== ac) return;             // superseded: the newer poll owns the state
    fails++;
    if (fails >= 2) {
      showErr(e && e.name === "AbortError"
        ? "dashboard server not responding — retrying…"
        : "connection lost — retrying…");
    }
  } finally {
    clearTimeout(cut);
    if (inflight === ac) {
      inflight = null;
      setPending(false);
      // REV-009 (S2): the visibility handler clears the timer, but a poll that was
      // already in flight used to re-arm it inside the hidden tab.
      if (!document.hidden) schedule();
    }
  }
}
// no polling in a background tab; catch up immediately when the tab comes back
document.addEventListener("visibilitychange", () => {
  if (document.hidden) { if (timer) { clearTimeout(timer); timer = null; } }
  else if (!timer) poll();
});
// REV-001/002: keyboard parity with the TUI — 1..7 tabs, r refresh; single timer; ignore modifiers/fields.
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const tag = (e.target && e.target.tagName) || "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if (e.key >= "1" && e.key <= "7") { const i = +e.key - 1; if (TABS[i]) setTab(TABS[i][0]); }
  else if (e.key === "r") { if (timer) clearTimeout(timer); poll(true); }
});
applyTheme();
renderDays();
renderRail();
render();          // first paint: page head + skeleton until /api/data answers
poll();
