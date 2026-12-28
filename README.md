# Daily Outlook

Market figures, charts, headlines, macro and policy rates, credit, liquidity, funds and metals, at https://abhikr0651.github.io/daily-outlook/

## How it updates

`.github/workflows/refresh.yml` runs on GitHub's servers every day at about 8:17 am India time, and on weekdays also at about 1:17 pm, 6:47 pm and 9:47 pm. GitHub can start scheduled runs late. To run it by hand, open **Actions → Refresh the site → Run workflow**.

1. `refresh/collect.py`: indices, yields, currencies, auctions, inflation and headlines
2. `refresh/radar.py` and `refresh/credit.py`: policy rates, credit yields worked out from trades, liquidity, funds and metals
3. `refresh/news.py`: picks the headlines and writes the outlook sentences from the figures, without AI
4. `refresh/build.py`: writes `data.json`, or stops and leaves the site as it was if too much is missing

`refresh/cache` holds the history needed for changes over time. Once a year, add the new central bank dates to `refresh/cache/banks.json` and foreign market holidays to `SHUT` in `refresh/collect.py`; the run's log says when they run out.

## The page

- `index.html`, `theme.css`, `quotes.css`: the page and its styles
- `runtime.js`, `outlook.js`, `tabs.js`: loading, drawing and switching tabs
- `pulse.js`: the Macro and rates tab
- `report.js`: the PDF report behind the download button

To view it locally, run `python3 -m http.server` in this folder and open http://localhost:8000.

Figures are indicative. Nothing here is investment advice.
