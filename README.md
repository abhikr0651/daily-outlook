# Daily Outlook

A static copy of the Daily Outlook dashboard: market figures, charts, news summaries, macro and policy rates, credit, liquidity, funds, metals, bond quotes, treasury quotes, exchange trades and a rule-based ranking.

- `index.html`, `theme.css`, `quotes.css`: the page and its styles
- `runtime.js`, `outlook.js`, `market.js`: drawing, ranking and search
- `pulse.js`: the Macro and rates tab
- `report.js`: the PDF report behind the download button
- `data.json`: the data shown; replace it to update the site

To view it locally, run `python3 -m http.server` in this folder and open http://localhost:8000.

Quotes are indicative. The ranking is a rule-based screen, not investment advice.
