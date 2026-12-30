"""Stage 4: Elasticsearch basics.

own_log_source() in 08_sources.py reads every line of a text file until it
finds the query. That is fine for 10 lines and hopeless for 100 million.

Elasticsearch is a search server. You send it a question as JSON over HTTP
and it answers in JSON. It is fast because of an INVERTED INDEX, a table
prepared in advance that says which records contain each word:

    "浦"  -> records 0
    "机"  -> records 0, 1, 2, 3, 7

es_log_source() asks such a server and answers in our usual six keys.

The server here is a pretend one, started by this file. It understands only
the few requests used below, written in Elasticsearch's own JSON format. Its
scoring is simplified: the real one uses a formula called BM25.
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import import_module
from urllib.request import Request, urlopen

sources = import_module("08_sources")


# ---------------------------------------------------------------------
# The client: what our agent would use
# ---------------------------------------------------------------------
def es_search(base_url: str, body: dict) -> list[dict]:
    """Send one search to the search_logs index and return the hits."""
    request = Request(
        f"{base_url}/search_logs/_search",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=10) as response:
        answer = json.loads(response.read())
    return answer["hits"]["hits"]


def es_log_source(query: str, base_url: str) -> dict:
    """Look the query up in the search logs, in the unified shape."""
    body = {
        # term = the whole value must be equal (see demo 2 for the other kind)
        "query": {"term": {"query.keyword": {"value": query, "case_insensitive": True}}},
        # a query can be logged many times: take only the newest record
        "sort": [{"date": "desc"}],
        "size": 1,
    }
    hits = es_search(base_url, body)
    record = hits[0]["_source"] if hits else None
    return {
        "source": "own_log",
        "query": query,
        "language": record["lang"] if record else None,
        "found": record is not None,
        "result_count": record["results"] if record else None,
        "top": record["top"] if record else None,
    }


# ---------------------------------------------------------------------
# The pretend Elasticsearch server
# ---------------------------------------------------------------------
def analyze(text: str) -> list[str]:
    """Cut text into searchable pieces, called tokens.

    Elasticsearch's default is one token per Chinese character and one per
    English word, in lower case: "浦东 Airport" -> ["浦", "东", "airport"]
    """
    return re.findall(r"[\u4e00-\u9fff]|[a-z0-9]+", text.lower())


def load_records() -> list[dict]:
    """Read search_log.txt into records, as if they had been sent to the server."""
    lines = (sources.SANDBOX / "search_log.txt").read_text(encoding="utf-8").splitlines()
    return [{"date": line[:10], **sources.parse_line(line)} for line in lines]


def build_index(records: list[dict]) -> dict[str, set[int]]:
    """Build the inverted index: token -> numbers of the records containing it."""
    index = {}
    for number, record in enumerate(records):
        for token in analyze(record["query"]):
            index.setdefault(token, set()).add(number)
    return index


RECORDS = load_records()
INDEX = build_index(RECORDS)


def run_search(body: dict) -> list[tuple[int, int]]:
    """Return (record number, score) pairs for a term or a match query."""
    question = body["query"]

    if "term" in question:
        wanted = question["term"]["query.keyword"]["value"].lower()
        found = [(n, 1) for n, r in enumerate(RECORDS) if r["query"].lower() == wanted]
    else:
        # match: any shared token counts, more shared tokens score higher
        scores = {}
        for token in analyze(question["match"]["query"]):
            for number in INDEX.get(token, set()):
                scores[number] = scores.get(number, 0) + 1
        found = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))

    if "sort" in body:
        found.sort(key=lambda pair: RECORDS[pair[0]]["date"], reverse=True)
    return found


class PretendElasticsearch(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers["Content-Length"])
        body = json.loads(self.rfile.read(length))
        found = run_search(body)
        hits = [
            {"_index": "search_logs", "_id": str(n), "_score": score, "_source": RECORDS[n]}
            for n, score in found[: body.get("size", 10)]
        ]
        answer = {"hits": {"total": {"value": len(found), "relation": "eq"}, "hits": hits}}
        data = json.dumps(answer).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass                         # keep the output clean


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), PretendElasticsearch)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    print("1. Part of the inverted index (token -> record numbers)")
    for token in ["浦", "首", "机", "airport"]:
        print(f"   {token}: {sorted(INDEX[token])}")

    print("\n2. Two ways to search for 首都机场")
    term = {"query": {"term": {"query.keyword": {"value": "首都机场"}}}}
    match = {"query": {"match": {"query": "首都机场"}}}
    print("   term  (whole value equal):")
    for hit in es_search(base_url, term):
        print("     ", hit["_source"]["query"])
    print("   match (any shared token, best first):")
    for hit in es_search(base_url, match):
        print("     ", hit["_source"]["query"], "score", hit["_score"])

    print("\n3. The text file and the search server give the same answer")
    queries = [record["query"] for record in RECORDS] + ["heathrow airport", "青岛流亭机场"]
    for query in queries:
        same = sources.own_log_source(query) == es_log_source(query, base_url)
        print(f"   {query}: same = {same}")
    print("   Example:", es_log_source("首都机场", base_url))

    server.shutdown()
    server.server_close()
