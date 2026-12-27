"""Step 3. Who ran each company each month, and what's known about them.

CEO by month   insiders' own SEC forms, then the Chief Index tenure panel
Birth year     the company's own annual reports, then Yahoo Finance officer lists, then Wikidata
Gender         Mr. / Ms. in the same places, then how other people with that first name are listed
Founder        said so in an annual report, a job title on an SEC form, the officer lists, or Wikidata
Founding year  Jay Ritter's list of IPOs, then annual reports, then Wikidata
"""
import collections
import json
import re

import duckdb
import openpyxl

SKIP = {"jr", "sr", "ii", "iii", "iv", "v", "md", "phd", "ph", "d", "dr", "mr", "ms", "mrs", "miss", "prof", "esq", "cpa", "cfa", "mba", "sir", "the"}
NICK = dict(p.split(":") for p in "bill:william will:william bob:robert rob:robert jim:james mike:michael dave:david tom:thomas steve:steven stephen:steven joe:joseph dan:daniel chris:christopher matt:matthew greg:gregory jeff:jeffrey tony:anthony ed:edward rick:richard dick:richard rich:richard ben:benjamin sam:samuel ken:kenneth ron:ronald don:donald tim:timothy andy:andrew larry:lawrence jerry:gerald pete:peter alex:alexander nick:nicholas drew:andrew liz:elizabeth kate:katherine kathy:katherine sue:susan debbie:deborah jen:jennifer jack:john jon:jonathan josh:joshua zach:zachary".split())


def words(name):
    return [w for w in re.sub(r"[^a-z ]", " ", (name or "").lower().replace("'", "")).split() if w not in SKIP]


def key(name, last_first=False):
    """First and last name in one plain form. SEC forms put the last name first."""
    w = words(name)
    if len(w) < 2:
        return None
    if last_first:
        last, first = w[0], next((x for x in w[1:] if len(x) > 1), w[1])
    else:
        first, last = next((x for x in w[:-1] if len(x) > 1), w[0]), w[-1]
    return NICK.get(first, first), last


def runs_it_all(title):
    t = re.sub(r"[^a-z ]", " ", title.lower().replace("&amp;", " ").replace("chariman", "chairman").replace("chief executive office ", "chief executive officer ").replace("exective", "executive").replace("exectutive", "executive").replace("c.e.o.", "ceo").replace("c.o.o.", "coo").replace("c.f.o.", "cfo"))
    if not re.search(r"\b(ceo|(chief|principal) exec\w*)\b", t) or re.search(r"\b(former|ex|retired|deputy|assistant|to the|office of)\b", t):
        return False
    left = re.sub(r"\b(chief|principal|executive|exec|officer|offic|off|ceo|president|pres|prsident|chairman|chairwoman|chairperson|chair|chrmn|chmn|chm|cob|treas|office|vice|of|the|board|brd|bod|director|dir|and|co|founder|interim|acting|company|coo|cfo|cio|cto|operating|financial|investment|technology|scientific|treasurer|secretary|sec|managing|member|trustee|general|partner|manager|see|remarks|also|as|a|s|o|b|corp|corporation|inc|global|group|holdings|parent)\b", " ", t)
    return not left.strip()


