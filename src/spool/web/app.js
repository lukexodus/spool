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
let data = null, lastPayload = "", lastOkMs = null, pending = false, deckTier = "all", deckQuery = "", deckSort = "reviews_desc", doctorIssues = false, lintSev = "all", lintRule = "all", lintQuery = "", lintPage = 0;
let simCap = null, simNew = 10, simSec = null, simTouched = false;
const LINT_PAGE_SIZE = 25;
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
function fmtMinutes(m) {
  if (m == null || Number.isNaN(Number(m))) return "-";
  const total = Math.round(Number(m));
  if (total < 60) return `${total}m`;
  const h = Math.floor(total / 60), rm = total % 60;
  return rm ? `${h}h ${rm}m` : `${h}h`;
}
const glyph = (id) => `<svg class="gi" aria-hidden="true"><use href="/assets/brand/glyphs.svg#${esc(id)}"/></svg>`;
const toolGlyph = (id) => `<svg class="gi" aria-hidden="true"><use href="/assets/icons/tools.svg#${esc(id)}"/></svg>`;
const TIER_TOOLS = { CVG: "t-hub", Languages: "t-globe", Tech: "t-code", Scriptures: "t-book" };
const THEME_SVGS = {
  auto: `<svg class="gi" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 0 0 18Z" fill="currentColor" stroke="none"/></svg>`,
  dark: `<svg class="gi" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 15.2A8 8 0 0 1 8.8 4 8.5 8.5 0 1 0 20 15.2Z"/></svg>`,
  light: `<svg class="gi" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>`,
};
const ill = (name, alt, extra = "") =>
  `<img class="ill ill-dark ${extra}" src="/assets/icons/${esc(name)}-dark.svg" alt="${esc(alt)}">` +
  `<img class="ill ill-light ${extra}" src="/assets/icons/${esc(name)}-light.svg" alt="${esc(alt)}">`;
const errChip = (sec, name) => (sec && sec.error
  ? `<p class="error" style="display:flex;align-items:center;gap:8px">${ill("error", "error", "ill-sm")}<span>${esc(name)}: ${esc(sec.error)}</span></p>` : "");
