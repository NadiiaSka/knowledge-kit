"""Search the ingested library by keyword."""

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
        section = result["section"]
        line = result["line"]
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


def _form(query: str) -> str:
    return (
        '<form method="get" action="/search">'
        '<label for="q">Query</label>'
        f'<input id="q" name="q" type="text" value="{html.escape(query)}">'
        '<button type="submit">Search</button>'
        "</form>"
    )
