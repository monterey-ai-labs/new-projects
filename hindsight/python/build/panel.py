"""Step 4. Put it together: one row per company per month, with every field a query can use."""
import duckdb
import numpy as np

FIELDS = {  # name: (group, unit, what it means)
    "sector": ("Company", "text", "Broad industry, from the SEC's industry code"),
    "tech": ("Company", "yes/no", "Software, computers, chips, electronics or communications equipment"),
    "industry_code": ("Company", "number", "The SEC's four-digit industry code"),
    "founded": ("Company", "year", "Year the company was founded. Known for about half, mostly ones with an IPO since 1975"),
    "company_age": ("Company", "years", "Years since it was founded"),
    "listed_years": ("Company", "years", "Years since its first price here. The data starts in 2010"),
    "employees": ("Company", "people", "From annual reports up to 2020 and today's count, carried between them by its costs. Estimated where neither exists"),
    "ceo.gender": ("People", "text", "male or female"),
    "ceo.founder": ("People", "yes/no", "The CEO founded the company, according to its annual reports, a job title or Wikidata"),
    "ceo.age": ("People", "years", "CEO's age that year"),
    "ceo.age_at_founding": ("People", "years", "How old the CEO was when the company was founded. Below zero if not born yet"),
    "ceo.years": ("People", "years", "Years since they first showed up as CEO"),
    "price": ("Trading", "$", "Share price at the month's end"),
    "market_cap": ("Trading", "$", "What all its shares are worth"),
    "size_group": ("Trading", "0 to 9", "Size compared with every other company that month. 9 is the largest tenth"),
    "return_1m": ("Trading", "%", "Return over the past month"),
    "return_6m": ("Trading", "%", "Return over the past six months"),
    "return_12m": ("Trading", "%", "Return over the past twelve months"),
    "volatility": ("Trading", "%", "How much its monthly return swings, over the past year"),
    "from_high": ("Trading", "%", "How far it sits below its highest month-end price of the past year"),
    "failed_shares": ("Trading", "%", "Shares sold but not delivered on a typical day, out of all shares"),
    "revenue": ("Past year", "$", "Sales"), "gross_profit": ("Past year", "$", "Sales minus what the goods cost"),
    "operating_income": ("Past year", "$", "Profit from running the business"), "net_income": ("Past year", "$", "Profit after everything"),
    "operating_cash": ("Past year", "$", "Cash the business brought in"), "capex": ("Past year", "$", "Spent on buildings and equipment"),
    "free_cash_flow": ("Past year", "$", "Cash brought in, minus buildings and equipment"),
    "research": ("Past year", "$", "Research and development"), "overhead": ("Past year", "$", "Selling and office costs"), "advertising": ("Past year", "$", "Advertising"),
    "stock_pay": ("Past year", "$", "Pay handed out as shares"), "buybacks": ("Past year", "$", "Spent buying its own shares"),
    "shares_sold": ("Past year", "$", "Raised by selling new shares"), "dividends_paid": ("Past year", "$", "Paid to shareholders"),
    "cash": ("Balance sheet", "$", "Cash and short-term investments"), "debt": ("Balance sheet", "$", "Money borrowed"),
    "assets": ("Balance sheet", "$", "Everything it owns"), "liabilities": ("Balance sheet", "$", "Everything it owes"), "equity": ("Balance sheet", "$", "Assets minus liabilities"),
    "current_assets": ("Balance sheet", "$", "Assets it can use within a year"), "current_liabilities": ("Balance sheet", "$", "Bills due within a year"),
    "inventory": ("Balance sheet", "$", "Unsold goods"), "receivables": ("Balance sheet", "$", "Owed by customers"), "goodwill": ("Balance sheet", "$", "Paid extra when buying other companies"),
    "deferred_revenue": ("Balance sheet", "$", "Paid for by customers but not delivered yet"), "backlog": ("Balance sheet", "$", "Signed contracts still to be delivered. Reported since 2018"),
    "shares": ("Balance sheet", "shares", "Shares that exist"), "shares_change": ("Balance sheet", "%", "Change in the number of shares over a year, ignoring splits"),
    "insiders.buyers": ("Insiders", "people", "Officers and directors who bought on the open market in the past three months"),
    "insiders.bought": ("Insiders", "$", "What they spent"), "insiders.sold": ("Insiders", "$", "What insiders sold for in the past three months, outside preset plans"),
    "insiders.rare_buyers": ("Insiders", "people", "Buyers who hadn't bought in the same month of the two years before"),
    "ceo.bought": ("Insiders", "$", "What the CEO spent on shares in the past three months"),
    "report_days": ("Paperwork", "days", "Days from year end to its latest annual report"), "report_slower": ("Paperwork", "days", "Days longer that took than the year before"),
    "amended": ("Paperwork", "yes/no", "Corrected a report in the past year"), "reverse_split": ("Paperwork", "yes/no", "Merged its shares to lift the price in the past three years"),
}
HIDDEN = {"tradable": "bool", "fresh": "bool", "next_return": "num", "founder_then": "bool"}  # fresh: it has a price from the last week of the month, so it could be bought. founder_then: a filing had already called the CEO a founder

