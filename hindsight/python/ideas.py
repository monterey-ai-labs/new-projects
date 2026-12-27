"""Twenty ideas, written down before any of them was run.

Each one needs a reason it should keep working: someone is forced or paid to be on the other side, it's too small or
too dull for big funds, or it takes years of patience. The rules use round numbers and were never tuned.

    own    should beat companies of the same size
    avoid  should lose to them. These are lists of what not to own, since shorting such stocks is expensive or impossible

An idea holds up only if it
  1. points the right way in 2010 to 2017,
  2. points the right way again in 2018 to 2026, with t of at least 2 there,
  3. scores t of at least 3 over the whole period, because twenty useless ideas would throw up a 1.9 by luck, and
  4. still points the right way without its three best companies (or three worst, for the ones to avoid).
Close means it passes 1 and 2's direction with a whole-period t of at least 2. Anything else failed.
"""

SPLIT = "2017-12"

IDEAS = [
    ("own", "Young founders", "ceo.founder and ceo.gender = 'male' and ceo.age_at_founding < 24 and tech and employees > 80 and cash / market_cap > 10%",
     "Someone who has run one thing since their early twenties, with cash to outlast bad years. This is the question that started the project."),
    ("own", "Founders who don't print shares", "ceo.founder and shares_change < 1% and operating_cash > 0",
     "A founder with most of their wealth in the stock feels every new share. Holding share count flat is a costly habit to fake."),
    ("own", "Quiet shrinkers", "shares_change < -3% and free_cash_flow > buybacks and free_cash_flow / market_cap > 5%",
     "It buys itself back from spare cash, not debt. That takes years to pay off, longer than most fund managers are given."),
    ("own", "Two insiders break habit", "insiders.rare_buyers >= 2 and market_cap < 1B",
     "Two or more insiders who don't normally buy, buying at once, in companies too small for a big fund to bother with."),
    ("own", "The CEO buys the crash", "ceo.bought > 100k and return_12m < -30%",
     "Everyone else is selling for tax or career reasons. The person who knows most is putting in real money."),
    ("own", "Paid before delivering", "change(deferred_revenue, 12) > 20% and change(deferred_revenue, 12) > change(revenue, 12) and deferred_revenue / revenue > 10%",
     "Customers are paying up front faster than sales are growing. It sits on the balance sheet, a page most people skip."),
    ("own", "Backlog outruns sales", "change(backlog, 12) > 20% and change(backlog, 12) > change(revenue, 12)",
     "Signed work not yet done. Companies have only had to report it since 2018, so there's little history to have been mined."),
    ("own", "Research counted as a loss", "research / market_cap > 8% and operating_cash > 0",
     "Accounting treats research as money gone. A company that spends heavily and still brings in cash earns more than its profit shows."),
    ("own", "Cash box with a heartbeat", "(cash - debt) / market_cap > 50% and operating_cash > 0",
     "You pay for the cash and get a working business nearly free. They're small and awkward to buy in bulk."),
    ("own", "Fell out of favor, still profitable", "size_group <= 4 and lag(size_group, 12) - size_group >= 2 and operating_cash > 0",
     "When a company shrinks, index and big-company funds have to sell whatever the price."),
    ("own", "Never tells a story", "stock_pay / revenue < 0.5% and shares_change < 1% and operating_cash / assets > 10% and market_cap < 2B",
     "It makes cash, sells no shares and pays in money. No bank or fund earns a fee for talking about it."),
    ("own", "Turned its paperwork in early", "report_slower <= -7 and operating_cash > 0",
     "Closing the books a week faster than last year usually means there was nothing to argue about."),
    ("own", "Cash profits", "rank(operating_cash / assets) > 0.9",
     "The best-documented effect that has kept working after everyone knew. It's here as a yardstick for the odd ones."),
    ("avoid", "Always selling more shares", "shares_change > 20%",
     "It needs your money more than you need its shares. Funds that buy these deals at a discount can sell straight away."),
    ("avoid", "Reverse splits", "reverse_split",
     "Exchanges force these on failing stocks. The share price looks repaired, the business isn't."),
    ("avoid", "Late with its report", "report_slower >= 10",
     "Accountants run late when there's something to argue about. The delay is public, but nobody headlines it."),
    ("avoid", "Paid in shares, burning cash", "stock_pay / market_cap > 5% and free_cash_flow < 0",
     "Pay in shares is left out of the profits companies like to quote, while owners get diluted for it."),
    ("avoid", "Shares that never arrive", "rank(failed_shares) > 0.95",
     "Buyers aren't getting their shares, which happens when a stock is hard to borrow because many people want to bet against it."),
    ("avoid", "Had to correct itself", "amended and operating_cash < 0",
     "Needing to refile while losing money points at weak controls when they matter most."),
    ("avoid", "Three warnings at once", "or_zero(shares_change) > 10% and operating_cash < 0 and (reverse_split or or_zero(report_slower) >= 10 or stock_pay / market_cap > 5%)",
     "Each warning is weak alone. Together they describe a company living off its shareholders."),
]
