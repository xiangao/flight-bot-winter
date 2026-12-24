# flight-bot-winter

Separate one-time search bot (2026-12-24). Scraper files `code/gflights.py`,
`code/gflights_searcher.py`, `code/browser.py` are copied from `../flight-bot`
(unchanged except `browser.py`: env `WINTERBOT_WORKER=i` gives worker i its own CDP
port 9240+i, profile `~/.cache/chrome-winterbot-i`, Xvfb display :60+i, so runs never
collide with flight-bot (9224, :51) or jal-bot (9223, :50)). Each worker closes its
Chrome via CDP `Browser.close` and stops its Xvfb on exit.

- Fare price is Google's round-trip total; airline/stops/layover describe leg 1 only.
  The stop limit on the return leg is enforced by the per-leg filter in the deep link.
- Turkish Airlines excluded, as in flight-bot.
- Price page: `code/page.py` writes `site/index.html` (CSS and link builder copied from
  flight-bot `html_writer.py`); `run.py --summary` rebuilds it. Pages deploys `site/` from
  main via Actions (build_type workflow) -> https://xiangao.github.io/flight-bot-winter/.
- Long runs: `systemd-run --user --unit=flight-bot-winter --collect -p MemoryMax=10G ...`.
- 2026-12-24 result: no BOS-PVG nonstop on sale for Jan-Feb 2027; Hainan BOS-PEK
  nonstop on 52 of 118 date pairs.
