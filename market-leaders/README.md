# Chips or gold?

Switching from chip stocks to gold after a 10% slide turned $10,000 into $501,702 in a 20-year backtest. The S&P 500 reached $77,381 with dividends. The rule beat it in 143 of 181 five-year periods and still lost 34% at its worst. Compare it with two stock-picking rules selected from 6,310 tests.

## What the chart shows

Change the strategy in the title, choose a period, then drag or use the arrow keys to read both balances. Open December picks to see what the rule held and the full trade history. Win rates count overlapping windows starting each month. The December 1, 2026 targets use the November 30 close. No December gain or loss enters the results.

| Simulated from Dec 1, 2006 to Dec 1, 2026 | Final $10,000 | Annual return | Worst daily drawdown | 1Y wins | 3Y wins | 5Y wins | 10Y wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| Chips or gold | $501,702 | 21.62% | −34.3% | 167/229 | 163/205 | 143/181 | 121/121 |
| One stock or gold | $857,011 | 24.92% | −48.5% | 147/229 | 158/205 | 155/181 | 118/121 |
| Three market leaders | $210,818 | 16.46% | −40.5% | 152/229 | 183/205 | 166/181 | 121/121 |
| S&P 500 Total Return | $77,381 | 10.77% | −55.3% | | | | |

The three rules illustrate a trade-off. The first was less sensitive to a small execution delay. The second earned the most of these three, with a lot riding on NVIDIA. The third won the most five-year windows and spread its bets across three stocks.

## What would actually have been held?

1. **Chips or gold**. Compare the adjusted month-end close of [SOXX](https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf) to the highest of the last nine month-end closes, including this one. If the decline reaches 10%, switch to [GLD](https://www.ssga.com/us/en/intermediary/etfs/spdr-gold-shares-gld). Move back when the decline shrinks below 10%. December’s position was GLD.
2. **One stock or gold**. Each quarter rank the top 15 reported holdings by nine-month total return. Apply the same 10% test to the winner. AMD led but was 30.1% below its high, so the December position was GLD.
3. **Three market leaders**. From the five largest reported positions, take the three closest to their one-year highs. Measure at 13 month-ends including both endpoints. Break ties by position size. Reset to equal weights quarterly. Apple, Amazon and Microsoft qualified for December.

The stock universe uses reported position values in [Vanguard filings](research/filings.csv), not present-day market caps. The source changes from Vanguard Group 13F to Vanguard Total Stock Market Index Fund N-PORT at September 2019. Read the most recent portfolio filed before trading day. If a filing arrives on trade day, keep using the previous public report. The [frozen ranks](research/held.json) use current ticker labels for historical companies. Drop a second Alphabet class after taking the top positions and require sufficient price history. Positions can differ from the largest companies by capitalization.

Three early observations used reconciled manager lines for Exxon and General Electric, as described in [Stockroom’s source notes](https://github.com/monterey-ai-labs/stockroom-history/blob/main/research/METHOD.md). Exclude an apparent thousandfold reporting error in ION Geophysical’s September 2007 position, which implied a price near $13,830. Historical mappings, constituent changes, spin-offs and corrected filings can still affect this reconstruction.

## How the test could fool us

The search included 6,310 related variations of stock and fund rules. They share data and many trades. These three were picked after comparing returns, simplicity, drawdowns and results in each decade. They all beat the benchmark in both decades. Only three of the ten variations with the best first decade beat the index in the next one. The selection is retrospective and the fund list favors products that survived. Future returns could be very different.

- Starting the chip rule two years earlier adds a losing stretch. From December 2004 to December 2006, it lost 10.5% against a 21.7% gain for the index. Using a 12% threshold instead of 10% cuts the main test to about $225,000.
- Changing the single-stock lookback from nine to twelve months cuts $857,011 to about $118,480. Replacing every NVIDIA position with gold cuts it to about $273,400. Trading four sessions later cuts it to around $359,200.
- Replacing the three-stock rule’s one-year high with a six-month high gives about $211,100. Both tests still risk heavy losses when large growth companies fall together.

Signals use data through the prior month-end. Trades occur at the first session close of each month for the funds and each March, June, September and December for stocks. Apply 0.10% to each dollar bought or sold, including the initial purchase. Leave positions to drift between resets. The final value marks open holdings at the close before the next trade. No taxes, forced liquidation or separate market impact. Use adjusted daily closes from Yahoo Finance and the [S&P 500](https://www.spglobal.com/spdji/en/indices/equity/sp-500/) Total Return series (^SP500TR). Fund expenses are reflected in their prices. The displayed lines sample monthly, while the biggest drop uses all daily closes.

## Recheck the results

The app uses static local files. [Monthly balances and positions](research/observations.csv) and [all candidate results](research/trials.csv) are included. Blank position cells mean hold. Wealth and each decade are growth multiples. Annual return and month-end drawdown are percentages. The published drawdowns in the chart include losses between monthly samples.

To repeat the search, run `python3 download.py` then `python3 scan.py` from the research directory. This needs Python 3.10+, curl and access to the vendor. The scanner uses standard Python and writes recomputed.csv. Quote feeds can revise adjusted prices. Running `python3 verify.py` with pandas and NumPy independently reconstructs the three rules as share positions and compares every monthly balance with the archived results.

Candidate keys for the three charts are `SOXX high 9 else GLD`, `gain 1/15 high 9 else GLD` and `high 3/5 12`. The search includes fixed mixes, trend tests, sector rotation and stock rankings, including single-position and daily leveraged funds as comparisons. None of the three charted rules uses borrowed money or a leveraged fund.