const note = (html) => `<div class="note">${html}</div>`;
// Anki field text keeps entity references even once tags are stripped upstream, so
// previews read "way;&nbsp;" — decode the few that occur, then collapse whitespace.
const ENTS = { "&nbsp;": " ", "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&#039;": "'" };
const tidy = (s) => String(s ?? "").replace(/&nbsp;|&amp;|&lt;|&gt;|&quot;|&#0?39;/gi, (m) => ENTS[m.toLowerCase()] ?? m).replace(/\s+/g, " ").trim();
const shellQuote = (s) => "'" + String(s ?? "").replace(/'/g, "'\\''") + "'";
function obsidianHref(absPath) {
  const s = String(absPath ?? "");
  const m = s.match(/\/Vaults\/([^/]+)\/(.+)$/);
  if (m) return `obsidian://open?vault=${encodeURIComponent(m[1])}&file=${encodeURIComponent(m[2])}`;
  return `obsidian://open?path=${encodeURIComponent(s)}`;
}
function simulateBurndown({ backlog, steadyDaily, newPerDay, dailyCap, secPerCard, maxDays = 180 }) {
  const incoming = Math.max(0, Number(steadyDaily) || 0) + Math.max(0, Number(newPerDay) || 0) * 2.2;
  const cap = Math.max(0, Number(dailyCap) || 0);
  const sec = Math.max(1, Number(secPerCard) || 8);
  let rem = Math.max(0, Number(backlog) || 0);
  const points = [Math.round(rem)];
  let daysToZero = rem === 0 ? 0 : null;
  for (let day = 1; day <= maxDays; day++) {
    rem = Math.max(0, rem + incoming - cap);
    points.push(Math.round(rem));
    if (daysToZero === null && rem <= 0.5) daysToZero = day;
  }
  const netDailyBurn = cap - incoming;
  const stalled = backlog > 0 && netDailyBurn <= 0;
  const firstDayCount = Math.min(cap, Math.max(0, Number(backlog) || 0) + incoming);
  const clearanceDate = daysToZero === null ? null : new Date(Date.now() + daysToZero * 86400000).toISOString().slice(0, 10);
  return {
    points,
    daysToZero,
    netDailyBurn,
    firstDayMinutes: (firstDayCount * sec) / 60,
    steadyMinutes: (Math.min(cap, incoming) * sec) / 60,
    clearanceDate,
    stalled,
  };
}

// ---------- theme: auto → dark → light (persisted) ----------
const THEMES = ["auto", "dark", "light"];
let theme = localStorage.getItem("spool-theme") || "auto";
function applyTheme() {
  if (theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
  const b = $("theme");
  if (b) { b.innerHTML = THEME_SVGS[theme] || THEME_SVGS.auto; b.title = `theme: ${theme} (click to cycle)`; }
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
  TABS.forEach(([id, label, icon], idx) => {
    const btn = document.createElement("button");
    const n = b[id] || 0;
    btn.innerHTML = `<kbd class="kc">${idx + 1}</kbd>` + glyph(icon) + (n ? `<span class="bdg ${id === "leeches" ? "warn" : ""}">${n > 99 ? "99+" : n}</span>` : "");
    btn.title = `${idx + 1} · ${label}` + (n ? ` · ${n}` : "");
    btn.setAttribute("aria-label", label);
    if (id === tab) {
      btn.className = "on";
      btn.setAttribute("aria-current", "page");
    } else {
      btn.className = "";
    }
    btn.onclick = () => setTab(id);
    rail.appendChild(btn);
  });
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
    ? `<span class="chip" title="still being computed server-side">${toolGlyph("t-sync")} collecting ${esc(collecting.slice(0, 2).join(", "))}` +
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
  const rest = fc.slice(1);
  const avgRest = rest.length ? rest.reduce((a, f) => a + (f.due_reviews || 0), 0) / rest.length : 0;
  const hasBacklog = fc.length > 1 && (fc[0].due_reviews || 0) > 3 * Math.max(1, avgRest);
  const banner = hasBacklog
    ? `<p class="muted" style="margin:0 0 8px;font-size:12px">Overdue split: today includes ${fmt(fc[0].due_reviews)} due (${fmtMinutes(fc[0].est_minutes)}) vs ~${fmt(Math.round(avgRest))}/day upcoming steady-state.</p>`
    : "";
  return banner + `<div class="tbl-wrap"><table><thead><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est time</th><th style="width:220px"></th></tr></thead><tbody>` +
    fc.map((f) => {
      const lbl = f.day_offset === 0 ? (hasBacklog ? "today (incl. backlog)" : "today") : "+" + f.day_offset + "d";
      return `<tr><td>${lbl}</td><td class="num">${fmt(f.due_reviews)}</td><td class="num">${fmt(f.due_new)}</td><td class="num">${fmtMinutes(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round(Math.sqrt((f.due_reviews + f.due_new) / mx) * 100)}%"></i></div></td></tr>`;
    }).join("") + `</tbody></table></div>`;
}
function sparkline(fc, key) {
  const rest = fc.slice(1);
  const avgRest = rest.length ? rest.reduce((a, f) => a + (f.due_reviews || 0), 0) / rest.length : 0;
  const hasBacklog = fc.length > 1 && (fc[0].due_reviews || 0) > 3 * Math.max(1, avgRest);
  const series = hasBacklog ? rest : fc;
  const vals = series.map((f) => f[key] || 0);
  const mx = Math.max(...vals, 1);
  const pts = vals.map((v, i) => `${(i / Math.max(1, vals.length - 1)) * 100},${28 - (v / mx) * 26}`).join(" ");
  const cap = hasBacklog
    ? `<p class="muted" style="margin:0 0 6px;font-size:12px">Steady-state +1d..+${rest.length}d scale (day-0 overdue backlog shown separately below).</p>`
    : "";
  return cap + `<svg class="spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true" style="width:100%;height:42px"><polyline points="${pts}" fill="none" stroke="var(--accent)" stroke-width="1.6" stroke-linejoin="round"/><line x1="0" y1="29" x2="100" y2="29" stroke="var(--line)" stroke-width="1"/></svg>`;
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
    return `<div class="lrow"><span class="name">${TIER_TOOLS[t] ? toolGlyph(TIER_TOOLS[t]) + " " : ""}${esc(t)}</span><div>${bar(avg, tgt)}</div>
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
  const pend = pendingSet();
  const ph = (k, v) => (pend.has(k) ? "—" : v);
  const fc = s.forecast || [];
  const docFail = pend.has("doctor") ? 0 : (dc.fail ?? 0);
  const liErr = pend.has("lint") ? 0 : (li.error ?? 0);
  const badHealth = docFail > 0 || liErr > 0;
  const rows = s.deck_retention || [];
  const belowCount = rows.filter((r) => tierClasses(r)[0] === "fail").length;
  const untieredCount = rows.filter((r) => tierOf(r) === "—").length;
  const steadyFc = fc.slice(1);
  const avgSteadyMin = steadyFc.length ? steadyFc.reduce((a, f) => a + (f.est_minutes || 0), 0) / steadyFc.length : 0;
  const offlineBanner = d.source === "none"
    ? `<div class="card"><div class="empty"><div class="ill-wrap">${ill("offline", "Anki offline — no active data channel")}<span>No active Anki connection or local SQLite DB found.</span></div></div></div>`
    : "";
  return offlineBanner + `<div class="kpis">
    <div class="kpi"><div class="v">${fmt(n.due)}</div><div class="k">due now</div></div>
    <div class="kpi"><div class="v">${fmt(s.new_now)}</div><div class="k">new</div></div>
    <div class="kpi"><div class="v">${fmt(s.total_cards)}</div><div class="k">cards</div></div>
    <div class="kpi"><div class="v">${ph("drafts", fmt(dr.drafts ?? 0))}</div><div class="k">drafts</div></div>
    <div class="kpi ${((n.leeches || []).length) ? "bad" : ""}"><div class="v">${fmt((n.leeches || []).length)}</div><div class="k">leeches</div></div>
    <div class="kpi ${badHealth ? "bad" : ""}"><div class="v">${ph("doctor", docFail)}<span class="muted" style="font-size:16px">/${ph("lint", liErr)}</span></div><div class="k">doc fail / lint err</div><div class="kpi-sub">${ph("lint", (li.warn ?? 0) + " warns")}</div></div>
  </div>
  <div class="card"><div class="card-h"><h2>Retention vs tier target</h2><button type="button" class="card-link" data-nav="decks">View all decks →</button></div>${tierLadder(s)}</div>
  <div class="card"><div class="card-h"><h2>Deck map · ${Math.min(120, rows.length)} of ${fmt(s.deck_retention_total ?? rows.length)} decks (top by reviews)</h2><span class="muted" style="font-size:12px">${belowCount} below target · ${untieredCount} untiered</span></div>${wafer(s)}</div>
  <div class="ov-split">
    <div class="card"><div class="card-h"><h2>Workload forecast summary</h2><button type="button" class="card-link" data-nav="forecast">Open forecast →</button></div>
      ${fc.length ? sparkline(fc, "est_minutes") + `<p class="muted" style="margin:8px 0 0;font-size:12px">Today: <b>${fmt(fc[0].due_reviews)}</b> due (${fmtMinutes(fc[0].est_minutes)}) · Steady-state avg: ~<b>${fmtMinutes(avgSteadyMin)}</b>/day</p>` : `<div class="empty">no forecast</div>`}
    </div>
    <div class="card"><div class="card-h"><h2>Stack health &amp; Lint</h2><div class="ov-pills"><button type="button" class="card-link" data-nav="doctor">Open doctor →</button><button type="button" class="card-link" data-nav="lint">Open lint →</button></div></div>
      <div class="ov-pills" style="margin-bottom:10px">
        <span class="chip">${glyph("i-pass")} PASS ${ph("doctor", dc.pass ?? 0)}</span>
        <span class="chip">${glyph("i-warn")} WARN ${ph("doctor", dc.warn ?? 0)}</span>
        <span class="chip">${glyph("i-fail")} FAIL ${ph("doctor", docFail)}</span>
        <span class="chip">${toolGlyph("t-triage")} Drafts ${ph("drafts", fmt(dr.drafts ?? 0))}</span>
      </div>
      <p class="muted" style="margin:0;font-size:12px">Lint: ${ph("lint", (li.error ?? 0) + " errors · " + (li.warn ?? 0) + " warns")}</p>
    </div>
  </div>`;
}
function renderDecks(d) {
  const s = d.stats || {}, rows = s.deck_retention || [];
  const tiers = [...new Set(rows.map((r) => tierOf(r)))].sort();
  const ql = deckQuery.trim().toLowerCase();
  const filt = rows.filter((r) =>
    (deckTier === "all" || tierOf(r) === deckTier) &&
    (!ql || String(r.deck || "").toLowerCase().includes(ql)));
  const sorted = [...filt].sort((a, b) => {
    if (deckSort === "retention_asc") return (a.retention ?? 9) - (b.retention ?? 9) || (b.reviews || 0) - (a.reviews || 0);
    if (deckSort === "due_desc") return (b.due_now || 0) - (a.due_now || 0) || (b.reviews || 0) - (a.reviews || 0);
    if (deckSort === "name_asc") return String(a.deck || "").localeCompare(String(b.deck || ""));
    return (b.reviews || 0) - (a.reviews || 0);
  });
  const tot = s.deck_retention_total ?? rows.length;
  const noteTxt = sorted.length < tot ? `showing ${sorted.length} of ${tot}` : `all ${rows.length}`;
  return `<div class="card"><h2>Decks · ${noteTxt}</h2>
    <div class="filter-bar">
      <div class="seg" id="tier-filter">${["all", ...tiers].map((t) => `<button data-tier="${esc(t)}" class="${deckTier === t ? "on" : ""}">${esc(t === "—" ? "Untiered" : t)}</button>`).join("")}</div>
      <select id="deck-sort" class="search-in" style="min-width:150px" aria-label="Sort decks">
        <option value="reviews_desc" ${deckSort === "reviews_desc" ? "selected" : ""}>Sort: Reviews</option>
        <option value="retention_asc" ${deckSort === "retention_asc" ? "selected" : ""}>Sort: Lowest Retention</option>
        <option value="due_desc" ${deckSort === "due_desc" ? "selected" : ""}>Sort: Due Now</option>
        <option value="name_asc" ${deckSort === "name_asc" ? "selected" : ""}>Sort: Deck A–Z</option>
      </select>
      <input type="search" id="deck-q" class="search-in" placeholder="Filter decks…" value="${esc(deckQuery)}" aria-label="Filter decks">
    </div>
    ${sorted.length ? deckTable(sorted) : `<div class="empty">no decks match filter</div>`}</div>`;
}
function renderBurndownOutput(backlog, steadyDaily, cap, nw, sec) {
  const sim = simulateBurndown({ backlog, steadyDaily, newPerDay: nw, dailyCap: cap, secPerCard: sec });
  const W = 540, H = 96, pad = 6;
  const pts = sim.points;
  const maxY = Math.max(1, ...pts);
  const xs = pts.map((_, i) => pad + (i / Math.max(1, pts.length - 1)) * (W - pad * 2));
  const ys = pts.map((v) => H - pad - (v / maxY) * (H - pad * 2));
  const lineD = pts.map((_, i) => `${i === 0 ? "M" : "L"}${xs[i].toFixed(1)},${ys[i].toFixed(1)}`).join(" ");
  const areaD = `${lineD} L${xs[xs.length - 1].toFixed(1)},${H - pad} L${xs[0].toFixed(1)},${H - pad} Z`;
  const strokeCol = sim.stalled ? "var(--bad)" : sim.daysToZero !== null ? "var(--ok)" : "var(--accent)";
  const daysText = sim.daysToZero === 0 ? "Clear today" : sim.daysToZero !== null ? `${sim.daysToZero}d (${sim.clearanceDate})` : "> 180d";
  const burnText = sim.stalled ? `Stalled (${sim.netDailyBurn.toFixed(0)}/d)` : `+${sim.netDailyBurn.toFixed(0)}/d net burn`;
  return `<div class="sim-kpis">
    <div class="sim-kpi"><div class="k">Clearance</div><div class="v ${sim.stalled ? "bad" : "ok"}">${esc(daysText)}</div></div>
    <div class="sim-kpi"><div class="k">Net Burn Rate</div><div class="v">${esc(burnText)}</div></div>
    <div class="sim-kpi"><div class="k">Day-1 Est. Time</div><div class="v">${esc(fmtMinutes(sim.firstDayMinutes))}</div></div>
    <div class="sim-kpi"><div class="k">Steady Daily Time</div><div class="v">${esc(fmtMinutes(sim.steadyMinutes))}</div></div>
  </div>
  <svg class="sim-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Backlog burn-down trajectory over 180 days">
    <path d="${areaD}" fill="${strokeCol}" opacity="0.16"></path>
    <path d="${lineD}" fill="none" stroke="${strokeCol}" stroke-width="2"></path>
  </svg>`;
}
function simBaseline(d) {
  const s = d.stats || {}, fc = s.forecast || [];
  const d0 = fc[0] || {};
  const backlog = Math.max(0, Number(d0.due_reviews || 0));
  const tail = fc.slice(1, 7);
  const steadyDaily = tail.length ? tail.reduce((a, x) => a + Number(x.due_reviews || 0), 0) / tail.length : 40;
  const defSec = Math.min(30, Math.max(4, Math.round((Number(s.avg_review_ms || 8000)) / 1000)));
  const defCap = Math.min(600, Math.max(30, Math.ceil((steadyDaily + 60) / 10) * 10));
  if (!simTouched) {
    if (simCap === null) simCap = defCap;
    if (simSec === null) simSec = defSec;
  }
  return { backlog, steadyDaily, cap: simCap ?? defCap, nw: simNew, sec: simSec ?? defSec };
}
function renderForecast(d) {
  const fc = (d.stats || {}).forecast || [];
  if (!fc.length) return `<div class="card"><div class="empty">no forecast — is the revlog empty?</div></div>`;
  const base = simBaseline(d);
  const maxCap = Math.max(600, Math.ceil((base.steadyDaily + base.backlog * 0.25) / 50) * 50);
  return `<div class="card"><h2>Upcoming 7-day load</h2>${sparkline(fc, "est_minutes")}${forecastTable(fc)}</div>
    <div class="card" id="burndown-card">
      <div class="card-h">
        <h2>Backlog Burn-Down Simulator</h2>
        <div class="ov-pills">
          <button type="button" class="copy-btn sim-preset" data-mins="15">15m Steady</button>
          <button type="button" class="copy-btn sim-preset" data-mins="30">30m Focused</button>
          <button type="button" class="copy-btn sim-preset" data-mins="60">60m Sprint</button>
        </div>
      </div>
      <div class="sim-grid" data-backlog="${base.backlog}" data-steady="${base.steadyDaily.toFixed(2)}">
        <label class="sim-ctrl"><span>Daily review cap: <strong id="sim-cap-val">${base.cap}</strong>/day</span>
          <input type="range" id="sim-cap" min="20" max="${maxCap}" step="10" value="${base.cap}"></label>
        <label class="sim-ctrl"><span>Daily new cards: <strong id="sim-new-val">${base.nw}</strong>/day</span>
          <input type="range" id="sim-new" min="0" max="50" step="5" value="${base.nw}"></label>
        <label class="sim-ctrl"><span>Pace: <strong id="sim-sec-val">${base.sec}</strong>s/card</span>
          <input type="range" id="sim-sec" min="4" max="30" step="1" value="${base.sec}"></label>
      </div>
      <div id="burndown-out">${renderBurndownOutput(base.backlog, base.steadyDaily, base.cap, base.nw, base.sec)}</div>
      <p class="muted" style="margin:8px 0 0;font-size:12px">Overdue queue = ${fmt(base.backlog)} reviews · Steady daily due ≈ ${Math.round(base.steadyDaily)}/day (client-side simulation only; read-only).</p>
    </div>`;
}
function renderLeeches(d) {
  const n = d.nudge || {}, l = n.leeches || [];
  return `<div class="card"><h2>Leech hotspots · ${l.length}</h2>${l.length ? `<div class="tbl-wrap"><table><thead><tr><th>note id</th><th>deck</th><th class="num">lapses</th><th>preview</th><th>cli bridge</th></tr></thead><tbody>` +
    l.map((x) => {
      const cli = `spool-leech-doctor --note ${x.note_id}`;
      return `<tr><td><code class="note-id">${esc(x.note_id)}</code><button type="button" class="copy-btn" data-label="Copy" data-copy="${esc(x.note_id)}" title="Copy Note ID">Copy</button></td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td class="preview muted"><span>${esc(tidy(x.preview))}</span></td><td><button type="button" class="copy-btn" data-label="Copy CLI" data-copy="${esc(cli)}" title="${esc(cli)}">Copy CLI</button></td></tr>`;
    }).join("") + `</tbody></table></div>` : `<div class="empty"><div class="ill-wrap">${ill("empty-leeches", "No leeches detected")}<span>no leeches — nothing is eating the thread ✨</span></div></div>`}
    ${note(`${toolGlyph("t-wrench")} <b>Law 5</b> — leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5). Diagnose &amp; repair: split · re-cue · contrast card · dual-coding · delete via <code>spool-leech-doctor --note &lt;id&gt;</code>.`)}</div>
    <div class="card"><h2>Retention alerts</h2>${alertsTable(n.retention_alerts || [])}</div>`;
}
function renderDrafts(d) {
  const dr = d.drafts || {};
  return `<div class="card"><h2>Draft backlog · ${dr.drafts ?? 0} drafts · ${dr.unsynced_approved ?? 0} approved-unsynced · ${dr.files ?? 0} files</h2>
    ${(dr.top || []).length ? `<div class="tbl-wrap"><table><thead><tr><th>file</th><th class="num">#</th><th>deck</th><th>preview</th><th>actions</th></tr></thead><tbody>` +
      dr.top.map((x) => {
        const cli = `spool-triage ${shellQuote(x.file)}`;
        return `<tr><td>${esc(String(x.file ?? "").split("/").pop())}</td><td class="num">${x.index + 1}</td><td>${esc(x.deck)}</td><td class="preview muted"><span>${esc(tidy(x.preview))}</span></td><td><div class="act-row"><a class="copy-btn" href="${obsidianHref(x.file)}" title="Open in Obsidian">Obsidian</a><button type="button" class="copy-btn" data-label="Copy CLI" data-copy="${esc(cli)}" title="${esc(cli)}">Copy CLI</button></div></td></tr>`;
      }).join("") + `</tbody></table></div>` : `<div class="empty"><div class="ill-wrap">${ill("empty-drafts", "No pending drafts")}<span>inbox clear — no drafts waiting</span></div></div>`}
    ${note(`${toolGlyph("t-triage")} Human approval gate (constitution §1): approve via <code>spool-triage</code> · ${toolGlyph("t-sync")} sync via <code>spool-sync-md</code> — nothing enters Anki without your review.`)}</div>`;
}
function renderDoctor(d) {
  return `<div class="card"><div class="card-h">
    <h2>Health checks</h2>
    <div class="seg" id="doc-filter"><button data-only="0" class="${!doctorIssues ? "on" : ""}">all</button><button data-only="1" class="${doctorIssues ? "on" : ""}">issues only</button></div></div>
    ${doctorTable(d.doctor)}</div>`;
}
function renderLint(d) {
  const li = d.lint || {}, c = li.counts || {}, top = li.top || [];
  const rc = li.rule_counts || {};
  const rules = Object.keys(rc).length ? Object.keys(rc).sort() : [...new Set(top.map((i) => i.rule).filter(Boolean))].sort();
  const ql = lintQuery.trim().toLowerCase();
  const filt = top.filter((x) =>
    (lintSev === "all" || String(x.severity || "").toLowerCase() === lintSev) &&
    (lintRule === "all" || x.rule === lintRule) &&
    (!ql || String(x.message || "").toLowerCase().includes(ql) || String(x.file || "").toLowerCase().includes(ql) || String(x.rule || "").toLowerCase().includes(ql)));
  const totalPages = Math.max(1, Math.ceil(filt.length / LINT_PAGE_SIZE));
  if (lintPage >= totalPages) lintPage = totalPages - 1;
  const pageStart = lintPage * LINT_PAGE_SIZE;
  const pageRows = filt.slice(pageStart, pageStart + LINT_PAGE_SIZE);
  const pager = filt.length > LINT_PAGE_SIZE
    ? `<div class="pager"><span>Showing ${pageStart + 1}–${Math.min(pageStart + LINT_PAGE_SIZE, filt.length)} of ${filt.length}</span><div class="pager-btns"><button type="button" id="lint-prev" class="copy-btn" ${lintPage === 0 ? "disabled" : ""}>Prev</button><span>Page ${lintPage + 1} of ${totalPages}</span><button type="button" id="lint-next" class="copy-btn" ${lintPage + 1 >= totalPages ? "disabled" : ""}>Next</button></div></div>`
    : "";
  return `<div class="card"><h2>Lint · ${c.error ?? 0} errors · ${c.warn ?? 0} warns over ${fmt(li.cards)} cards in ${li.files} files (showing ${filt.length} of ${top.length})</h2>
    <div class="filter-bar">
      <div class="seg" id="lint-sev">${["all", "error", "warn"].map((sv) => `<button data-sev="${sv}" class="${lintSev === sv ? "on" : ""}">${sv}</button>`).join("")}</div>
      <select id="lint-rule" class="search-in" style="min-width:120px" aria-label="Filter by lint rule">
        <option value="all" ${lintRule === "all" ? "selected" : ""}>all rules</option>
        ${rules.map((r) => `<option value="${esc(r)}" ${lintRule === r ? "selected" : ""}>${esc(r)}${rc[r] ? ` (${rc[r]})` : ""}</option>`).join("")}
      </select>
      <input type="search" id="lint-q" class="search-in" placeholder="Filter findings…" value="${esc(lintQuery)}" aria-label="Filter lint findings">
    </div>
    ${pageRows.length ? `<div class="tbl-wrap"><table><thead><tr><th>sev</th><th>rule</th><th>file</th><th class="num">#</th><th>message</th><th>actions</th></tr></thead><tbody>` +
      pageRows.map((x) => {
        const cli = `spool-lint --file ${shellQuote(x.file)}`;
        return `<tr><td class="${esc(x.severity)}">${esc(String(x.severity ?? "").toUpperCase())}</td><td>${esc(x.rule)}</td><td>${esc(String(x.file || "").split("/").pop())}</td><td class="num">${x.index + 1}</td><td class="msg muted">${esc(x.message)}</td><td><div class="act-row"><a class="copy-btn" href="${obsidianHref(x.file)}" title="Open in Obsidian">Obsidian</a><button type="button" class="copy-btn" data-label="Copy CLI" data-copy="${esc(cli)}" title="${esc(cli)}">Copy CLI</button></div></td></tr>`;
      }).join("") + `</tbody></table></div>` + pager : `<div class="empty">clean — no matching findings 🎉</div>`}</div>`;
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
  return `<div class="kpis">${kpi().repeat(6)}</div>` +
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
  const act = document.activeElement;
  const focusId = act && view.contains(act) && act.id ? act.id : "";
  const selStart = focusId && typeof act.selectionStart === "number" ? act.selectionStart : null;
  const selEnd = focusId && typeof act.selectionEnd === "number" ? act.selectionEnd : null;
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
  if (focusId) {
    const target = $(focusId);
    if (target) {
      target.focus();
      if (selStart != null && typeof target.setSelectionRange === "function") {
        target.setSelectionRange(selStart, selEnd ?? selStart);
      }
    }
  }
  // wire per-view filters (re-render on click / input preserving focus)
  document.querySelectorAll("#tier-filter button").forEach((b) => (b.onclick = () => { deckTier = b.dataset.tier; render(); }));
  document.querySelectorAll("#doc-filter button").forEach((b) => (b.onclick = () => { doctorIssues = b.dataset.only === "1"; render(); }));
  document.querySelectorAll("#lint-sev button").forEach((b) => (b.onclick = () => { lintSev = b.dataset.sev; lintPage = 0; render(); }));
  document.querySelectorAll("[data-nav]").forEach((b) => (b.onclick = () => setTab(b.dataset.nav)));
  const ds = $("deck-sort");
  if (ds) ds.onchange = () => { deckSort = ds.value; render(); };
  const dq = $("deck-q");
  if (dq) dq.oninput = () => { deckQuery = dq.value; render(); };
  const lq = $("lint-q");
  if (lq) lq.oninput = () => { lintQuery = lq.value; lintPage = 0; render(); };
  const lr = $("lint-rule");
  if (lr) lr.onchange = () => { lintRule = lr.value; lintPage = 0; render(); };
  const lprev = $("lint-prev");
  if (lprev) lprev.onclick = () => { if (lintPage > 0) { lintPage--; render(); } };
  const lnext = $("lint-next");
  if (lnext) lnext.onclick = () => { lintPage++; render(); };
  document.querySelectorAll("button.copy-btn[data-copy]").forEach((b) => (b.onclick = () => {
    const val = b.dataset.copy || "";
    const origLabel = b.dataset.label || "Copy";
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(val).catch(() => {});
    }
    b.textContent = "Copied";
    setTimeout(() => { b.textContent = origLabel; }, 1200);
  }));
  const simWrap = document.querySelector("#burndown-card .sim-grid");
  if (simWrap) {
    const backlog = Number(simWrap.dataset.backlog || 0);
    const steady = Number(simWrap.dataset.steady || 0);
    const sCap = $("sim-cap"), sNew = $("sim-new"), sSec = $("sim-sec");
    const updateSim = () => {
      simTouched = true;
      simCap = Number(sCap.value); simNew = Number(sNew.value); simSec = Number(sSec.value);
      $("sim-cap-val").textContent = String(simCap);
      $("sim-new-val").textContent = String(simNew);
      $("sim-sec-val").textContent = String(simSec);
      $("burndown-out").innerHTML = renderBurndownOutput(backlog, steady, simCap, simNew, simSec);
    };
    if (sCap) sCap.oninput = updateSim;
    if (sNew) sNew.oninput = updateSim;
    if (sSec) sSec.oninput = updateSim;
    document.querySelectorAll(".sim-preset").forEach((btn) => (btn.onclick = () => {
      const mins = Number(btn.dataset.mins || 30);
      const sec = Number(sSec ? sSec.value : 8) || 8;
      const budgetCards = Math.max(20, Math.round((mins * 60) / sec / 10) * 10);
      if (sCap) sCap.value = String(Math.min(Number(sCap.max || 600), budgetCards));
      if (sNew && mins <= 15) sNew.value = "0";
      updateSim();
    }));
  }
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
function toggleHelp() {
  const dlg = $("help-dlg");
  if (!dlg || typeof dlg.showModal !== "function") return;
  if (dlg.open) dlg.close(); else dlg.showModal();
}
if ($("help-btn")) $("help-btn").onclick = toggleHelp;
if ($("help-close")) $("help-close").onclick = () => $("help-dlg") && $("help-dlg").close();
// REV-001/002: keyboard parity with the TUI — 1..7 tabs, r refresh, ? help; single timer; ignore modifiers/fields.
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const tag = (e.target && e.target.tagName) || "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if (e.key >= "1" && e.key <= "7") { const i = +e.key - 1; if (TABS[i]) setTab(TABS[i][0]); }
  else if (e.key === "r") { if (timer) clearTimeout(timer); poll(true); }
  else if (e.key === "?") { toggleHelp(); }
});
applyTheme();
renderDays();
renderRail();
render();          // first paint: page head + skeleton until /api/data answers
poll();
