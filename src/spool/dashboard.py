#!/usr/bin/env python3
"""
dashboard.py - `spool-dashboard`: single-port web dashboard for spool.

Zero-dependency (stdlib http.server) counterpart of loom's web dashboard:
serves one inline-HTML page on 127.0.0.1:8090 plus a JSON API (`/api/data`)
backed by dash_data.collect_dashboard (nudge + stats + doctor + lint + drafts).
The page polls /api/data every 10s; all assets are inline so the server is a
single file — a web/ asset dir can be layered on later without changing routes.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)


import argparse
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional

from spool.core.paths import default_paths
from spool.dash_data import build_gateway, collect_dashboard

DEFAULT_PORT = 8090

INDEX_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>spool dashboard</title>
<style>
:root{--bg:#14110f;--panel:#1e1a17;--fg:#e8e2d9;--dim:#9a917f;--accent:#e0a458;--bad:#e06c5b;--ok:#7fb069;--warn:#d9b44a;--line:#332c26}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 ui-monospace,Menlo,monospace}
header{display:flex;gap:16px;align-items:baseline;padding:10px 16px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg)}
header b{color:var(--accent)}header .src{color:var(--dim);font-size:12px}
nav{display:flex;gap:4px;padding:8px 16px;border-bottom:1px solid var(--line);flex-wrap:wrap}
nav button{background:var(--panel);color:var(--dim);border:1px solid var(--line);padding:4px 12px;cursor:pointer;font:inherit;border-radius:4px}
nav button.on{color:var(--fg);border-color:var(--accent)}
main{padding:16px;max-width:1200px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:16px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:10px 12px}
.kpi .v{font-size:24px;color:var(--accent)}.kpi .k{color:var(--dim);font-size:12px}
table{border-collapse:collapse;width:100%;margin-bottom:16px}
th,td{text-align:left;padding:4px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
th{color:var(--dim);font-weight:normal;font-size:12px}
td.num,th.num{text-align:right}
.pill{display:inline-block;padding:0 8px;border-radius:10px;font-size:12px}
.pass,.ok{color:var(--ok)}.warn{color:var(--warn)}.fail,.error{color:var(--bad)}.skip,.info{color:var(--dim)}
.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;min-width:80px}
.bar>i{display:block;height:100%;background:var(--accent)}
.muted{color:var(--dim)}h2{font-size:15px;color:var(--accent);margin:18px 0 8px}
#err{color:var(--bad);padding:8px 16px;display:none}
</style></head><body>
<header><b>◈ spool</b><span id="src" class="src"></span><span id="ts" class="src"></span></header>
<nav id="tabs"></nav><main id="view"></main><div id="err"></div>
<script>
const TABS=[["overview","Overview"],["decks","Decks"],["forecast","Forecast"],["leeches","Leeches"],["drafts","Drafts"],["doctor","Doctor"],["lint","Lint"]];
let data=null,tab="overview";
const $=id=>document.getElementById(id);
function esc(s){return String(s??"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))}
function pct(x){return x==null?"-":(x*100).toFixed(1)+"%"}
function renderTabs(){const n=$("tabs");n.innerHTML="";for(const[id,label]of TABS){const b=document.createElement("button");b.textContent=label;b.className=id===tab?"on":"";b.onclick=()=>{tab=id;renderTabs();render()};n.appendChild(b)}}
function kpi(k,v){return `<div class="kpi"><div class="v">${v}</div><div class="k">${k}</div></div>`}
function render(){
 if(!data)return;const v=$("view");const d=data;
 $("src").textContent=`source: ${d.source} · scheduler: ${d.scheduler}`;
 $("ts").textContent=new Date(d.generated_at*1000).toLocaleTimeString();
 if(tab==="overview"){
  const n=d.nudge||{},s=d.stats||{},dr=d.drafts||{},dc=(d.doctor&&d.doctor.counts)||{},li=(d.lint&&d.lint.counts)||{};
  v.innerHTML=`<div class="kpis">`+kpi("due now",n.due??"-")+kpi("new",s.new_now??"-")+kpi("cards",s.total_cards??"-")+kpi("drafts",dr.drafts??0)+kpi("leeches",(n.leeches||[]).length)+kpi("doctor fail",dc.fail??0)+kpi("lint err/warn",(li.error??0)+"/"+(li.warn??0))+`</div>`
   +`<h2>retention vs tier target (top decks by reviews)</h2>`+deckTable((s.deck_retention||[]).slice(0,12))
   +`<h2>doctor</h2>`+doctorTable(d.doctor)
   +`<h2>forecast</h2>`+forecastTable(s.forecast||[]);
 }else if(tab==="decks"){v.innerHTML=`<h2>all decks (${d.stats.deck_retention_total??"?"})</h2>`+deckTable(d.stats.deck_retention||[])}
 else if(tab==="forecast"){v.innerHTML=`<h2>workload forecast</h2>`+forecastTable(d.stats.forecast||[])}
 else if(tab==="leeches"){const l=(d.nudge&&d.nudge.leeches)||[];v.innerHTML=`<h2>leech hotspots (${l.length})</h2><table><tr><th>note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr>`+l.map(x=>`<tr><td class="num">${x.note_id}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><h2>retention alerts</h2>`+alertsTable(d.nudge.retention_alerts||[])}
 else if(tab==="drafts"){const dr=d.drafts||{};v.innerHTML=`<h2>draft backlog: ${dr.drafts??0} drafts · ${dr.unsynced_approved??0} approved-unsynced · ${dr.files??0} files</h2><table><tr><th>file</th><th>#</th><th>deck</th><th>preview</th></tr>`+(dr.top||[]).map(x=>`<tr><td>${esc(x.file.split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.deck)}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">approve via anki-triage · sync via anki-sync-md</p>`}
 else if(tab==="doctor"){v.innerHTML=`<h2>health checks</h2>`+doctorTable(d.doctor)}
 else if(tab==="lint"){const li=d.lint||{};v.innerHTML=`<h2>lint: ${li.counts.error??0} errors · ${li.counts.warn??0} warns over ${li.cards??0} cards</h2><table><tr><th>sev</th><th>rule</th><th>file</th><th>#</th><th>message</th></tr>`+(li.top||[]).map(x=>`<tr><td class="${x.severity}">${x.severity.toUpperCase()}</td><td>${x.rule}</td><td>${esc((x.file||"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.message)}</td></tr>`).join("")+`</table>`}
}
function deckTable(rows){return `<table><tr><th>deck</th><th>tier</th><th class="num">target</th><th class="num">reviews</th><th class="num">retention</th><th></th><th class="num">again</th><th class="num">due</th></tr>`+rows.map(r=>{const diff=r.target_retention!=null&&r.reviews>=20?r.retention-r.target_retention:null;const cls=diff==null?"":diff<-0.05?"fail":diff>0.02?"ok":"";return `<tr><td>${esc(r.deck)}</td><td class="muted">${esc(r.tier??"")}</td><td class="num">${r.target_retention!=null?pct(r.target_retention):"-"}</td><td class="num">${r.reviews}</td><td class="num ${cls}">${r.reviews?pct(r.retention):"-"}</td><td><div class="bar"><i style="width:${r.reviews?Math.round(r.retention*100):0}%"></i></div></td><td class="num">${r.reviews?pct(r.again_rate):"-"}</td><td class="num">${r.due_now}</td></tr>`}).join("")+`</table>`}
function forecastTable(fc){return `<table><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est min</th><th></th></tr>`+fc.map(f=>{const mx=Math.max(...fc.map(x=>x.due_reviews+x.due_new),1);return `<tr><td>${f.day_offset===0?"today":"+"+f.day_offset+"d"}</td><td class="num">${f.due_reviews}</td><td class="num">${f.due_new}</td><td class="num">${Math.round(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round((f.due_reviews+f.due_new)/mx*100)}%"></i></div></td></tr>`}).join("")+`</table>`}
function alertsTable(al){if(!al.length)return `<p class="muted">none</p>`;return `<table><tr><th>deck</th><th class="num">retention</th><th class="num">target</th><th class="num">reviews</th></tr>`+al.map(a=>`<tr><td>${esc(a.deck)}</td><td class="num fail">${pct(a.retention)}</td><td class="num">${pct(a.target)}</td><td class="num">${a.reviews}</td></tr>`).join("")+`</table>`}
function doctorTable(doc){if(!doc||!doc.results)return `<p class="muted">unavailable</p>`;const c=doc.counts||{};return `<p class="muted">PASS ${c.pass??0} · WARN ${c.warn??0} · FAIL ${c.fail??0} · SKIP ${c.skip??0}</p><table><tr><th>status</th><th>check</th><th>detail</th></tr>`+doc.results.map(r=>`<tr><td class="${r.status}">${r.status.toUpperCase()}</td><td>${esc(r.check_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")+`</table>`}
async function poll(){try{const r=await fetch("/api/data?days="+(new URLSearchParams(location.search).get("days")||30));data=await r.json();$("err").style.display="none";render()}catch(e){$("err").style.display="block";$("err").textContent="fetch failed: "+e}setTimeout(poll,10000)}
renderTabs();poll();
</script></body></html>"""


def make_handler(days: int):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def _json(self, obj: Any, code: int = 200) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path == "/" or self.path.startswith("/index"):
                body = INDEX_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path.startswith("/api/health"):
                self._json({"ok": True})
            elif self.path.startswith("/api/data"):
                gw = build_gateway()
                self._json(collect_dashboard(gw, default_paths(), days=days))
            else:
                self._json({"error": "not found"}, 404)

    return Handler


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-dashboard",
        description="Single-port web dashboard for spool (stdlib http.server; loom-style).",
    )
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--days", type=int, default=30, help="revlog window for stats (default 30)")
    p.add_argument("--once", action="store_true", help="serve one /api/data request then exit (testing)")
    return p


def main(argv: Optional[list] = None) -> int:
    args = build_parser().parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(args.days))
    print(f"spool-dashboard on http://{args.host}:{args.port} (Ctrl-C to stop)", flush=True)
    try:
        if args.once:
            server.handle_request()
        else:
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
