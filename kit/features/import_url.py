"""Import a web page into the library."""

from __future__ import annotations

import hashlib
import re
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

from kit import html
from kit.core import library

TITLE = "Import"
ORDER = 15

FOLDER = "imported"
TIMEOUT = 20
MAX_BYTES = 5 * 1024 * 1024

SKIP = {"head", "noscript", "script", "style", "svg", "template"}
BLOCK = {
    "address", "article", "aside", "blockquote", "br", "dd", "div", "dl", "dt", "figcaption",
    "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li",
    "main", "nav", "ol", "p", "pre", "section", "table", "td", "th", "tr", "ul",
}


class _TextParser(HTMLParser):
    """Collect visible text, the page title, and the first heading."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0
        self.in_title = False
        self.in_h1 = False
        self.title = ""
        self.h1 = ""

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag == "title":
            self.in_title = True
        elif tag in SKIP:
            self.skip_depth += 1
        if tag == "h1" and not self.h1:
            self.in_h1 = True
        if tag in BLOCK:
            self.parts.append("\n")

    def handle_startendtag(self, tag: str, attrs) -> None:
        if tag.lower() in BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self.in_title = False
        elif tag in SKIP and self.skip_depth:
            self.skip_depth -= 1
        if tag == "h1":
            self.in_h1 = False
        if tag in BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data
            return
        if self.skip_depth:
            return
        if self.in_h1:
            self.h1 += data
        self.parts.append(data)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def html_to_text(page: str) -> tuple[str, str]:
    parser = _TextParser()
    parser.feed(page)
    parser.close()
    lines = (_clean(line) for line in "".join(parser.parts).split("\n"))
    text = "\n".join(line for line in lines if line)
    return _clean(parser.title) or _clean(parser.h1), text


def fetch(url: str, timeout: float = TIMEOUT) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "KnowledgeKit/1.0"})
    with urlopen(request, timeout=timeout) as response:
        content_type = response.headers.get_content_type()
        if not content_type.startswith("text/") and "html" not in content_type:
            raise ValueError(f"The page is {content_type}, not HTML or text")
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("The page is larger than 5 MB")
        charset = response.headers.get_content_charset() or "utf-8"
    return data.decode(charset, errors="replace")


def file_name(url: str) -> str:
    parsed = urlparse(url)
    words = re.sub(r"[^a-z0-9]+", "-", f"{parsed.netloc}{parsed.path}".lower()).strip("-")[:60].strip("-")
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    return f"{words or 'page'}-{digest}.md"


def import_url(url: str, config) -> dict:
    url = url.strip()
    parsed = urlparse(url)
    if not url:
        raise ValueError("Type an address")
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("The address must start with http:// or https://")

    title, text = html_to_text(fetch(url, TIMEOUT))
    if not text:
        raise ValueError("The page has no text")
    title = title or url

    relative_path = f"{FOLDER}/{file_name(url)}"
    path = Path(config.library_dir) / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {title}\n\nSource: {url}\n\n{text}\n", encoding="utf-8")
    return library.add_text(f"# {title}\n\nSource: {url}\n\n{text}", title, relative_path, config)


def form(url: str = "") -> str:
    return (
        '<form method="post" action="/import-url">'
        f'<input type="text" name="url" value="{html.escape(url)}" placeholder="https://..." autofocus>'
        " <button type=\"submit\">Add</button></form>"
    )


def handle(request):
    if request.method != "POST":
        return html.page(request, TITLE, "<p>Add a web page to your library from its address.</p>" + form())

    url = request.form.get("url", "")
    try:
        document = import_url(url, request.config)
    except OSError as error:
        message = f"The app could not load this page. {error}"
    except ValueError as error:
        message = str(error)
    else:
        body = (
            f'<div class="card"><p>Added <strong>{html.escape(document["title"])}</strong> '
            f'with {len(document["passages"])} passages.</p>'
            f'<p class="cite">{html.escape(document["path"])}</p></div>' + form()
        )
        return html.page(request, TITLE, body)
    body = f'<p class="error">{html.escape(message)}</p>' + form(url)
    return html.page(request, TITLE, body)
