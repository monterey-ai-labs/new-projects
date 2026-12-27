# Hindsight in Python

Describe a kind of company in one line and see how those stocks did, month by month since 2010.

```bash
cd hindsight/python
uv run python -m hindsight "ceo.founder and ceo.age_at_founding < 24 and tech and employees > 80 and cash / market_cap > 10%"
```

The first run unpacks the data that comes with the project, so there's nothing to download and no account to make. In a notebook:

```python
from hindsight import test, market
out = test("rank(operating_cash / assets) > 0.9 with(rebalance = quarterly, weight = market_cap)")
out["stats"], out.now()                                   # the numbers, and the tickers that match today
market().db.sql("from panel where ticker = 'AAPL'")       # the whole table is there in DuckDB too
```

## The language

It borrows Bloomberg's shape, `get(...) for(...) with(...)`, but a bare condition is enough.

| Write | To get |
|---|---|
| `and` `or` `not` `between 1 and 5` `in ('Energy', 'Utilities')` | conditions |
| `10%` `50bp` `500M` `2B` | numbers |
| `rank(x)` `rank(x, sector)` | where a company stands that month, from 0 to 1 |
| `lag(x, 12)` `change(x, 12)` | the value 12 months ago, and growth since |
| `known(x)` `or_zero(x)` `name_has('bank')` `abs` `log` `min` `max` | the rest |
| `with(from = 2015, to = 2020-06, rebalance = yearly, weight = market_cap, top = 50, by = cash / market_cap, cost = 0.5%)` | how it's held |

`python -m hindsight fields` lists the fields. A value nobody recorded counts as unknown, and unknown never matches.

## What keeps it honest

- **Dead companies stay in.** Most free price data drops them, which makes almost any idea look good.
- **Nothing from the future.** Every number counts from the day after it was filed, and only if that was before the price you'd have bought at.
- **Costs are charged** on everything that changes hands, 0.2% unless you say otherwise.
- **It compares like with like.** Small companies move differently from giants, so the test is against others of the same size.
- **It counts your tries.** Each one goes in `tries.jsonl`. The best of 20 useless ideas scores about 1.9 by luck, so the bar rises as you go.

`ideas.py` holds twenty ideas and the rules for passing, both written before any were run. `judge.py` marks them, `report.py` compares them with the S&P 500.

## Why build this when Bloomberg exists

I compared about 40 tools in December 2026. None documents the founder question above as built-in filters. Backtesters lack the people, and people databases lack the returns.

| | Can it answer the founder question? | Price for one person |
|---|---|---|
| [Portfolio123](https://www.portfolio123.com) | Partly. The best one to buy: 4,300+ factors, dead companies, costs. You'd import the CEO facts yourself | $300 to $2,400 a year |
| [QuantConnect](https://www.quantconnect.com) | Partly. Python, dead companies, headcount and founding year. No CEO age or gender | Free, or $74 a month |
| Bloomberg (BQL, EQS) | Partly, unconfirmed. Its field list needs a login | Not published |
| WRDS with ExecuComp | Partly. CEO age and gender by year, but only about the largest 1,500 companies | Through a university |
| [Diffbot](https://www.diffbot.com), Wikidata | Only the people half | $299 a month, and free |
| [Composer](https://www.composer.trade), FactorBench | No people data found | $40 a month, and free to $99 |

**DuckDB** does the work here because it was quickest or close to it on tables ten times this size, needs no server, and reads the files directly. Backtest libraries such as vectorbt, zipline and bt expect a fixed set of stocks with daily prices. A screen that returns 0 to 3,000 companies a month fits them badly, so that part is about 100 lines written for the job.

For cleaner prices, [Sharadar](https://sharadar.com/subscribe) ($499 a year) covers living and dead companies and could replace step 1 of the build.

## Rebuild the data

```bash
mkdir work && cd work
uv run --project .. python ../build/all.py     # downloads about 2.5 GB, needs about 3 GB free, takes a while
uv run --project .. python ../build/check.py   # compares it with Yahoo and Ken French's library
```

| What | From | Terms |
|---|---|---|
| Prices, dead companies included | SEC fails-to-deliver files, [copied by XOOMAR](https://huggingface.co/datasets/XOOMAR/sec-fails-to-deliver) | Public domain |
| Financials with filing dates | SEC XBRL, [copied by DenyTranDFW](https://huggingface.co/datasets/DenyTranDFW/edgar_xbrl_companyfacts) | Public domain |
| Insider trades, tickers by date, CEOs | SEC Form 4, [by ZipLime](https://huggingface.co/datasets/ZipLime/insider-trading) | Apache 2.0 |
| Founders, headcounts, founding years, some CEO ages | Annual reports from 2010, 2014, 2018 and 2020, [EDGAR-CORPUS](https://huggingface.co/datasets/eloukas/edgar-corpus) | Apache 2.0 |
| CEO tenures | [Chief Index](https://doi.org/10.5281/zenodo.24875417), A. Weiskopf | CC BY 4.0 |
| Officers, headcount today, splits, dividends | Yahoo Finance, [by defeatbeta](https://huggingface.co/datasets/defeatbeta/yahoo-finance-data) | ODC-BY |
| Founding years | [Jay Ritter's IPO list](https://site.warrington.ufl.edu/ritter/ipo-data/) | Free with citation |
| Industry codes, names | SEC, [by open-edgar-sec](https://huggingface.co/datasets/open-edgar-sec/filing-catalog) | Public domain |
| Founders, birth dates | [Wikidata](https://www.wikidata.org) | CC0 |
| Portfolios since 1963 | [Ken French's data library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) | Free |

## Known weak spots

- Prices are month-end closes from files that skip some days, so a single stock in a single month can be off. Averages over many stocks are not.
- Companies that shrank to nothing off-exchange are given a 30% loss at the end if they were already under $1. The true loss is often larger.
- CEO ages are known for about a third of company-months, and mostly for companies still around, so treat questions about age as a hint. Founders are covered evenly up to 2020 and less so after.
- Headcount between reports is estimated from costs.
- US-listed companies only, from $50 million in size and $1 a share unless you say `with(universe = true)`.

`pytest` runs the browser version and this one side by side on made-up data. They were written separately, and have to agree on every return.
