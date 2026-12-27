const { calendar, sp, strategies, count } = historyData
const { show, money, pct, table, periods, stamp } = StockChart
const ideas = [
  {
    title: 'Chips or gold',
    label: 'Chips or gold',
    rule: 'Hold chip stocks within 10% of their nine-month high. Otherwise hold gold.',
    how: 'At each month-end, compare the SOXX chip fund with its highest adjusted close over the last nine month-ends, including this one. Buy SOXX if it is less than 10% below that high. Otherwise buy GLD, a gold fund. Hold one fund until the signal changes.',
    current: 'GLD · Gold',
    why: 'SOXX ended November 35.4% below its nine-month high, so the rule stayed in gold.',
    risk: 'SOXX alone grew to $255,520. The switch missed some rebounds. In the two years immediately before the test, the same rule lost 10.5% while the S&P 500 gained 21.7%.',
    tests: [
      ['Six month-ends', 39.218],
      ['Twelve month-ends', 32.83],
      ['12% cutoff', 22.49],
      ['Use SMH for chips', 35.53],
      ['Use XSD for chips', 17.89],
    ],
  },
  {
    title: 'One stock or gold',
    label: 'Stock or gold',
    rule: 'Buy the fastest riser among 15 large stocks, unless it has fallen 10% from its high.',
    how: 'Every quarter, pick the stock with the highest nine-month total return among Vanguard’s 15 largest reported positions. Hold it if it is less than 10% below its highest adjusted close over the last nine month-ends. Otherwise hold GLD for the quarter. The entire portfolio is in one position.',
    current: 'GLD · Gold',
    why: 'AMD led the group with a 113.7% nine-month gain. It was 30.1% below its high, so the rule picked gold.',
    risk: 'The result depends heavily on NVIDIA and the exact lookback. For example, changing both nine-month tests to twelve months cuts final wealth by 86%. A single stock can lose its entire value.',
    tests: [
      ['Use the top 10', 27.02],
      ['Use the top 20', 53.951],
      ['Six months', 48.629],
      ['Twelve months', 11.848],
      ['Replace NVDA with gold', 27.3397],
    ],
  },
  {
    title: 'Three market leaders',
    label: 'Three stocks',
    rule: 'Of five big stocks, buy the three closest to their one-year highs.',
    how: 'Each quarter, start with Vanguard’s five largest reported positions. For each stock compare its adjusted month-end close with its highest month-end close over the past year, including both endpoints. Split the money equally among the three nearest their highs. Larger positions break ties.',
    current: 'AAPL · AMZN · MSFT',
    why: 'Apple closed November at a one-year high. Amazon was 4.7% below its high and Microsoft was 6.5% below. Each gets one third.',
    risk: 'All three picks can be exposed to the same industry. The five largest positions change over time. Replacing the one-year high with a six-month high produced a similar return.',
    tests: [
      ['Six-month high', 21.11],
      ['Remove NVDA and reweight', 17.5411],
    ],
  },
]
const spans = [
  ['20 years', 0, 240],
  ['10 years', 120, 240],
  ['5 years', 180, 240],
  ['3 years', 204, 240],
  ['1 year', 228, 240],
  ['First 10Y', 0, 120],
]
let strategy = 0,
  span = 0
const aboutVanguard =
  'Vanguard Group 13F filings supply position sizes through June 2019. From September 2019 the source is Vanguard Total Stock Market Index Fund. Each rebalance uses the latest report filed before trading day. A second Alphabet share class is dropped if both appear.'
function draw() {
  const info = ideas[strategy],
    item = strategies[strategy]
  const [, from, to] = spans[span]
  const dates = calendar.slice(from, to + 1)
  const rows = dates.map((_, i) => [
    item.values[i + from] / item.values[from],
    sp[i + from] / sp[from],
  ])
  const last = rows.at(-1)
  const annual = last.map((v) => v ** (12 / (to - from)) - 1)
  const details =
    '<p><b>' +
    info.current +
    '</b></p><p>' +
    info.why +
    ' The signal uses the November 30 close for the December 1, 2026 trade. No later performance is included.</p><details><summary>See all ' +
    item.trades.length +
    (strategy ? ' quarterly decisions' : ' fund entries') +
    '</summary>' +
    table(
      ['Date', 'Position'],
      item.trades
        .slice()
        .reverse()
        .map(([i, stock]) => [stamp(calendar[i], true), stock.replaceAll(',', ', ')]),
    ) +
    '</details>'
  const years =
    '<p>Growth of $10,000 from ' +
    stamp(dates[0], true) +
    ' to ' +
    stamp(dates.at(-1), true) +
    '.</p>' +
    table(
      ['', 'Strategy', 'S&P 500'],
      [
        ['Total return', ...last.map((v) => pct(v - 1))],
        ['Annual return', ...annual.map((v) => pct(v))],
      ],
    ) +
    periods(rows, 12, 'the S&P 500') +
    '<h2>First and second decades</h2>' +
    table(
      ['$10,000 invested', 'Strategy', 'S&P 500'],
      [
        ['Dec 2006–16', money(item.values[120]), money(sp[120])],
        ['Dec 2016–26', money(item.values[240] / item.values[120]), money(sp[240] / sp[120])],
      ],
    )
  const method =
    '<p>' +
    info.how +
    '</p>' +
    (strategy ? '<p>' + aboutVanguard + '</p>' : '') +
    '<p>Signals use the previous month-end. Trades take place at the next close, monthly for funds or each March, June, September and December for stocks. The lines show monthly balances. Biggest drop uses daily closing balances.</p><p>Adjusted prices include distributions. Each buy or sale costs 0.10% of the amount traded. No taxes. The benchmark is the S&P 500 Total Return Index.</p><h2>How sensitive was it?</h2><p>' +
    info.risk +
    '</p>' +
    table(
      ['Full 20-year test', '$10,000 became'],
      [
        ['Original rule', money(item.values.at(-1))],
        ['0.50% per trade', money(item.fee)],
        ['Trade four sessions later', money(item.lag)],
        ...info.tests.map(([name, v]) => [name, money(v)]),
      ],
    ) +
    '<p>Selected after examining ' +
    count.toLocaleString('en-US') +
    ' related tests, including variations that lost money. Only three of the ten best rules from the first decade beat the index in the next decade. The funds that survived and the dates and settings chosen can all make past results look better. These estimates are not forecasts.</p>'
  show({
    idea: strategy,
    ideas: ideas.map((v, i) => [i, v.title]),
    choose: (i) => {
      strategy = +i
      draw()
    },
    period: span,
    periods: spans.map(([title], i) => [i, title]),
    setPeriod: (i) => {
      span = +i
      draw()
    },
    sub: info.rule,
    labels: [info.label, 'S&P 500'],
    rows,
    dates,
    freq: 12,
    dollars: true,
    worst: item.drops[span],
    note:
      '$10,000 backtest with dividends and trading costs. Selected from 6,310 tests.' +
      (strategy === 1 ? ' One holding at a time.' : ''),
    actions: [
      ['Dec 2026 picks', details],
      ['Win rates', years],
      ['How it works', method],
    ],
  })
}
draw()
