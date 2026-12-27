"""The page's words. RULES was written before the results; the rest was filled in after."""

BASE = "Worth at least $50 million, at $1 a share or more"
RULES = {
    "Young founders": ["A male CEO who founded the company before he was 24", "A technology company", "More than 80 people", "Cash worth over 10% of the company"],
    "Founders who don't print shares": ["Its founder is the CEO", "Under 1% more shares than a year ago", "The business brings in cash"],
    "Quiet shrinkers": ["At least 3% fewer shares than a year ago", "Spare cash covered the buybacks, with some left", "That spare cash is over 5% of what the company is worth"],
    "Two insiders break habit": ["At least two officers or directors bought in the past three months", "None of them had bought at that time of year in the two years before", "Worth less than $1 billion"],
    "The CEO buys the crash": ["The CEO spent over $100,000 on shares in the past three months", "The stock is down more than 30% in a year"],
    "Paid before delivering": ["Money customers paid in advance grew over 20% in a year", "It grew faster than sales did", "It’s worth more than 10% of a year’s sales"],
    "Backlog outruns sales": ["Signed work still to be delivered grew over 20% in a year", "It grew faster than sales did"],
    "Research counted as a loss": ["A year of research costs more than 8% of what the company is worth", "The business still brings in cash"],
    "Cash box with a heartbeat": ["Cash minus debt is over half of what the company is worth", "The business brings in cash"],
    "Fell out of favor, still profitable": ["Dropped at least two size groups out of ten in a year", "Now in the smaller half", "The business still brings in cash"],
    "Never tells a story": ["Pays almost nobody in shares", "Under 1% more shares than a year ago", "Brings in cash worth over 10% of everything it owns", "Worth less than $2 billion"],
    "Turned its paperwork in early": ["Filed its annual report at least a week faster than the year before", "The business brings in cash"],
    "Cash profits": ["Brings in more cash for what it owns than 90% of companies"],
}
RULES = {k: v + [BASE] for k, v in RULES.items()}

# Shown beside the finalists although it isn't one, with its note saying why.
EXTRA = ["Cash profits"]
BY_SIZE = {"Cash profits"}
NOTES = {
    "Research counted as a loss": "Passed every test. Buying a month or two late still left it ahead, and so did any cutoff from 5% to 12%. But in equal amounts most of its lead came before 2021, and the 20-year version once fell 75%.",
    "Founders who don't print shares": "Passed every test, including one that only used founders named in filings at the time, so this isn’t just remembering the winners. A founder alone added nothing. In equal amounts, anyone who started since 2022 and held on until now is behind.",
    "Cash box with a heartbeat": "Came close, so treat it as the weak one. In equal amounts it lost over most ten-year stretches. Banks slip in too, because deposits don’t count as debt.",
    "Cash profits": "Not one of the three. In equal amounts it trailed the S&P 500. It’s here because, held by size, it has the steadiest 20-year record.",
}
TITLE = "20 stock ideas against the S&P 500"
LEAD = "I wrote down 20 reasons a stock might win, and what would count as winning, before testing any of them on 8,038 US companies, about half of which have since disappeared. Two passed and beat the index. A third came close."
ALL_LEAD = "What each made a year next to the S&P 500, with the same amount in every stock. Seven are kinds of company to stay away from, so a long orange bar is what they predicted."
HOW = [
    ["Dead companies count.", "Most free price data drops companies that failed or were bought, which makes almost any idea look good. These prices come from SEC files that keep them. The market they add up to moves with the academic standard, at a correlation of 0.98."],
    ["No peeking.", "Each month uses only what had been filed before that month’s last price. Buying happens at that price, and the return is the month after."],
    ["Rules first.", "To pass, an idea had to beat companies of the same size from 2010 to 2017 and again from 2018 on, by more than 20 lucky guesses would, and still do so without its three best stocks. Then it had to beat the S&P 500 after costs, both in equal amounts and by size."],
    ["The S&P 500 includes dividends.", "So do the ideas."],
    ["The 20-year view is a cousin, not a twin.", "The exact rules need filings that only became readable by computer around 2009. Before that I used the closest portfolio that finance researchers publish. There isn’t one for founders."],
    ["What to doubt.", "Most of this was one long rising market. Founders who took over after 2020 are mostly known for companies that are still around. The filings here run to 2 October 2026 and the prices to 27 November, so check anything before you act on it."],
]