def build(db="work.duckdb"):
    c = duckdb.connect(db)
    plain = "regexp_replace(upper({}), '[^A-Z0-9]', '', 'g')"

    # ---- facts about people, by company and in general
    born, sex, founder = {}, {}, set()
    sexes = collections.defaultdict(collections.Counter)
    for cik, name, title, year in c.execute(f"""select l.cik, o.name, o.title, try_cast(o.born as int) from 'raw/stock_officers.parquet' o join listed l on l.symbol = {plain.format('o.symbol')}""").fetchall():
        k = key(name)
        if not k:
            continue
        if year and 1915 < year < 2010:
            born[cik, k] = year
        prefix = (name or "").split()[0].strip(".").lower()
        if prefix in ("mr", "ms", "mrs", "miss"):
            sex[cik, k] = "male" if prefix == "mr" else "female"
            sexes[k[0]][sex[cik, k]] += 1
        if "founder" in (title or "").lower():
            founder.add((cik, k))

    tickers = dict(c.execute("select symbol, any_value(cik) from listed group by 1").fetchall())
    founded, tier = {}, {}
    for f in ("founder_cik", "ceo_cik", "founder_nyse", "founder_nasdaq", "ceo_nyse", "ceo_nasdaq"):
        for r in json.load(open(f"raw/wiki_{f}.json")):
            cik = int(r["cik"]) if r.get("cik", "").isdigit() else tickers.get(re.sub("[^A-Z0-9]", "", r.get("tick", "").upper()))
            k = key(r.get("pLabel"))
            if not cik or not k:
                continue
            year = r.get("dob", "")[:4]
            if year.isdigit():
                born.setdefault((cik, k), int(year))
            if r.get("g") in ("Q6581097", "Q6581072"):
                sex.setdefault((cik, k), "male" if r["g"] == "Q6581097" else "female")
            if f.startswith("founder"):
                founder.add((cik, k))
            if r.get("inc", "")[:4].isdigit():
                founded[cik] = min(int(r["inc"][:4]), founded.get(cik, 9999))
    # Annual reports from 2009 to 2020 cover companies that have since died, which the lists above mostly don't.
    # `told` is when a filing first said so. A list made today knows who turned out to matter, and a filing doesn't.
    said, told = collections.defaultdict(list), {}
    for cik, who, year, flag, gender, when in c.execute("select cik, who, born, founder, sex, year from 'raw/reportceo_*.parquet'").fetchall():
        said[cik, tuple(who.split(" ", 1))].append((year, flag, gender, when))
    for p, notes in said.items():
        years = collections.Counter(n[0] for n in notes if n[0])
        if years:
            born[p] = years.most_common(1)[0][0]
        if sum(n[1] for n in notes) >= max(1, len(notes) / 3):
            founder.add(p)
            told[p] = min(n[3] for n in notes if n[1])
        genders = collections.Counter(n[2] for n in notes if n[2])
        if genders:
            sex.setdefault(p, genders.most_common(1)[0][0])
    # A forms filer keeps one number for life, so a founder title anywhere marks that person at that company.
    for cik, name, when in c.execute("""select i.issuer_cik::int, o.reporting_owner_name, min(year(i.d)) from 'raw/owners_*.parquet' o join (select distinct accession_number, issuer_cik, knowledge_date::date d from 'raw/insider_*.parquet') i using (accession_number)
            where o.officer_title ilike '%founder%' and o.officer_title not ilike '%foundation%' group by 1, 2""").fetchall():
        if k := key(name, True):
            founder.add((cik, k))
            told[cik, k] = min(when, told.get((cik, k), when))

    # ---- founding years: Ritter's list first, then reports. Wikidata often gives a parent's or predecessor's date
    dates = collections.defaultdict(collections.Counter)
    for cik, year in c.execute("select cik, founded from 'raw/report_*.parquet' where founded is not null").fetchall():
        dates[cik][year] += 1
    for cik, years in dates.items():
        founded[cik] = years.most_common(1)[0][0]
    by_cusip = dict(c.execute("select left(cusip, 6), any_value(cik) from owner group by 1").fetchall())
    for r in openpyxl.load_workbook("raw/ipo_age.xlsx", read_only=True).worksheets[0].iter_rows(min_row=2, values_only=True):
        cik, year = by_cusip.get(str(r[3] or "")[:6]), r[10]
        if cik and isinstance(year, int) and 1901 < year < 2027:
            founded[cik] = year

    # ---- who was CEO, and from when
    events = collections.defaultdict(list)
    # Big companies have several people called CEO, like "CEO, Consumer Banking". Only a title with nothing left over counts.
    titles = {t for (t,) in c.execute("select distinct officer_title from 'raw/owners_*.parquet' where officer_title ilike '%ceo%' or officer_title ilike '%c.e.o%' or officer_title ilike '%chief exec%' or officer_title ilike '%principal exec%'").fetchall()}
    whole = [(t,) for t in titles if runs_it_all(t)]
    c.execute("create or replace temp table whole (title text)")
    c.executemany("insert into whole values (?)", whole)
    for cik, name, first, last in c.execute("""select i.issuer_cik::int, i.insider_name, min(i.knowledge_date::date), max(i.knowledge_date::date)
            from (select distinct issuer_cik, insider_name, insider_cik, accession_number, knowledge_date from 'raw/insider_*.parquet' where is_officer) i
            join 'raw/owners_*.parquet' o on o.accession_number = i.accession_number and o.reporting_owner_cik = i.insider_cik join whole w on w.title = o.officer_title
            group by i.issuer_cik, i.insider_name, date_trunc('quarter', i.knowledge_date)""").fetchall():
        if k := key(name, True):
            events[cik] += [(first, k, None), (last, k, None)]
    # Someone who ran a company that died may be listed, with a birth year, at a company that's still here.
    # Names alone would mix people up, so follow the personal number each person files under.
    jobs = collections.defaultdict(set)
    for person, cik, name in c.execute("select distinct insider_cik, issuer_cik::int, insider_name from 'raw/insider_*.parquet' where insider_cik is not null").fetchall():
        if k := key(name, True):
            jobs[person].add((cik, k))
    for places in jobs.values():
        for known in (born, sex):
            values = {known[p] for p in places if p in known}
            if len(values) == 1:
                for p in places:
                    known.setdefault(p, next(iter(values)))
    ended, sitting = {}, {}
    for cik, name, start, end, state, rough in c.execute("""select try_cast(sec_cik as int), full_name, try_cast(start_date as date), try_cast(end_date as date), lifecycle_state, start_date_precision = 'year'
            from read_csv('raw/ceo_tenures.csv', ignore_errors = true, all_varchar = true) where sec_cik is not null""").fetchall():
        if not (k := key(name)):
            continue
        if state == "sitting" and not end:
            sitting[cik] = k
        if start and start.year > 1960 and not rough:
            events[cik].append((start, k, start))
            if end and end > start:
                ended[cik, k] = end
    began = {}
    for cik, ev in events.items():
        for d, k, start in ev:
            began[cik, k] = min(d if start is None else start, began.get((cik, k), d))
    out = []
    months = collections.defaultdict(list)
    for cik, m, t in c.execute("select cik, m, seen - 1 from monthly order by cik, m").fetchall():
        months[cik].append((m, t))
    for cik, ms in months.items():
        ev, i, now = sorted(events.get(cik, []), key=lambda e: e[0]), 0, None
        for m, t in ms:
            while i < len(ev) and ev[i][0] <= t:
                now, i = ev[i], i + 1
            # Someone who rarely files is still CEO if they're listed as such today. After a stand-in leaves, so is whoever came back.
            boss = sitting.get(cik)
            if now and boss and boss != now[1] and ended.get((cik, now[1]), t) < t and began.get((cik, boss), t) < t:
                now = (t, boss, None)
            if not now or ((t - now[0]).days > 1100 and now[1] != boss):
                if founded.get(cik):
                    out.append((cik, m, None, None, None, None, None, None, founded[cik]))
                continue
            k = now[1]
            year = born.get((cik, k))
            s = sex.get((cik, k))
            if not s and (n := sexes.get(k[0])) and sum(n.values()) >= 4:
                top, count = n.most_common(1)[0]
                s = top if count / sum(n.values()) >= 0.95 else None
            out.append((cik, m, " ".join(k).title(), year, s, (cik, k) in founder, told.get((cik, k), 9999) < m.year, began[cik, k], founded.get(cik)))
    import pyarrow as pa
    cols = ["cik", "m", "ceo", "born", "sex", "founder", "founder_then", "since", "founded"]
    t = pa.table(dict(zip(cols, map(list, zip(*out)))))
    c.register("t", t)
    c.execute("create or replace table people as select * from t")
    print(c.execute("select count(*), count(ceo), count(born), count(sex), count(*) filter (founder), count(founded) from people").fetchone())


if __name__ == "__main__":
    build()
