"""Step 2. What each company had reported by the end of each month.

Every number carries the date it was filed, and only counts from that day on. Yearly figures cover the latest
twelve months: the last full year, plus this year so far, minus the same stretch of last year.
"""
import duckdb

# Companies label the same thing differently, so each measure lists the labels to look for.
FLOWS = {
    "revenue": "Revenues RevenueFromContractWithCustomerExcludingAssessedTax RevenueFromContractWithCustomerIncludingAssessedTax SalesRevenueNet SalesRevenueGoodsNet SalesRevenueServicesNet RevenuesNetOfInterestExpense",
    "cost_of_revenue": "CostOfRevenue CostOfGoodsAndServicesSold CostOfGoodsSold",
    "gross_reported": "GrossProfit",
    "net_income": "NetIncomeLoss ProfitLoss",
    "operating_income": "OperatingIncomeLoss",
    "operating_cash": "NetCashProvidedByUsedInOperatingActivities NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
    "capex": "PaymentsToAcquirePropertyPlantAndEquipment PaymentsToAcquireProductiveAssets",
    "research": "ResearchAndDevelopmentExpense",
    "overhead": "SellingGeneralAndAdministrativeExpense",
    "stock_pay": "ShareBasedCompensation",
    "buybacks": "PaymentsForRepurchaseOfCommonStock",
    "shares_sold": "ProceedsFromIssuanceOfCommonStock",
    "dividends_paid": "PaymentsOfDividendsCommonStock PaymentsOfDividends",
    "advertising": "AdvertisingExpense",
}
STOCKS = {
    "assets": "Assets", "liabilities": "Liabilities",
    "equity": "StockholdersEquity StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    "cash_only": "CashAndCashEquivalentsAtCarryingValue CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    "cash_all": "CashCashEquivalentsAndShortTermInvestments",
    "short_investments": "ShortTermInvestments MarketableSecuritiesCurrent AvailableForSaleSecuritiesDebtSecuritiesCurrent AvailableForSaleSecuritiesCurrent",
    "debt_all": "LongTermDebt", "debt_long": "LongTermDebtNoncurrent", "debt_soon": "DebtCurrent LongTermDebtCurrent ShortTermBorrowings",
    "current_assets": "AssetsCurrent", "current_liabilities": "LiabilitiesCurrent", "inventory": "InventoryNet", "receivables": "AccountsReceivableNetCurrent",
    "goodwill": "Goodwill", "backlog": "RevenueRemainingPerformanceObligation",
    "deferred_revenue": "ContractWithCustomerLiability ContractWithCustomerLiabilityCurrent DeferredRevenue DeferredRevenueCurrent",
}
WIDEST = {"revenue", "short_investments", "deferred_revenue", "debt_soon"}  # take the largest label, since the others are parts of it


def labels(groups):
    return ", ".join(f"('{name}', '{tag}', {i}, {name in WIDEST})" for name, tags in groups.items() for i, tag in enumerate(tags.split()))


def build(db="work.duckdb"):
    c = duckdb.connect(db)
    c.execute("set memory_limit='10GB'; set preserve_insertion_order=false")
    c.execute(f"create or replace temp table names(name, item, pos, widest) as values {labels(FLOWS)}, {labels(STOCKS)}")
    c.execute(f"""create or replace temp table facts as
        select cik, name, s, e, filed, case when any_value(widest) then max(v) else arg_min(v, pos) end::double v
        from 'raw/facts.parquet' join names using (item) where unit = 'USD' and v is not null and filed >= e and filed < e + 900 and form similar to '(10-K|10-Q|10-KT|S-1|10-12)[A-Z0-9/]*' group by all""")

    # Companies that file as foreigners (20-F, 40-F) are left out. Their US shares often stand for several ordinary ones,
    # which makes nonsense of what the company is worth.

    # Balances: at each filing, the newest balance date and what it showed.
    c.execute("""create or replace table balances as select cik, name, filed, e, v from facts where s is null
        qualify row_number() over (partition by cik, name, filed order by e desc) = 1""")

    # Flows: build the latest twelve months at each filing.
    c.execute("create or replace temp table flows as select cik, name, s, e, filed, v, e - s as days from facts where s is not null and e > s")
    c.execute("create or replace temp table years as select * from flows where days between 345 and 385")
    c.execute("create or replace temp table parts as select * from flows where days between 75 and 300")
    c.execute("""create or replace table year_flows as
        with full_year as (select cik, name, filed, e, v from years qualify row_number() over (partition by cik, name, filed order by e desc) = 1),
        so_far as (select cik, name, filed, s, e, days, v from parts qualify row_number() over (partition by cik, name, filed order by e desc, days desc) = 1),
        joined as (select p.cik, p.name, p.filed, p.e, y.v + p.v - q.v as v from so_far p
            join years y on y.cik = p.cik and y.name = p.name and y.filed <= p.filed and abs(p.s - y.e - 1) <= 8
            join parts q on q.cik = p.cik and q.name = p.name and q.filed <= p.filed and abs(p.e - q.e - 365) <= 10 and abs(q.days - p.days) <= 10
            qualify row_number() over (partition by p.cik, p.name, p.filed order by y.filed desc, q.filed desc) = 1)
        select cik, name, filed, arg_max(e, e) e, arg_max(v, e) v from (select * from full_year union all select * from joined) group by all""")

    names = [*FLOWS, *STOCKS]
    c.execute("create or replace table known as select * from year_flows union all select * from balances")
    # As of the day before each month's last price: the newest period filed by then, unless it has gone stale.
    # Going by the price's own date matters. A filing that came out after it would otherwise look like foresight.
    c.execute("""create or replace temp table asked as select distinct cik, m, seen - 1 as t from monthly""")
    c.execute("""create or replace temp table ordered as select cik, name, filed, e, v from known
        qualify e >= coalesce(max(e) over (partition by cik, name order by filed, e rows between unbounded preceding and 1 preceding), e)""")
    c.execute("""create or replace temp table seen as select a.cik, a.m, k.name, k.v, k.e, k.filed
        from (select a.*, n.name from asked a cross join (select distinct name from names) n) a asof join (select * from ordered) k on a.cik = k.cik and a.name = k.name and a.t >= k.filed
        where a.t - k.e <= 460""")
    c.execute(f"""create or replace table fundamentals as select cik, m, {', '.join(f"max(v) filter (name = '{n}') as {n}" for n in names)},
        max(e) filter (name = 'assets') as period_end, max(filed) filter (name = 'assets') as filed from seen group by all""")

    # How long the latest annual report took, and how that compares with the year before.
    c.execute("""create or replace table annual as select cik, e, min(filed) filed, min(filed) - e as took from 'raw/facts.parquet'
        where item = 'Assets' and form in ('10-K', '10-KT') and filed - e between 10 and 400 group by cik, e qualify row_number() over (partition by cik, min(filed) order by e desc) = 1""")
    c.execute("""create or replace table delays as select *, took - lag(took) over (partition by cik order by e) as slower from annual""")
    c.execute("create or replace table amended as select distinct cik, filed from 'raw/facts.parquet' where form in ('10-K/A', '10-Q/A')")
    print(c.execute("select count(*), count(revenue), count(net_income), count(assets), count(cash_only) from fundamentals").fetchone())


if __name__ == "__main__":
    build()
