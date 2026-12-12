"""The app: it sends each request to the feature page for its path.

Tests use App.dispatch directly. They do not need a running server.
"""

from __future__ import annotations

import sys
import traceback
from dataclasses import dataclass, field
from types import ModuleType

from kit import html
from kit.config import Config
from kit.core import store


@dataclass
class Request:
    method: str = "GET"
    path: str = "/"
    query: dict[str, str] = field(default_factory=dict)
    form: dict[str, str] = field(default_factory=dict)
    config: Config = field(default_factory=Config)
    menu: list[tuple[str, str]] = field(default_factory=list)


@dataclass
class Response:
    body: str | bytes = ""
    status: int = 200
    content_type: str = "text/html; charset=utf-8"
    headers: dict[str, str] = field(default_factory=dict)


def slug_of(feature: ModuleType) -> str:
    """The page path of a feature: SLUG, or the module name with "_" changed to "-"."""
    slug = getattr(feature, "SLUG", None)
    return slug or feature.__name__.rsplit(".", 1)[-1].replace("_", "-")


class App:
    def __init__(self, features: list | None = None):
        if features is None:
            from kit.features import discover

            features = discover()
        self.features = {slug_of(feature): feature for feature in features}
        visible = [f for f in features if getattr(f, "MENU", True)]
        visible.sort(key=lambda f: (getattr(f, "ORDER", 50), getattr(f, "TITLE", slug_of(f))))
        self.menu = [(f"/{slug_of(f)}", getattr(f, "TITLE", slug_of(f))) for f in visible]

    def dispatch(self, request: Request) -> Response:
        request.menu = self.menu
        path = request.path.rstrip("/") or "/"
        if path == "/":
            return self.home(request)
        feature = self.features.get(path.lstrip("/"))
        if feature is None:
            return html.page(request, "Page not found", "<p>This page does not exist.</p>", status=404)
        try:
            return feature.handle(request)
        except Exception as error:  # An error shows a message. It does not stop the app.
            traceback.print_exc(file=sys.stderr)
            body = f'<p class="error">{html.escape(f"{type(error).__name__}: {error}")}</p>'
            return html.page(request, "Something went wrong", body, status=500)

    def home(self, request: Request) -> Response:
        library = store.load(request.config.data_dir, "library", {"documents": []})
        count = len(library.get("documents", []))
        body = (
            f'<div class="card"><p><strong>{count} documents</strong> in your library.</p></div>'
            '<form action="/ingest" method="post">'
            '<button type="submit">Ingest</button>'
            "</form>"
            "<p>Each feature in the menu is one card from BACKLOG.md. "
            'See <a href="/help">Help</a> for how to add a feature.</p>'
        )
        return html.page(request, "Home", body)
