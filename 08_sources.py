"""Stage 4: evidence sources that all answer in one shape."""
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


def own_log_source(query: str) -> dict:
    """Look the query up in our own search log."""
    # TODO: go through the lines of search_log.txt. Use parse_line on each.
    # If a line's query equals the one asked for (ignore upper/lower case),
    # return the dict in the unified shape with found=True.
    # If no line matches, return the same shape with found=False,
    # and None for language, result_count and top.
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


if __name__ == "__main__":
    print(own_log_source("浦东机场"))
    print(own_log_source("首都机场"))
    print(own_log_source("青岛流亭机场"))