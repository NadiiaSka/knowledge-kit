"""Search the ingested library by keyword."""

import re
from pathlib import Path

from kit import html
from kit.core import library, search

TITLE = "Search"
ORDER = 20


def handle(request):
    query = request.form.get("q", request.query.get("q", "")).strip()
    if not query:
        body = '<div class="card"><p>Type a query</p></div>'
        body += _form(query)
        return html.page(request, "Search", body)

    results = search.search(query, library.list_all(request.config))
    body = _form(query)
    if not results:
        body += '<div class="card"><p>No results</p></div>'
        return html.page(request, "Search", body)

    parts = ['<div class="card">']
    for result in results:
        section, line = _citation(result, query)
        location = (
            f"{result['title']} > {section}, line {line}"
            if section
            else f"{result['title']} > line {line}"
            if line is not None
            else result["title"]
        )
        parts.append(
            "<article>"
            f"<h2>{html.escape(location)}</h2>"
            f"<p><strong>Score:</strong> {result['score']:.6f}</p>"
            f"<p>{html.escape(result['passage'])}</p>"
            "</article>"
        )
    parts.append("</div>")
    body += "".join(parts)
    return html.page(request, "Search", body)


def _citation(result: dict, query: str) -> tuple[str, int | None]:
    path = result.get("path")
    if path:
        try:
            lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            lines = []
        terms = set(re.findall(r"[^\W_]+", query.lower(), flags=re.UNICODE))
        section = ""
        for line_number, text in enumerate(lines, start=1):
            heading = re.match(r"^\s*#{1,6}\s+(.+?)\s*#*\s*$", text)
            if heading:
                section = heading.group(1).strip()
            if terms and terms.intersection(re.findall(r"[^\W_]+", text.lower(), flags=re.UNICODE)):
                return section, line_number
    return result["section"], result["line"]


def _form(query: str) -> str:
    return (
        '<form method="get" action="/search">'
        '<label for="q">Query</label>'
        f'<input id="q" name="q" type="text" value="{html.escape(query)}">'
        '<button type="submit">Search</button>'
        "</form>"
    )
