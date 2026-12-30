"""Stage 4: evidence sources that all answer in one shape.

Each source is asked in its own way and stores its data in its own format.
Each *_source function hides that and returns the same six keys:

    {
        "source": "own_log",     # which source answered
        "query": "浦东机场",      # what it was asked
        "language": "zh",        # None when the source does not know
        "found": True,           # did the source have a record?
        "result_count": 0,       # None when found is False
        "top": None,             # name of the first result, or None
    }

Code that comes after the sources (rules, attribution, evals) only reads
these keys. It never needs to know what a source looks like inside.
"""
import re
from pathlib import Path

SANDBOX = Path(__file__).parent / "sandbox"


def parse_line(line: str) -> dict:
    """Pull the fields out of one log line.
    'query="浦东机场" results=0 top="" lang=zh'
      -> {"query": "浦东机场", "results": 0, "top": None, "lang": "zh"}"""
    query = re.search(r'query="([^"]*)"', line)
    results = re.search(r"results=(\d+)", line)
    top = re.search(r'top="([^"]*)"', line)
    lang = re.search(r"lang=(\w+)", line)
    return {
        "query": query.group(1) if query else None,
        "results": int(results.group(1)) if results else None,
        "top": (top.group(1) or None) if top else None,
        "lang": lang.group(1) if lang else None,
    }


# ---------------------------------------------------------------------
# Source 1: our own search log                          (written by you)
# ---------------------------------------------------------------------
def own_log_source(query: str) -> dict:
    """Look the query up in our own search log."""
    path = SANDBOX / "search_log.txt"
    lines = path.read_text(encoding="utf-8").splitlines()

    for line in lines:
        record = parse_line(line)
        if record["query"].lower() == query.lower():
            return {
                "source": "own_log",
                "query": query,
                "language": record["lang"],
                "found": True,
                "result_count": record["results"],
                "top": record["top"],
            }

    return {
        "source": "own_log",
        "query": query,
        "language": None,
        "found": False,
        "result_count": None,
        "top": None,
    }


# ---------------------------------------------------------------------
# Source 2: the competitor's results
# ---------------------------------------------------------------------
def competitor_source(query: str) -> dict:
    """Look the query up in the competitor's results.

    The same code as own_log_source with a different file and source name.
    A competitor line has no lang= part, so parse_line gives None for
    "lang", and that None goes straight into "language". No special
    handling is needed: the shape stays the same, the value is just unknown.
    """
    path = SANDBOX / "competitor.txt"
    lines = path.read_text(encoding="utf-8").splitlines()

    for line in lines:
        record = parse_line(line)
        if record["query"].lower() == query.lower():
            return {
                "source": "competitor",
                "query": query,
                "language": record["lang"],
                "found": True,
                "result_count": record["results"],
                "top": record["top"],
            }

    return {
        "source": "competitor",
        "query": query,
        "language": None,
        "found": False,
        "result_count": None,
        "top": None,
    }


# ---------------------------------------------------------------------
# Source 3: our own catalog of airports
# ---------------------------------------------------------------------
def airport_code(top: str | None) -> str | None:
    """'上海浦东国际机场 PVG' -> 'PVG'.  None when there is no code."""
    if top is None:
        return None
    match = re.search(r" ([A-Z]{3})$", top)
    return match.group(1) if match else None


def catalog_source(code: str) -> dict:
    """Look an airport code up in our own catalog.

    This source is asked with a code such as "PVG", not with the user's
    search term, and its file looks nothing like the two logs:
        code=PVG name="上海浦东国际机场" city="上海"
    It still answers in the same six keys.
    """
    path = SANDBOX / "poi_catalog.txt"
    lines = path.read_text(encoding="utf-8").splitlines()

    for line in lines:
        entry_code = re.search(r"code=(\w+)", line)
        name = re.search(r'name="([^"]*)"', line)
        if entry_code and name and entry_code.group(1) == code:
            return {
                "source": "catalog",
                "query": code,
                "language": None,
                "found": True,
                "result_count": 1,
                "top": f"{name.group(1)} {code}",
            }

    return {
        "source": "catalog",
        "query": code,
        "language": None,
        "found": False,
        "result_count": None,
        "top": None,
    }


# ---------------------------------------------------------------------
# All sources together
# ---------------------------------------------------------------------
def gather_evidence(query: str) -> list[dict]:
    """Ask every source about one search term.

    The catalog is asked last, because its question (an airport code)
    comes out of the competitor's answer.
    """
    own = own_log_source(query)
    competitor = competitor_source(query)
    results = [own, competitor]

    code = airport_code(competitor["top"])
    if code is not None:
        results.append(catalog_source(code))

    return results


if __name__ == "__main__":
    for query in ["浦东机场", "广州白云机场", "首都机场", "青岛流亭机场"]:
        print(query)
        for result in gather_evidence(query):
            print("   ", result)
        print()
