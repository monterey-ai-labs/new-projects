# 20 stock ideas against the S&P 500

I wrote down 20 reasons a stock might beat the market, and what would count as winning, before testing any of them on 8,038 US companies, about half of which have since disappeared. Two passed and beat the S&P 500: companies whose heavy research spending hides what they earn, and founders who run their company without issuing more shares. A third came close. See how often each one won from every start year, how it did over 20 years where there's a record that long, and what it would hold today.

## What came out

| | A year, equal amounts | By size | S&P 500 | Ten-year stretches won |
|---|---|---|---|---|
| Research counted as a loss | 16.4% | 17.2% | 14.2% | 96%, and 80% by size |
| Founders who don't print shares | 15.5% | 18.2% | 13.7% | 100%, and 93% by size |
| Cash box with a heartbeat (close) | 14.7% | 17.3% | 14.2% | 30%, and 61% by size |

After costs, with dividends, from 2010 or 2011 to November 2026. In equal amounts, most of these leads were earned before 2022. What failed is just as useful: insiders buying together, a CEO buying after a crash, and young founders all lost to the index or were down to luck. Companies that had just done a reverse split lost 3.6% a year while the index made 14.2%.

This is research, not investment advice.

## Test your own idea

Open [the question page](ask/), or use Python:

```bash
cd python
uv run python -m hindsight "ceo.founder and shares_change < 1% and operating_cash > 0"
```

[python/README.md](python/README.md) covers the language, the data and its weak spots, how it compares with Bloomberg and other tools, and how to rebuild everything.

## Changing it

- `app.js`, `charts.js` and `style.css` draw `results.json`. No build step.
- `python/ideas.py` has the ideas and the rules for passing. `python/words.py` has the page's text.
- `ask/` is the question page. Its `engine.js` runs in the browser and is checked against the Python version by `python/tests`.
