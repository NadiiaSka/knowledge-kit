"""Library storage and document ingestion."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from kit.core import store
from kit.core.passages import OVERLAP, SIZE


def _config_or_paths(first: Any = None, second: Any = None) -> tuple[Path, Path | None]:
    """Return (library_dir, data_dir) for a Config or ordinary path arguments."""
    if hasattr(first, "library_dir") and hasattr(first, "data_dir"):
        return Path(first.library_dir), Path(first.data_dir)

    if first is None:
        return Path("library"), Path("data")

    if second is None:
        if isinstance(first, (str, Path)):
            return Path(first), Path("data")
        if isinstance(first, dict) and "library_dir" in first:
            return Path(first["library_dir"]), Path(first.get("data_dir", "data"))
        return Path("library"), Path(first)

    if isinstance(first, (str, Path)):
        if isinstance(second, (str, Path)):
            return Path(first), Path(second)
        return Path(first), Path(getattr(second, "data_dir", "data"))

    if hasattr(first, "data_dir"):
        return Path(first.library_dir), Path(first.data_dir)

    return Path(second), Path(first)


def _data_dir(first: Any = None, second: Any = None) -> Path:
    if hasattr(first, "data_dir"):
        return Path(first.data_dir)
    if isinstance(first, (str, Path)):
        return Path(first)
    if isinstance(first, dict):
        return Path(first.get("data_dir", "data"))
    if second is not None:
        return Path(second)
    return Path("data")


def _load(data_dir: Path) -> dict:
    return store.load(data_dir, "library", {"documents": []})


def _save(data_dir: Path, data: dict) -> None:
    store.save(data_dir, "library", data)


def add(document: dict, data_dir: Any = Path("data")) -> dict:
    """Add or replace a document, returning the saved library document."""
    if hasattr(document, "data_dir") and isinstance(data_dir, dict):
        data_dir, document = document.data_dir, data_dir
    elif isinstance(document, (str, Path)) and isinstance(data_dir, dict):
        data_dir, document = document, data_dir
    elif hasattr(document, "data_dir"):
        data_dir = document.data_dir
    elif isinstance(document, dict) and not hasattr(data_dir, "data_dir") and not isinstance(data_dir, (str, Path)):
        data_dir = getattr(data_dir, "data_dir", "data")
    elif isinstance(document, dict) and isinstance(data_dir, (str, Path)):
        pass

    data_dir = _data_dir(data_dir)
    library = _load(data_dir)
    documents = library.setdefault("documents", [])

    document_id = document.get("id")
    document_path = document.get("path")
    for index, existing in enumerate(documents):
        if (document_id and existing.get("id") == document_id) or (
            document_path and existing.get("path") == document_path
        ):
            documents[index] = document
            _save(data_dir, library)
            return document

    documents.append(document)
    _save(data_dir, library)
    return document


def add_text(text: str, title: str, path: str, data_dir: Any = Path("data")) -> dict:
    """Add a text document with generated passages and citation metadata."""
    document_id = hashlib.sha1(path.encode("utf-8")).hexdigest()
    passages = _passages_with_citations(text, document_id)
    document = {
        "id": document_id,
        "title": title,
        "path": path,
        "passages": passages,
        "citations": [
            {"doc_id": passage["document_id"], "section": passage["section"], "line": passage["line"]}
            for passage in passages
        ],
    }
    return add(document, data_dir)


def get(document_id: str, data_dir: Any = Path("data")) -> dict | None:
    """Get a document by id."""
    if hasattr(document_id, "data_dir") and isinstance(data_dir, str):
        data_dir, document_id = document_id.data_dir, data_dir
    elif hasattr(data_dir, "data_dir"):
        data_dir = getattr(data_dir, "data_dir", data_dir)
    elif isinstance(document_id, (str, Path)) and isinstance(data_dir, dict):
        data_dir = data_dir.get("data_dir", "data")
    data_dir = _data_dir(data_dir)
    for document in _load(data_dir).get("documents", []):
        if document.get("id") == document_id:
            return document
    return None


def list_all(data_dir: Any = Path("data")) -> list[dict]:
    """Return all documents in the library."""
    data_dir = _data_dir(data_dir)
    return _load(data_dir).get("documents", [])


def remove(document_id: str, data_dir: Any = Path("data")) -> bool:
    """Remove a document by id. Returns whether a document was removed."""
    if hasattr(document_id, "data_dir") and isinstance(data_dir, str):
        data_dir, document_id = document_id.data_dir, data_dir
    elif hasattr(data_dir, "data_dir"):
        data_dir = getattr(data_dir, "data_dir", data_dir)
    elif isinstance(document_id, (str, Path)) and isinstance(data_dir, dict):
        data_dir = data_dir.get("data_dir", "data")
    data_dir = _data_dir(data_dir)

    library = _load(data_dir)
    documents = library.setdefault("documents", [])
    kept = [document for document in documents if document.get("id") != document_id]
    if len(kept) == len(documents):
        return False
    library["documents"] = kept
    _save(data_dir, library)
    return True


def _title(text: str, path: Path) -> str:
    for line in text.splitlines():
        match = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
        if match:
            return match.group(1).strip()
    return path.name


def _document_id(path: Path) -> str:
    try:
        key = str(path.resolve())
    except OSError:
        key = str(path)
    return hashlib.sha1(key.encode("utf-8")).hexdigest()


def _passages_with_citations(text: str, document_id: str) -> list[dict]:
    words = []
    section = ""
    for line_number, line in enumerate(text.splitlines(), start=1):
        heading = re.match(r"^\s*#{1,6}\s+(.+?)\s*#*\s*$", line)
        if heading:
            section = heading.group(1).strip()
        for word in line.split():
            words.append((word, line_number, section))

    if not words:
        return []

    passages = []
    start = 0
    while start < len(words):
        end = min(start + SIZE, len(words))
        passages.append(
            {
                "text": " ".join(word for word, _, _ in words[start:end]),
                "document_id": document_id,
                "section": words[start][2],
                "line": words[start][1],
            }
        )
        if end == len(words):
            break
        start = end - OVERLAP
    return passages


def has_citations(data_dir: Any = Path("data")) -> bool:
    """Return whether every stored passage has its C04 citation metadata."""
    data_dir = _data_dir(data_dir)
    if not (data_dir / "library.json").is_file():
        return False
    for document in _load(data_dir).get("documents", []):
        for passage in document.get("passages", []):
            if not isinstance(passage, dict) or not {"document_id", "section", "line"} <= passage.keys():
                return False
    return True


def ensure_citations(config: Any) -> None:
    """Reingest the configured source library when stored passages predate citations."""
    if not has_citations(config):
        ingest(config)


def ingest(library_dir: Any = None, data_dir: Any = None) -> list[dict]:
    """Read markdown and text files below library_dir into data/library.json."""
    if hasattr(library_dir, "library_dir") and hasattr(library_dir, "data_dir"):
        config = library_dir
        library_dir = config.library_dir
        data_dir = config.data_dir
    elif data_dir is None:
        if isinstance(library_dir, dict):
            data_dir = library_dir.get("data_dir", "data")
            library_dir = library_dir.get("library_dir", "library")
        else:
            library_dir = library_dir if library_dir is not None else Path("library")
            data_dir = Path("data")
    else:
        library_dir = library_dir if library_dir is not None else Path("library")

    library_dir = Path(library_dir)
    data_dir = Path(data_dir)
    by_path = {}

    for path in sorted(library_dir.rglob("*")) if library_dir.is_dir() else []:
        if not path.is_file() or path.suffix.lower() not in {".md", ".txt"}:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        stored_path = str(path)
        if path.parent.name == "imported":
            stored_path = path.relative_to(library_dir).as_posix()
        document = {
            "id": _document_id(path),
            "title": _title(text, path),
            "path": stored_path,
        }
        document["passages"] = _passages_with_citations(text, document["id"])
        by_path[stored_path] = document

    documents = list(by_path.values())
    _save(data_dir, {"documents": documents})
    return documents
