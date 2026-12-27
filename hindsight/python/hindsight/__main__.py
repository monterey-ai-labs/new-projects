"""python -m hindsight "ceo.founder and cash / market_cap > 10%"     or with no question, to keep asking"""
import sys

from . import QueryError, market, test


def ask(text):
    if text.strip() in ("fields", "?"):
        for name, kind in market().fields.items():
            print(f"  {name:24}{kind}")
        return
    try:
        out = test(text)
        print(out)
        print("  matching now:", ", ".join(out.now()[:15]) or "nothing")
    except QueryError as e:
        print(f"  {e}")


if len(sys.argv) > 1:
    ask(" ".join(sys.argv[1:]))
else:
    print('Type a question, "fields" for what you can ask about, or nothing to stop.')
    while text := input("> "):
        ask(text)
