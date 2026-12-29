# Daily Outlook

Indian and global market figures, policy and credit rates, liquidity, funds, metals and headlines: https://abhikr0651.github.io/daily-outlook/

The site updates itself through `.github/workflows/refresh.yml`, about every 20 minutes on weekdays from morning to night, and three times a day at weekends. GitHub may start a run late.

- `refresh/collect.py`, `refresh/radar.py`, `refresh/credit.py`: collect the figures from public sources
- `refresh/news.py`: headlines, outlook and policy notes
- `refresh/build.py`: checks the figures and writes `data.json`
- `refresh/cache`: history needed for changes over time, holidays and central bank calendars (add the new year's dates each December)
- `index.html`, `theme.css`, `quotes.css`, `runtime.js`, `outlook.js`, `pulse.js`, `tabs.js`: the page
- `report.js`: the PDF report

Figures are indicative and may be delayed. Nothing here is investment advice.