SECTORS = """case
    when sic between 3570 and 3579 or sic between 3660 and 3679 or sic between 7370 and 7379 or sic in (3559, 3825, 3827, 5045, 5065) then 'Technology'
    when sic between 2830 and 2836 or sic between 3841 and 3851 or sic between 8000 and 8099 or sic in (8731, 5122, 5047, 6324, 3826) then 'Healthcare'
    when sic between 1300 and 1389 or sic between 2900 and 2999 or sic between 1200 and 1299 or sic in (4610, 5171, 5172, 6792, 4922, 4412) then 'Energy'
    when sic between 6500 and 6599 or sic = 6798 then 'Real Estate'
    when sic between 6000 and 6499 or sic between 6700 and 6799 or sic = 6199 then 'Financials'
    when sic between 4900 and 4999 then 'Utilities'
    when sic between 4800 and 4899 or sic between 2710 and 2749 or sic between 7800 and 7849 then 'Media and Telecom'
    when sic between 1000 and 1499 or sic between 800 and 899 or sic between 2600 and 2699 or sic between 2800 and 2829 or sic between 2840 and 2899 and sic not in (2840, 2842, 2844) or sic between 3200 and 3399 then 'Materials'
    when sic between 100 and 799 or sic between 2000 and 2199 or sic in (2840, 2842, 2844, 5140, 5141, 5150, 5180, 5400, 5411, 5412, 5912) then 'Food and Staples'
    when sic between 2200 and 2599 or sic between 3000 and 3199 or sic between 3630 and 3659 or sic between 3710 and 3716 or sic between 3900 and 3999 or sic between 5200 and 5999 or sic between 7000 and 7299 or sic between 7500 and 7999 or sic between 8200 and 8299 then 'Consumer'
    when sic is not null then 'Industrials' end"""


