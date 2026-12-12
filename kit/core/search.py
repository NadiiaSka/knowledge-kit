"""Keyword search over ingested library documents."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Iterable

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "has", "he", "in", "is", "it", "its", "of", "on", "or", "that", "the",
    "their", "there", "to", "was", "were", "with",
}


def _words(text: str) -> list[str]:
    return [
        word
        for word in re.findall(r"[^\W_]+(?:['-][^\W_]+)*", text.lower(), flags=re.UNICODE)
        if word not in STOP_WORDS
    ]


def keyword_score(query: str, passage: str, corpus: Iterable[str] | None = None) -> float:
    """Return a BM25-style keyword score for one passage."""
    query_words = _words(query)
    passage_words = _words(passage)
    if not query_words or not passage_words:
        return 0.0

    passages = list(corpus) if corpus is not None else [passage]
    passage_count = len(passages)
    document_frequency: dict[str, int] = {}
    for word in set(query_words):
        document_frequency[word] = sum(
            1 for document in passages if word in set(_words(document))
        )

    average_length = sum(len(_words(document)) for document in passages) / max(passage_count, 1)
    average_length = average_length or 1.0
    frequencies = Counter(passage_words)
    passage_length = len(passage_words)
    score = 0.0
    k1 = 1.2
    b = 0.75

    for word in set(query_words):
        frequency = frequencies[word]
        if frequency == 0:
            continue
        frequency_document = document_frequency.get(word, 0)
        inverse_document_frequency = math.log(
            1 + (passage_count - frequency_document + 0.5) / (frequency_document + 0.5)
        )
        normalization = k1 * (1 - b + b * passage_length / average_length)
        score += inverse_document_frequency * (
            frequency * (k1 + 1) / (frequency + normalization)
        )

    return round(score, 6)


def score_passage(query: str, passage: str, corpus: Iterable[str] | None = None) -> float:
    return keyword_score(query, passage, corpus)


def search(query: str, documents: list[dict] | Iterable[str], limit: int = 10) -> list[dict]:
    """Search library documents and return up to `limit` scored passages."""
    if not query or not query.strip():
        return []

    if isinstance(documents, dict):
        documents = documents.get("documents", [])

    flat_documents: list[dict] = []
    for item in documents:
        if isinstance(item, str):
            flat_documents.append({"title": "Document", "passage": item})
            continue
        title = item.get("title", "Document")
        passages = item.get("passages", [])
        for passage in passages:
            if isinstance(passage, dict):
                flat_documents.append(
                    {
                        "title": title,
                        "passage": passage.get("text", ""),
                        "document_id": passage.get("document_id", item.get("id")),
                        "section": passage.get("section", ""),
                        "line": passage.get("line"),
                        "path": item.get("path"),
                    }
                )
            else:
                flat_documents.append(
                    {
                        "title": title,
                        "passage": passage,
                        "document_id": item.get("id"),
                        "section": "",
                        "line": None,
                        "path": item.get("path"),
                    }
                )

    corpus = [item["passage"] for item in flat_documents]
    results = []
    for item in flat_documents:
        passage = item["passage"]
        score = keyword_score(query, passage, corpus)
        if score > 0:
            results.append({
                "title": item["title"],
                "score": score,
                "passage": passage,
                "text": passage,
                "document_id": item.get("document_id"),
                "section": item.get("section", ""),
                "line": item.get("line"),
                "path": item.get("path"),
            })

    results.sort(key=lambda result: (-result["score"], result["title"], result["passage"]))
    return results[: min(limit, 10)]


def search_passages(query: str, documents: list[dict] | Iterable[str], limit: int = 10) -> list[dict]:
    return search(query, documents, limit)
