"""Hindsight's query language, turned into DuckDB SQL.

    get(growth) for(ceo.founder and cash / market_cap > 10%) with(from = 2010, rebalance = monthly)

A bare condition works too. The same language runs in the browser, in ../../ask/engine.js.
"""
import re

SUFFIX = {"%": 0.01, "bp": 0.0001, "k": 1e3, "K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12, None: 1}
TOKEN = re.compile(r"""\s+|\#[^\n]*|(?P<num>\d+\.?\d*|\.\d+)(?P<suffix>%|bp\b|[kKMBT]\b)?|'(?P<s1>[^']*)'|"(?P<s2>[^"]*)"
    |(?P<word>[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)|(?P<op><=|>=|!=|<>|[-+*/(),<>=])""", re.X)
COMPARE = {"=", "!=", "<", "<=", ">", ">="}
SETTINGS = {"from", "to", "rebalance", "weight", "cost", "top", "by", "universe"}


class QueryError(ValueError):
    pass


def tokenize(text):
    out, at = [], 0
    while at < len(text):
        m = TOKEN.match(text, at)
        if not m:
            raise QueryError(f'I can\'t read "{text[at]}" at position {at}')
        if m["num"]:
            out.append(("num", float(m["num"]) * SUFFIX[m["suffix"]], m[0]))
        elif m["s1"] is not None or m["s2"] is not None:
            out.append(("str", m["s1"] if m["s1"] is not None else m["s2"], None))
        elif m["word"]:
            out.append(("word", m["word"].lower(), None))
        elif m["op"]:
            out.append(("op", "!=" if m["op"] == "<>" else m["op"], None))
        at = m.end()
    return out + [("end", "the end", None)]


class Parser:
    def __init__(self, text):
        self.toks, self.i = tokenize(text), 0

    def peek(self, v, k=0):
        return self.i + k < len(self.toks) and self.toks[self.i + k][0] != "str" and self.toks[self.i + k][1] == v

    def next(self):
        self.i += 1
        return self.toks[self.i - 1]

    def take(self, v):
        return self.next() if self.peek(v) else None

    def need(self, v):
        if not self.take(v):
            raise QueryError(f'Expected "{v}" but found "{self.toks[self.i][1]}"')

    def query(self):
        q = {"get": ["growth"], "with": {}}
        if self.peek("get") and self.peek("(", 1):
            self.i += 2
            q["get"] = [self.next()[1]]
            while self.take(","):
                q["get"].append(self.next()[1])
            self.need(")")
        if self.peek("for") and self.peek("(", 1):
            self.i += 2
            q["where"] = self.either()
            self.need(")")
        else:
            q["where"] = self.either()
        if self.take("with"):
            q["with"] = self.settings()
        if self.toks[self.i][0] != "end":
            raise QueryError(f'Didn\'t expect "{self.toks[self.i][1]}" here. Join conditions with and / or')
        return q

    def settings(self):
        out = {}
        self.need("(")
        while not self.peek(")"):
            name = self.next()[1]
            if name not in SETTINGS:
                raise QueryError(f'There\'s no setting called "{name}"')
            self.need("=")
            if name in ("by", "universe"):
                out[name] = self.either()
            else:
                kind, v, raw = self.next()
                if kind == "num" and self.peek("-"):
                    v = raw
                    while self.take("-"):
                        v += "-" + self.next()[2]
                out[name] = v
            if not self.take(","):
                break
        self.need(")")
        return out

    def either(self):
        a = self.both()
        while self.take("or"):
            a = ("or", a, self.both())
        return a

    def both(self):
        a = self.negated()
        while self.take("and"):
            a = ("and", a, self.negated())
        return a

    def negated(self):
        return ("not", self.negated()) if self.take("not") else self.compare()

    def compare(self):
        a = self.sum()
        if self.take("between"):
            lo = self.sum()
            self.need("and")
            return ("and", (">=", a, lo), ("<=", a, self.sum()))
        if self.take("in"):
            self.need("(")
            out = ("=", a, self.sum())
            while self.take(","):
                out = ("or", out, ("=", a, self.sum()))
            self.need(")")
            return out
        out = None
        while self.toks[self.i][0] == "op" and self.toks[self.i][1] in COMPARE:
            op, b = self.next()[1], self.sum()
            out = ("and", out, (op, a, b)) if out else (op, a, b)
            a = b
        return out or a

    def sum(self):
        a = self.product()
        while self.peek("+") or self.peek("-"):
            a = (self.next()[1], a, self.product())
        return a

    def product(self):
        a = self.unary()
        while self.peek("*") or self.peek("/"):
            a = (self.next()[1], a, self.unary())
        return a

    def unary(self):
        return ("-", ("num", 0.0), self.unary()) if self.take("-") else self.atom()

    def atom(self):
        kind, v, _ = self.next()
        if kind in ("num", "str"):
            return (kind, v)
        if v == "(" and kind == "op":
            a = self.either()
            self.need(")")
            return a
        if kind == "word":
            if v in ("true", "false"):
                return ("num", float(v == "true"))
            if not self.take("("):
                return ("field", v)
            args = []
            while not self.peek(")"):
                args.append(self.either())
                if not self.take(","):
                    break
            self.need(")")
            return ("call", v, args)
        raise QueryError("The query stops too early" if kind == "end" else f'Didn\'t expect "{v}" here')


def parse(text):
    return Parser(text).query()


def to_sql(node, fields):
    """Returns two writers, one for conditions and one for numbers. fields maps each field name to 'num', 'bool' or 'cat'. Unknown values are NULL and never match."""
    def yes(x):  # a condition
        k = x[0]
        if k in ("and", "or"):
            return f"({yes(x[1])} {k} {yes(x[2])})"
        if k == "not":
            return f"(not {yes(x[1])})"
        if k in COMPARE:
            a, b = x[1], x[2]
            if a[0] == "str":
                a, b = b, a
            if b[0] == "str":
                if a[0] != "field" or fields.get(a[1]) != "cat":
                    raise QueryError(f'"{b[1]}" is text, but it\'s being compared with a number')
                if k not in ("=", "!="):
                    raise QueryError("Text can only be compared with = or !=")
                word = b[1].lower().replace("'", "''")
                return f"(lower(\"{a[1]}\") {k} '{word}')"
            return f"({num(a)}::float {k} {num(b)}::float)"
        if k == "field" and fields.get(x[1]) == "bool":
            return f'"{x[1]}"'
        if k == "call" and x[1] == "name_has":
            word = x[2][0][1].lower().replace("'", "''")
            return f"contains(lower(name), '{word}')"
        if k == "call" and x[1] == "known":
            return f"({raw(x[2][0])} is not null)"
        return f"({num(x)} != 0)"

    def raw(x):
        if x[0] == "field":
            if x[1] not in fields:
                raise QueryError(f'There\'s no field called "{x[1]}"')
            return f'"{x[1]}"'
        return num(x)

    def num(x):
        k = x[0]
        if k == "num":
            return f"{x[1]!r}::double"
        if k == "str":
            raise QueryError(f'"{x[1]}" is text, so it needs = in front of it')
        if k == "field":
            column = raw(x)
            if fields[x[1]] == "cat":
                raise QueryError(f"Compare {x[1]} with text, like {x[1]} = '...'")
            return f"{column}::int::float" if fields[x[1]] == "bool" else column
        if k in "+-*":
            return f"({num(x[1])}::double {k} {num(x[2])})::float"
        if k == "/":
            return f"({num(x[1])}::double / nullif({num(x[2])}, 0))::float"
        if k == "call":
            f, args = x[1], x[2]
            try:
                if f == "abs": return f"abs({num(args[0])})"
                if f == "log": return f"(case when {num(args[0])} > 0 then ln({num(args[0])}) end)"
                if f == "min" or f == "max":
                    a, b = num(args[0]), num(args[1])
                    return f"(case when {a} is not null and {b} is not null then {'least' if f == 'min' else 'greatest'}({a}, {b}) end)"
                if f == "or_zero": return f"coalesce({num(args[0])}, 0)"
                if f in ("lag", "change"):
                    a, k = num(args[0]), int(args[1][1])
                    if not 1 <= k <= 120:
                        raise QueryError("Give the number of months as a whole number from 1 to 120")
                    past = f"lag({a}, {k}) over (partition by company order by month)"
                    return past if f == "lag" else f"({a}::double / nullif({past}, 0) - 1)::float"
                if f == "rank":
                    a = num(args[0])
                    by = f", {raw(args[1])}" if len(args) > 1 else ""
                    part = f"month, (tradable and {a} is not null{f' and {raw(args[1])} is not null' if by else ''}){by}"
                    lo = f"rank() over (partition by {part} order by {a})"
                    size = f"count(*) over (partition by {part})"
                    ties = f"count(*) over (partition by {part}, {a})"
                    ok = f"tradable and {a} is not null" + (f" and {raw(args[1])} is not null" if by else "")
                    return f"(case when {ok} then case when {size} = 1 then 0.5 else ({lo} - 1 + ({ties} - 1) / 2.0) / ({size} - 1) end end)::float"
            except IndexError:
                raise QueryError(f"{f}() needs another value") from None
            if f not in ("known", "name_has"):
                raise QueryError(f"There's no function called {f}()")
        return f"({yes(x)})::int::float"

    return yes, num


def lift_windows(node, steps):
    """Pull each rank(), lag() and change() out into its own step, because SQL can't nest them."""
    if not isinstance(node, tuple) or node[0] in ("num", "str", "field"):
        return node
    if node[0] == "call":
        node = ("call", node[1], [lift_windows(a, steps) for a in node[2]])
        if node[1] in ("rank", "lag", "change"):
            steps.append(node)
            return ("field", f"step{len(steps)}")
        return node
    return (node[0], *(lift_windows(a, steps) for a in node[1:]))


def matching_rows(query, fields, table="panel"):
    """The SQL that returns every row's answers: does it match, is it allowed, and what does `by` say."""
    fields, steps = dict(fields), []
    parts = {"hit": query["where"], "allowed": query["with"].get("universe", ("field", "tradable")), "sort": query["with"].get("by")}
    parts = {k: lift_windows(v, steps) for k, v in parts.items() if v}
    sql, source = [], table
    for i, step in enumerate(steps, 1):
        sql.append(f"s{i} as (select *, {to_sql(step, fields)[1](step)} as step{i} from {source})")
        fields[f"step{i}"], source = "num", f"s{i}"
    columns = [f"{to_sql(v, fields)[0](v)} as {k}" if k != "sort" else f"{to_sql(v, fields)[1](v)} as sort" for k, v in parts.items()]
    return (f"with {', '.join(sql)} " if sql else "") + f"select row, {', '.join(columns)} from {source} order by row"
