"""Ingest documents from the configured library folder."""

from kit import html
from kit.core import library

TITLE = "Ingest"
ORDER = 98


def handle(request):
    documents = library.ingest(request.config)
    count = len(documents)
    body = f'<div class="card"><p><strong>{count} documents</strong> in your library.</p></div>'
    body += '<form action="/ingest" method="post"><button type="submit">Ingest again</button></form>'
    return html.page(request, "Ingest", body)
