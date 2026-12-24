"""flight-bot-winter: one-time Google Flights scrape, BOS <-> China, Jan-Feb 2027.

    python run.py            # launch all workers, wait, then summarize
    python run.py --worker i # internal: worker i of N, appends to data/raw_w{i}.csv
    python run.py --summary  # rebuild output/ from data/raw_w*.csv

Resumable: a worker skips (dest, dep, stay, max_stops) tasks already in its CSV.
"""
import csv
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

BASE = Path(__file__).parent
CFG = yaml.safe_load(open(BASE / "config" / "search.yaml"))
FIELDS = ["dest", "dep", "ret", "stay", "max_stops", "status", "price", "airline",
          "stops_leg1", "dep_time", "arr_time", "duration_min", "layover_airport",
          "n_options", "scraped_at"]


def tasks():
    d0 = date.fromisoformat(CFG["depart_start"])
    d1 = date.fromisoformat(CFG["depart_end"])
    out = []
    for ms in CFG["max_stops"]:
        for dest in CFG["destinations"]:
            d = d0
            while d <= d1:
                for stay in CFG["stays"]:
                    out.append((dest, d.isoformat(), stay, ms))
                d += timedelta(days=1)
    return out


def worker(i: int, n: int) -> None:
    os.environ["WINTERBOT_WORKER"] = str(i)
    from code.browser import launch_browser, _XVFB_PROC  # noqa: F401
    import code.browser as cb
    from code.gflights import SEAT
    from code.gflights_searcher import search_all_options

    path = BASE / "data" / f"raw_w{i}.csv"
    done = set()
    if path.exists():
        with open(path) as f:
            for r in csv.DictReader(f):
                if r["status"] != "error":
                    done.add((r["dest"], r["dep"], int(r["stay"]), int(r["max_stops"])))
    mine = [t for k, t in enumerate(tasks()) if k % n == i and t not in done]
    new = not path.exists()
    f = open(path, "a", newline="")
    w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader()
    seat = SEAT[CFG["cabin"]]
    excl = set(CFG.get("excluded_airlines", []))
    pw, browser, page = launch_browser()
    try:
        for k, (dest, dep, stay, ms) in enumerate(mine):
            ret = (date.fromisoformat(dep) + timedelta(days=stay)).isoformat()
            legs = [(CFG["origin"], dest, dep), (dest, CFG["origin"], ret)]
            row = dict(dest=dest, dep=dep, ret=ret, stay=stay, max_stops=ms,
                       scraped_at=datetime.now().isoformat(timespec="seconds"))
            try:
                opts = [o for o in search_all_options(page, legs, seat, CFG["adults"], max_stops=ms)
                        if o["airline"] not in excl]
                row["n_options"] = len(opts)
                if opts:
                    b = min(opts, key=lambda o: o["price"])
                    row.update(status="ok", price=b["price"], airline=b["airline"],
                               stops_leg1=b["stops"], dep_time=b["dep_time"],
                               arr_time=b["arr_time"], duration_min=b.get("duration_min"),
                               layover_airport=b.get("layover_airport"))
                else:
                    row["status"] = "empty"
            except Exception as e:
                row.update(status="error", airline=str(e)[:200])
            w.writerow(row); f.flush()
            print(f"[w{i}] {k+1}/{len(mine)} {dest} {dep}+{stay} ms{ms}: "
                  f"{row['status']} {row.get('price', '')}", flush=True)
    finally:
        f.close()
        try:
            browser.new_browser_cdp_session().send("Browser.close")
        except Exception:
            pass
        pw.stop()
        if cb._XVFB_PROC is not None:
            cb._XVFB_PROC.terminate()


def summary() -> None:
    rows = []
    for p in sorted((BASE / "data").glob("raw_w*.csv")):
        rows += list(csv.DictReader(open(p)))
    # keep the latest record per task
    latest = {}
    for r in sorted(rows, key=lambda r: r["scraped_at"]):
        latest[(r["dest"], r["dep"], r["stay"], r["max_stops"])] = r
    rows = list(latest.values())
    with open(BASE / "data" / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["max_stops"], r["dest"], r["dep"], int(r["stay"]))))
    ok = [r for r in rows if r["status"] == "ok"]
    status = {s: sum(r["status"] == s for r in rows) for s in ("ok", "empty", "error")}
    lines = [f"BOS <-> China round trips, depart {CFG['depart_start']} - {CFG['depart_end']}, "
             f"stay {CFG['stays']} days. Tasks: {len(rows)}/{len(tasks())} {status}", ""]
    for ms, lab in (("0", "Nonstop both ways"), ("1", "At most 1 stop each way")):
        lines.append(f"== {lab} ==")
        for dest in CFG["destinations"]:
            rr = sorted((r for r in ok if r["dest"] == dest and r["max_stops"] == ms),
                        key=lambda r: float(r["price"]))
            if not rr:
                lines.append(f"{dest}: no fares"); continue
            lo = float(rr[0]["price"])
            lines.append(f"{dest}: min ${lo:,.0f}, median ${float(rr[len(rr)//2]['price']):,.0f}, "
                         f"{len(rr)} priced date pairs; {sum(float(r['price']) == lo for r in rr)} tie at min")
            for r in rr[:8]:
                lines.append(f"   ${float(r['price']):>6,.0f}  {r['dep']} -> {r['ret']} ({r['stay']}d)  "
                             f"{r['airline']} [{r['stops_leg1']}{', via ' + r['layover_airport'] if r['layover_airport'] else ''}]")
        lines.append("")
    (BASE / "output" / "summary.txt").write_text("\n".join(lines))
    from code.page import write_page
    write_page()
    print("\n".join(lines))


if __name__ == "__main__":
    if "--worker" in sys.argv:
        worker(int(sys.argv[sys.argv.index("--worker") + 1]), CFG["workers"])
    elif "--summary" in sys.argv:
        summary()
    else:
        n = CFG["workers"]
        procs = [subprocess.Popen([sys.executable, __file__, "--worker", str(i)],
                                  stdout=open(BASE / "output" / f"worker{i}.log", "a"),
                                  stderr=subprocess.STDOUT) for i in range(n)]
        for p in procs:
            p.wait()
        summary()
