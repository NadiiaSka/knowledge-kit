"""Ask the configured AI agent a question about the library."""

from kit import html
from kit.core import ask

TITLE = "Ask"
ORDER = 30


def handle(request):
    question = request.form.get("question", request.query.get("question", "")).strip()
    body = _form(question)
    if not question:
        return html.page(request, "Ask", body)

    answer, passages = ask.ask(question, request.config)
    if not passages:
        body += '<div class="card"><p>Nothing in your library matches this question</p></div>'
        return html.page(request, "Ask", body)

    body += '<div class="card"><h2>Answer</h2>'
    body += f"<p>{html.escape(answer)}</p></div>"
    body += '<div class="card"><h2>Sources</h2>'
    for passage in passages:
        body += (
            "<article>"
            f"<h3>{html.escape(_citation(passage))}</h3>"
            f"<p>{html.escape(passage.get('passage', passage.get('text', '')))}</p>"
            "</article>"
        )
    body += "</div>"
    return html.page(request, "Ask", body)


def _form(question: str) -> str:
    return (
        '<form method="post" action="/ask">'
        '<label for="question">Question</label>'
        f'<input id="question" name="question" type="text" value="{html.escape(question)}">'
        '<button type="submit">Ask</button>'
        "</form>"
    )


def _citation(passage: dict) -> str:
    title = passage.get("title", "Document")
    section = passage.get("section", "")
    line = passage.get("line")
    if section and line is not None:
        return f"{title} > {section}, line {line}"
    if section:
        return f"{title} > {section}"
    if line is not None:
        return f"{title} > line {line}"
    return title
