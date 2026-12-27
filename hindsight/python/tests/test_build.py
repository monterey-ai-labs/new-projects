"""The judgement calls made while cleaning the data."""
import datetime as dt
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "build"))
from people import key, runs_it_all
from prices import clean, splits
from reports import read

DAY = dt.date(2015, 3, 2)
days = lambda n: [DAY + dt.timedelta(d) for d in range(n)]


def test_split_needs_evidence():
    price, same = np.array([90, 91, 30.5, 31]), ["a"] * 4
    before, after = (dt.date(2015, 1, 1), 1e6), (dt.date(2015, 4, 1), 3e6)
    assert splits(price, days(4), same, [before, after], [])[2] == 3  # the share count tripled, so it was a split
    assert splits(price, days(4), same, [before, (after[0], 1.02e6)], [])[2] == 1  # it didn't, so the stock crashed
    assert splits(price, days(4), same, [], [(days(4)[2], 3.0)])[2] == 3  # a listed split


def test_reverse_split():
    assert splits(np.array([0.2, 0.21, 4.3, 4.2]), days(4), ["a", "a", "b", "b"], [], [])[2] == pytest.approx(1 / 20)
    # a drug approval can triple a stock overnight. With the same shares and no sign of a split, that's a real gain
    assert splits(np.array([2, 2.1, 6.4, 6.3]), days(4), ["a"] * 4, [], [])[2] == 1


def test_single_bad_print_is_dropped():
    assert clean(np.array([10, 10.1, 101, 10.2, 10.3])).tolist() == [True, True, False, True, True]


def test_buyout_keeps_the_last_real_price_but_a_failure_does_not():
    calm, fall = np.full(40, 18.0), np.linspace(270, 106, 40)
    junk = np.full(6, 0.01)
    assert clean(np.r_[calm, junk]).sum() == 40  # bought out at $18. The $0.01 afterwards isn't a loss
    assert clean(np.r_[fall, junk]).sum() == 46  # it had already crashed, so the near-total loss is real
    assert clean(np.r_[calm, 0.01, 0.01, calm, 0.01, calm]).sum() == 120  # stand-ins in the middle go too
    assert clean(np.r_[np.full(30, 0.2), np.full(30, 4.0)]).all()  # a reverse split stays


@pytest.mark.parametrize("title,yes", [("President and CEO", 1), ("Chairman, CEO & Co-Founder", 1), ("Interim CEO", 1), ("COB and CEO", 1), ("Chariman &amp; CEO", 1), ("CEO of Subsidiary", 0), ("CEO, Consumer & Community Banking", 0), ("CEO - North America", 0), ("Former CEO", 0), ("Chief Financial Officer", 0)])
def test_only_the_company_ceo_counts(title, yes):
    assert runs_it_all(title) == bool(yes)


def test_names_meet_in_the_middle():
    assert key("ZUCKERBERG MARK E", True) == key("Mr. Mark  Zuckerberg") == ("mark", "zuckerberg")
    assert key("Gates William H III", True) == key("Bill Gates")


def test_reading_a_report():
    business = "Zynga Inc. was founded in 2007. As of December 31, 2012, we had approximately 2,846 full-time employees."
    officers = "Mark Pincus, 46, is our founder. John Roe (61) joined in 2004. Mr. Roe was the founder of Acme Widgets. Ann B. Lee, 41, is Chief Executive Officer. She co-founded Zynga in 2007."
    firm, folk = read((1, 2012, business, officers, "Zynga Inc", [("mark", "pincus"), ("john", "roe"), ("ann", "lee")]))
    assert firm == (1, 2012, 2846, 2007)
    assert {p[2]: (p[3], p[4]) for p in folk} == {"mark pincus": (1966, True), "john roe": (1951, False), "ann lee": (1971, True)}
