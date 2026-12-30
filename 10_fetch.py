"""Stage 4: crawling basics.

A crawler does two things:

    fetch(url)          download a page           -> HTML text
    parse_results(html) pull the values out of it -> list of names

competitor_web_source() puts them together and answers in the same six keys
as competitor_source() in 08_sources.py, which reads a text file.

The "competitor website" here is a pretend one. This file starts it on your
own computer, so nothing depends on a real site. Before crawling a real
site, check its terms of use and its robots.txt.
"""
import threading
from html import escape
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import import_module
from urllib.error import URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import urlopen

sources = import_module("08_sources")


# ---------------------------------------------------------------------
# The crawler
# ---------------------------------------------------------------------
def fetch(url: str) -> str:
    """Download a page and return its HTML as text."""
    # timeout: give up after 10 seconds, so a slow site can't freeze us.
    with urlopen(url, timeout=10) as response:
        data = response.read()       # a network sends bytes, not text
    return data.decode("utf-8")      # bytes -> text


class ResultParser(HTMLParser):
    """Collect the text of every <li class="result">...</li>.

    HTMLParser reads the page from start to end and calls these methods as
    it meets each opening tag, piece of text and closing tag.
    """

    def __init__(self):
        super().__init__()
        self.inside_result = False
        self.names = []

    def handle_starttag(self, tag, attrs):
        if tag == "li" and dict(attrs).get("class") == "result":
            self.inside_result = True
            self.names.append("")

    def handle_data(self, data):
        if self.inside_result:
            self.names[-1] += data

    def handle_endtag(self, tag):
        if tag == "li":
            self.inside_result = False


def parse_results(html: str) -> list[str]:
    """Return the names of the search results on the page, in order."""
    parser = ResultParser()
    parser.feed(html)
    return [name.strip() for name in parser.names]


def competitor_web_source(query: str, base_url: str) -> dict:
    """Ask the competitor's website, and answer in the unified shape.

    If the site can't be reached, fetch() raises URLError and we let it
    through. Returning found=False would be a lie: it means "we looked and
    there is no record", but here we never managed to look.
    """
    # urlencode makes the text safe for a URL: 浦东 -> %E6%B5%A6%E4%B8%9C
    url = f"{base_url}/search?{urlencode({'q': query})}"
    names = parse_results(fetch(url))
    return {
        "source": "competitor",
        "query": query,
        "language": None,
        "found": True,               # the site answered, even if with 0 results
        "result_count": len(names),
        "top": names[0] if names else None,
    }


# ---------------------------------------------------------------------
# The pretend competitor website (you can skip reading this part)
# ---------------------------------------------------------------------
SITE_DATA = {
    "浦东机场": ["上海浦东国际机场 PVG", "浦东机场T1航站楼", "浦东机场T2航站楼"],
    "首都机场": ["北京首都国际机场 PEK", "首都机场T3航站楼"],
    "Heathrow Airport": ["London Heathrow Airport LHR", "Heathrow Terminal 5"],
}


class PretendSite(BaseHTTPRequestHandler):
    def do_GET(self):
        query = parse_qs(urlparse(self.path).query).get("q", [""])[0]
        items = "\n".join(
            f'    <li class="result">{escape(name)}</li>'
            for name in SITE_DATA.get(query, [])
        )
        html = f"""<!doctype html>
<html>
<body>
  <h1>Search: {escape(query)}</h1>
  <ul>
{items}
  </ul>
</body>
</html>"""
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass                         # keep the output clean


if __name__ == "__main__":
    # Port 0 means "any free port". The site runs in a background thread.
    server = ThreadingHTTPServer(("127.0.0.1", 0), PretendSite)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"

    print("1. What fetch() downloads for 首都机场")
    html = fetch(f"{base_url}/search?{urlencode({'q': '首都机场'})}")
    print(html)

    print("\n2. What parse_results() pulls out of it")
    print("  ", parse_results(html))

    print("\n3. The text file and the website give the same answer")
    for query in ["浦东机场", "首都机场", "Heathrow Airport", "asdfgh123"]:
        from_file = sources.competitor_source(query)
        from_web = competitor_web_source(query, base_url)
        print(f"   {query}: same = {from_file == from_web}")
        print("     ", from_web)

    print("\n4. What happens when the site is down")
    server.shutdown()
    server.server_close()
    try:
        competitor_web_source("浦东机场", base_url)
    except URLError as error:
        print("   URLError:", error.reason)
