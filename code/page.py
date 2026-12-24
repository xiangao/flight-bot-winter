"""Render site/index.html from data/results.csv in flight-bot-site's style.

_CSS and _gflights_link are copied from ../flight-bot/code/html_writer.py.
One card per destination: two panels (nonstop both ways, at most 1 stop each
way) with the cheapest fare, then a table per filter listing every searched
date pair, cheapest first.
"""
import csv
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import quote_plus

BASE = Path(__file__).resolve().parent.parent
NAMES = {"HKG": "Hong Kong", "PEK": "Beijing", "PVG": "Shanghai"}
LABEL = {"0": "Nonstop both ways", "1": "At most 1 stop each way"}

_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
       background: #f0f4fa; color: #222; padding: 24px; }
h1 { font-size: 1.3rem; font-weight: 600; margin-bottom: 4px; }
.meta { font-size: 0.85rem; color: #666; margin-bottom: 28px; }

/* ── Card ──────────────────────────────────────────── */
.card { background: #fff; border-radius: 10px;
        box-shadow: 0 1px 4px rgba(0,0,0,.09); margin-bottom: 24px; overflow: hidden; }
.card-header { padding: 16px 20px 12px;
               border-bottom: 1px solid #f1f5f9; }
.route-name { font-size: 0.8rem; font-weight: 700; text-transform: uppercase;
              letter-spacing: 0.07em; color: #64748b; }
.card-body { padding: 16px 20px 20px; }

/* ── Two-column panel grid ─────────────────────────── */
.panels { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 640px) { .panels { grid-template-columns: 1fr; } }

.panel { border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 16px; }
.panel.alert  { border-color: #86efac; background: #f0fdf4; }
.panel.stale  { border-color: #fde68a; background: #fffbeb; }
.panel.empty  { border-color: #e2e8f0; background: #f8fafc; }
.panel-stop   { font-size: 0.72rem; font-weight: 700; text-transform: uppercase;
                letter-spacing: 0.08em; color: #94a3b8; margin-bottom: 8px; }

/* ── Price ─────────────────────────────────────────── */
.price-row  { display: flex; align-items: baseline; gap: 8px; margin-bottom: 4px; }
.price      { font-size: 1.9rem; font-weight: 700; color: #111; }
.badge      { font-size: 0.72rem; border-radius: 4px; padding: 2px 7px; font-weight: 600; }
.badge-alert { background: #dcfce7; color: #15803d; }
.badge-stale { background: #fef3c7; color: #92400e; }
.dates      { font-size: 0.85rem; color: #64748b; margin-bottom: 12px; }

/* ── Segment timeline ──────────────────────────────── */
.leg { margin-top: 10px; }
.leg-header { font-size: 0.72rem; font-weight: 600; text-transform: uppercase;
              letter-spacing: 0.06em; color: #94a3b8; margin-bottom: 6px; }
.seg { display: flex; flex-direction: column; gap: 2px; padding: 8px 10px;
       background: #f8fafc; border-radius: 6px; margin-bottom: 4px; }
.seg-airports { font-size: 1.0rem; font-weight: 600; color: #1e293b; }
.seg-times    { font-size: 0.82rem; color: #475569; }
.seg-meta     { font-size: 0.78rem; color: #94a3b8; }
.layover      { font-size: 0.78rem; color: #f59e0b; font-weight: 600;
                padding: 3px 0 3px 10px; }

/* ── History table ─────────────────────────────────── */
h3 { font-size: 0.78rem; font-weight: 600; color: #64748b; text-transform: uppercase;
     letter-spacing: 0.05em; margin: 20px 0 8px;
     border-top: 1px solid #e2e8f0; padding-top: 14px; }
table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
th { text-align: left; color: #94a3b8; font-weight: 500;
     padding: 4px 8px 6px; border-bottom: 1px solid #e2e8f0; }
td { padding: 5px 8px; border-bottom: 1px solid #f1f5f9; color: #475569; }
td.price-cell { font-weight: 600; color: #111; }
td.low        { color: #16a34a; font-weight: 700; }
td.empty      { color: #cbd5e1; }
td.dates-cell { white-space: nowrap; }
td.leg-cell   { white-space: nowrap; color: #475569; }
.hist-wrap    { overflow-x: auto; }
table a       { color: #2563eb; text-decoration: none; font-weight: 600; }
table a:hover { text-decoration: underline; }
.disclaimer   { font-size: 0.8rem; line-height: 1.5; color: #64748b;
                max-width: 760px; margin: 8px auto 0; padding-top: 12px; }
"""


def _gflights_link(origin: str, dest: str, departure: str, ret: str, nonstop: bool = False) -> str:
    q = f"{'Nonstop flights' if nonstop else 'Flights'} from {origin} to {dest} on {departure}"
    if ret:
        q += f" returning {ret}"
    return "https://www.google.com/travel/flights?q=" + quote_plus(q)


def _dur(m) -> str:
    if not m:
        return ""
    h, mm = divmod(int(float(m)), 60)
    return f"{h}h {mm:02d}m" if mm else f"{h}h"


def _short(d: str) -> str:
    return datetime.fromisoformat(d).strftime("%a %b %d")


def _detail(r: dict) -> str:
    s = f"{escape(r['airline'])} · {escape(r['stops_leg1'])}"
    if r["dep_time"]:
        s += f" · BOS {escape(r['dep_time'])} → {escape(r['arr_time'])}"
    if r["duration_min"]:
        s += f" · {_dur(r['duration_min'])}"
    if r["layover_airport"]:
        s += f" · via {escape(r['layover_airport'])}"
    return s


def _panel(ms: str, rows: list[dict]) -> str:
    label = LABEL[ms]
    if not rows:
        return f"""<div class="panel empty">
  <div class="panel-stop">{label}</div>
  <p style="color:#94a3b8;font-size:0.85rem;margin-top:8px">No fare on sale for any searched date</p>
</div>"""
    lo = float(rows[0]["price"])
    ties = [r for r in rows if float(r["price"]) == lo]
    b = rows[0]
    more = f'<span class="badge badge-alert">{len(ties)} date pairs at this price</span>' if len(ties) > 1 else ""
    median = float(rows[len(rows) // 2]["price"])
    return f"""<div class="panel alert">
  <div class="panel-stop">{label}</div>
  <div class="price-row"><span class="price">${lo:,.0f}</span>{more}</div>
  <div class="dates">{_short(b['dep'])} → {_short(b['ret'])} ({b['stay']} days)</div>
  <div class="leg"><div class="seg"><div class="seg-meta">Outbound: {_detail(b)}</div></div></div>
  <div class="dates" style="margin-top:8px">{len(rows)} priced date pairs · median ${median:,.0f}</div>
</div>"""


def _table(ms: str, rows: list[dict], dest: str) -> str:
    if not rows:
        return ""
    lo = float(rows[0]["price"])
    out = [f"<h3>{LABEL[ms]} — all searched dates, cheapest first</h3>",
           '<div class="hist-wrap"><table><tr><th>Outbound</th><th>Return</th><th>Stay</th>'
           "<th>Price</th><th>Outbound flight</th><th></th></tr>"]
    for r in rows:
        p = float(r["price"])
        link = _gflights_link("BOS", dest, r["dep"], r["ret"], nonstop=ms == "0")
        out.append(
            f"<tr><td class=\"dates-cell\">{_short(r['dep'])}</td>"
            f"<td class=\"dates-cell\">{_short(r['ret'])}</td><td>{r['stay']}d</td>"
            f"<td class=\"{'low' if p == lo else 'price-cell'}\">${p:,.0f}</td>"
            f"<td class=\"leg-cell\">{_detail(r)}</td>"
            f"<td><a href=\"{link}\" target=\"_blank\" rel=\"noopener\">Search ↗</a></td></tr>")
    out.append("</table></div>")
    return "\n".join(out)


def write_page() -> Path:
    rows = list(csv.DictReader(open(BASE / "data" / "results.csv")))
    stamps = sorted(r["scraped_at"] for r in rows)
    ok = [r for r in rows if r["status"] == "ok"]
    cards = []
    for dest in ("HKG", "PEK", "PVG"):
        by = {ms: sorted((r for r in ok if r["dest"] == dest and r["max_stops"] == ms),
                         key=lambda r: (float(r["price"]), r["dep"], int(r["stay"])))
              for ms in ("0", "1")}
        cards.append(f"""<div class="card">
  <div class="card-header"><div class="route-name">BOS ↔ {NAMES[dest]} ({dest})</div></div>
  <div class="card-body">
    <div class="panels">
      {_panel("0", by["0"])}
      {_panel("1", by["1"])}
    </div>
    {_table("0", by["0"], dest)}
    {_table("1", by["1"], dest)}
  </div>
</div>""")
    t0 = datetime.fromisoformat(stamps[0]).strftime("%Y-%m-%d %H:%M")
    t1 = datetime.fromisoformat(stamps[-1]).strftime("%H:%M")
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Boston–China Flight Prices, Jan–Feb 2027</title>
<style>{_CSS}</style>
</head>
<body>
<h1>Boston–China Round Trips, Jan–Feb 2027</h1>
<p class="meta">Departures every day Jan 1 – Feb 28 2027, stays of 14 or 21 days, economy, 1 adult.
Searched {t0}–{t1} ({len(ok)} priced of {len(rows)} searches).</p>
{chr(10).join(cards)}
<p class="disclaimer">Prices are Google Flights round-trip totals, scraped once. Each date pair was
searched twice with Google's per-leg stop filter: nonstop in both directions, and at most one stop
in each direction. Airline, times, duration and layover describe the outbound flight only. Turkish
Airlines is excluded. The <b>Search&nbsp;↗</b> link opens a fresh Google Flights search for the same
dates; its price can differ, so confirm on the airline's own site before booking.</p>
</body>
</html>"""
    path = BASE / "site" / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html)
    return path


if __name__ == "__main__":
    print(write_page())