def build(db="work.duckdb", out="panel.parquet"):
    c = duckdb.connect(db)
    c.execute("set memory_limit='10GB'")
    end = c.execute("select max(m) from monthly").fetchone()[0]

    # every month from a company's first price to its last, carrying the price across months with none
    c.execute("""create or replace temp table grid as with span as (select cik, min(m) a, max(m) b from monthly group by 1), g as (select cik, b, unnest(generate_series(a, b, interval 1 month))::date m from span)
        select g.cik, g.m, coalesce(x.seen - 1, last_day(g.m)) t, coalesce(last_day(g.m) - x.seen <= 7, false) fresh, g.b, x.symbol, x.price, coalesce(x.days, 0) as days, x.fails,
        last_value(x.adjusted ignore nulls) over w adjusted, last_value(x.scale ignore nulls) over w scale, last_value(x.price ignore nulls) over w last_price, last_value(x.symbol ignore nulls) over w last_symbol
        from g left join monthly x on x.cik = g.cik and x.m = g.m window w as (partition by g.cik order by g.m rows unbounded preceding)""")

    # share counts, brought up to date for any split since they were reported
    c.execute("""create or replace temp table reported as
        select cik, filed, e, 1 kind, max(v) v from 'raw/shares.parquet' where v > 1000 and filed >= e group by all
        union all select cik, filed, e, 2, max(v) from 'raw/facts.parquet' where item = 'WeightedAverageNumberOfSharesOutstandingBasic' and v > 1000 and filed >= e group by all
        union all select cik, filed, e, 3, max(v) from 'raw/facts.parquet' where item = 'CommonStockSharesOutstanding' and v > 1000 and filed >= e group by all""")
    for kind, stale in ((1, 260), (2, 400), (3, 460)):
        c.execute(f"""create or replace temp table s{kind} as with r as (select * from reported where kind = {kind} qualify row_number() over (partition by cik, filed order by e desc) = 1),
            a as (select g.cik, g.m, g.t, r.e, r.v from grid g asof join r on r.cik = g.cik and g.t >= r.filed where g.t - r.e < {stale})
            select a.cik, a.m, any_value(a.v) * coalesce(product(k.factor), 1) v from a left join split_marks k on k.cik = a.cik and k.d > a.e and k.d <= a.t group by a.cik, a.m""")
    # Now and then a filing gives a count in thousands as if it were in single shares, so it comes out 1,000 times too big.
    # When two sources disagree that badly the smaller is right. When there's only one, the years around it settle it.
    c.execute("""create or replace temp table picked as select g.cik, g.m, g.scale,
        case when s1.v is null then coalesce(least(s2.v, s3.v), s2.v, s3.v) when greatest(s1.v / s2.v, s2.v / s1.v) > 100 then least(s1.v, s2.v)
             when greatest(s1.v / s2.v, s2.v / s1.v) > 5 and s3.v is not null then greatest(least(s1.v, s2.v), least(greatest(s1.v, s2.v), s3.v)) else s1.v end / g.scale v
        from grid g left join s1 using (cik, m) left join s2 using (cik, m) left join s3 using (cik, m)""")
    c.execute("""create or replace temp table shares as
        with a as (select *, median(v) over (partition by cik order by m rows between 40 preceding and 40 following) as around from picked),
        b as (select cik, m, scale, case when v / around between 300 and 3000 then v / 1000 when around / v between 300 and 3000 then v * 1000 else v end v from a),
        w as (select *, median(v) over (partition by cik order by m rows between 12 preceding and 12 following) usual from b)
        select cik, m, case when v / usual > 10 or usual / v > 10 then usual else v end * scale v from w""")

    # insiders' open-market trades, counted from the day they were made public
    c.execute("""create or replace temp table trades as select issuer_cik::int cik, insider_cik, primary_role, knowledge_date::date d, transaction_code code, sum(transaction_value) usd, bool_or(coalesce(is_10b5_1, false)) plan
        from 'raw/insider_*.parquet' where transaction_code in ('P', 'S') and not coalesce(is_derivative, false) and (is_officer or is_director) and transaction_value between 1 and 5e9 group by all""")
    c.execute("""create or replace temp table buys as select b.*, exists (select 1 from trades o where o.cik = b.cik and o.insider_cik = b.insider_cik and o.code = 'P' and month(o.d) = month(b.d) and year(o.d) in (year(b.d) - 1, year(b.d) - 2)) habit from trades b where code = 'P'""")
    c.execute("""create or replace temp table insiders as select g.cik, g.m, count(distinct b.insider_cik) buyers, count(distinct b.insider_cik) filter (not b.habit) rare, sum(b.usd) bought, sum(b.usd) filter (b.primary_role = 'CEO') ceo
        from grid g join buys b on b.cik = g.cik and b.d <= g.t and b.d > g.t - 92 group by all""")
    c.execute("""create or replace temp table sales as select g.cik, g.m, sum(b.usd) sold from grid g join trades b on b.cik = g.cik and b.code = 'S' and not b.plan and b.d <= g.t and b.d > g.t - 92 group by all""")

    # dividends: exact ones where Yahoo has them, otherwise what the company reported paying, spread over the year
    c.execute("""create or replace temp table paid as select g.cik, g.m, sum(v.amount) amount from grid g join listed l using (cik) join 'raw/stock_dividend_events.parquet' v
        on regexp_replace(upper(v.symbol), '[^A-Z0-9]', '', 'g') = l.symbol and l.symbol = g.last_symbol and v.report_date::date > last_day(g.m) and v.report_date::date <= last_day(g.m + interval 1 month) group by all""")
    c.execute("create or replace temp table yahoo as select distinct l.cik from listed l join 'raw/stock_dividend_events.parquet' v on regexp_replace(upper(v.symbol), '[^A-Z0-9]', '', 'g') = l.symbol")

    c.execute(f"""create or replace table base as
        with f as (select *, coalesce(cash_all, cash_only + coalesce(short_investments, 0)) cash, greatest(coalesce(debt_all, 0), coalesce(debt_long, 0) + coalesce(debt_soon, 0)) debt from fundamentals),
        x as (select g.*, p.sic, p.company, s.v shares, last_value(g.scale) over (partition by g.cik order by g.m rows between unbounded preceding and unbounded following) scale_end
              from grid g left join (select cik, try_cast(nullif(sic, '') as int) sic, company from 'raw/profiles.parquet') p using (cik) left join shares s using (cik, m))
        select x.cik, x.m, x.last_symbol ticker, x.company as name, x.sic, {SECTORS} sector, x.days, x.fresh, x.price, x.last_price, x.adjusted, x.shares, x.last_price * x.shares market_cap, x.fails / x.shares failed_shares, x.b last_month,
            coalesce(pd.amount / nullif(x.last_price * x.scale / x.scale_end, 0), case when y.cik is null then coalesce(f.dividends_paid, 0) / nullif(x.last_price * x.shares, 0) / 12 end, 0) payout,
            f.* exclude (cik, m, cash_all, cash_only, short_investments, debt_all, debt_long, debt_soon, gross_reported), coalesce(f.gross_reported, f.revenue - f.cost_of_revenue) gross_profit,
            pe.ceo, pe.born, pe.sex, pe.founder, pe.founder_then, pe.since, pe.founded,
            i.buyers, i.rare, i.bought, i.ceo ceo_bought, sl.sold, dl.took, dl.slower,
            exists (select 1 from amended a where a.cik = x.cik and a.filed <= x.t and a.filed > x.t - 365) amended,
            exists (select 1 from split_marks k where k.cik = x.cik and k.factor < 0.7 and k.d <= x.t and k.d > x.t - 1096) reverse_split
        from x left join f using (cik, m) left join paid pd using (cik, m) left join yahoo y using (cik) left join people pe using (cik, m) left join insiders i using (cik, m) left join sales sl using (cik, m)
        asof left join delays dl on dl.cik = x.cik and x.t >= dl.filed""")

    # Some share counts are 1,000 times too big for years on end. A company worth over $5 billion and more than 100 times
    # everything it owns gives them away. (Even Palantir at its dearest was about 70 times.)
    c.execute("update base set shares = shares / 1000, market_cap = market_cap / 1000, failed_shares = failed_shares * 1000 where market_cap > 5e9 and market_cap > 100 * assets")
    c.execute("update base set shares = null, market_cap = null, failed_shares = null where (market_cap > 5e9 and market_cap > 100 * assets) or cik in (1651308, 1704292)  -- BeiGene and Zai Lab trade in bundles of shares")

    # headcount: what each annual report said, moved forward with costs until the next one
    c.execute("""create or replace temp table counted as select r.cik, max(a.filed) filed, any_value(r.employees) n from (select cik, year, max(employees) employees from 'raw/report_*.parquet' where employees > 0 group by all) r
        join annual a on a.cik = r.cik and year(a.filed) = r.year group by r.cik, r.year""")
    r = c.execute("""select b.cik, b.m, b.revenue, coalesce(b.overhead, 0) + coalesce(b.research, 0) opex, b.assets, b.stock_pay, b.sic // 100 grp, e.n today, t.n told from base b
        left join (select l.cik, max(p.full_time_employees) n from 'raw/stock_profile.parquet' p join listed l on l.symbol = regexp_replace(upper(p.symbol), '[^A-Z0-9]', '', 'g') group by 1) e using (cik)
        left join (select cik, date_trunc('month', filed)::date m, max(n) n from counted group by all) t on t.cik = b.cik and t.m = b.m order by b.cik, b.m""").fetchnumpy()
    g = {k: np.ma.filled(v.astype(float), np.nan) if k != "m" else np.asarray(v).astype("datetime64[D]") for k, v in r.items()}
    wage = 1.035 ** ((np.datetime64(end) - g["m"]).astype(float) / 365)
    lg = lambda v: np.log(np.clip(np.nan_to_num(v), 0, None) * wage + 1e5)
    X = np.column_stack([np.ones(len(wage)), lg(g["revenue"]), lg(g["opex"]), lg(g["assets"]), lg(g["stock_pay"])])
    ready = ~np.isnan(g["assets"])
    # today's list gives one count per living company, so pin it to the last month
    final = np.r_[g["cik"][1:] != g["cik"][:-1], True] & (g["m"] >= np.datetime64(end) - 40)
    real = np.where(g["told"] > 0, g["told"], np.where(final & (g["today"] > 0), g["today"], np.nan))
    now = ready & (real > 0)
    y = np.log(np.where(now, real, 1))
    coef = np.linalg.lstsq(X[now], y[now], rcond=None)[0]
    miss = y - X @ coef
    offset = {k: miss[now & (g["grp"] == k)].mean() * (n := (now & (g["grp"] == k)).sum()) / (n + 20) for k in np.unique(g["grp"][now]) if not np.isnan(k)}
    guess = X @ coef + np.array([offset.get(k, 0) for k in g["grp"]])
    err = np.where(now, y - guess, np.nan)
    people = np.full(len(guess), np.nan)
    starts = np.flatnonzero(np.r_[True, g["cik"][1:] != g["cik"][:-1]])
    lined = 0
    for a, b in zip(starts, np.r_[starts[1:], len(guess)]):
        e = err[a:b]
        at = np.flatnonzero(~np.isnan(e))
        if len(at):  # the latest count so far, or the first one there is
            e = e[at[np.clip(np.searchsorted(at, np.arange(b - a), "right") - 1, 0, None)]]
            lined += b - a
        else:
            e = 0
        people[a:b] = np.exp(guess[a:b] + e)
    people[~ready] = np.nan
    e = err[now]
    print(f"headcount: {now.sum()} real counts line up {lined / len(guess):.0%} of company-months; for the rest, half of estimates are within {np.exp(np.median(np.abs(e))):.2f}x and {((guess[now] > np.log(80)) == (y[now] > np.log(80))).mean():.0%} land on the right side of 80 people")
    import pyarrow as pa
    c.register("hc", pa.table({"cik": g["cik"].astype(np.int32), "m": pa.array(g["m"]), "employees": people}))

    c.execute(f"""create or replace table wide as with b as (select base.*, hc.employees, lead(adjusted) over w / adjusted - 1 as move, lag(adjusted, 1) over w a1, lag(adjusted, 6) over w a6, lag(adjusted, 12) over w a12,
            max(adjusted) over (partition by base.cik order by base.m rows 11 preceding) high, ln(adjusted / lag(adjusted) over w) step, adjusted / last_price as scale_now,
            min(base.m) over (partition by base.cik) first_month, row_number() over w as nth
            from base join hc on hc.cik = base.cik and hc.m = base.m window w as (partition by base.cik order by base.m)),
        d as (select *, lag(shares / scale_now, 12) over (partition by cik order by m) past_shares, stddev_samp(step) over (partition by cik order by m rows 11 preceding) wobble,
            coalesce(last_price >= 1 and market_cap >= 50e6 and assets > 0 and sic is not null and sic not in (6726, 6770, 6221, 6189, 6722), false) tradable from b)
        select dense_rank() over (order by cik) - 1 as company, name, ticker, m, tradable, fresh,
            case when m = date '{end}' then null when m = last_month then (case when last_price < 1 or ticker like '____Q' then -0.3 else 0 end) else greatest(-1, move + least(payout, 0.5)) end next_return,
            sector, coalesce(sector = 'Technology', false) tech, sic industry_code, founded, case when founded is not null then year(m) - founded end company_age, (nth - 1) / 12 listed_years, employees,
            sex "ceo.gender", case when ceo is not null then coalesce(founder, false) end "ceo.founder", coalesce(founder_then, false) founder_then, case when born between year(m) - 95 and year(m) - 18 then year(m) - born end "ceo.age",
            case when born between year(m) - 95 and year(m) - 18 then founded - born end "ceo.age_at_founding", case when since is not null then date_diff('day', since, last_day(m)) / 365.25 end "ceo.years",
            last_price price, market_cap, adjusted / a1 - 1 return_1m, adjusted / a6 - 1 return_6m, adjusted / a12 - 1 return_12m, case when nth > 12 then wobble end volatility, adjusted / high - 1 from_high, failed_shares,
            revenue, gross_profit, operating_income, net_income, operating_cash, capex, operating_cash - coalesce(capex, 0) free_cash_flow, research, overhead, advertising, stock_pay, buybacks, shares_sold, dividends_paid,
            cash, debt, assets, coalesce(liabilities, assets - equity) liabilities, equity, current_assets, current_liabilities, inventory, receivables, goodwill, deferred_revenue, backlog,
            shares, shares / scale_now / past_shares - 1 shares_change,
            coalesce(buyers, 0) "insiders.buyers", coalesce(rare, 0) "insiders.rare_buyers", coalesce(bought, 0) "insiders.bought", coalesce(sold, 0) "insiders.sold", coalesce(ceo_bought, 0) "ceo.bought",
            took report_days, slower report_slower, amended, reverse_split, cik, ceo
        from d where cik in (select cik from d where tradable)""")
    c.execute("create or replace temp table deciles as select cik, m, ntile(10) over (partition by m order by market_cap) - 1 size_group from wide where tradable")
    kinds = {"text": "varchar", "yes/no": "boolean"}
    cols = ", ".join(f'"{n}"::{kinds.get(FIELDS[n][1], "float")} as "{n}"' for n in FIELDS)
    c.execute(f"""copy (select (row_number() over (order by company, m) - 1)::int as row, company::int company, name, ticker, strftime(m, '%Y-%m') as month, tradable, fresh, next_return::float next_return, founder_then, {cols}
        from wide left join deciles using (cik, m) order by company, m) to '{out}' (format parquet, compression zstd)""")
    print(c.execute(f"select count(*), count(distinct company), count(*) filter (tradable), min(month), max(month) from '{out}'").fetchone())


if __name__ == "__main__":
    build()
