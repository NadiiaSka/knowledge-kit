"""Build prompts and ask the configured agent about the library."""

from __future__ import annotations

from typing import Any

from kit.core import agent, library, search


def build_prompt(question: str, passages: list[dict]) -> str:
    """Build an answer prompt from a question and its best matching passages."""
    numbered = "\n\n".join(
        f"[{index}] {item.get('passage', item.get('text', ''))}"
        for index, item in enumerate(passages, start=1)
    )
    return (
        "Answer the question using only the passages below. "
        "Cite the passages you use by number, such as [1].\n\n"
        f"Question: {question}\n\n"
        f"Passages:\n{numbered}"
    )


def find_passages(question: str, config: Any) -> list[dict]:
    """Return up to five best passages for a question."""
    return search.search(question, library.list_all(config), limit=5)


def ask(question: str, config: Any) -> tuple[str, list[dict]]:
    """Ask the configured agent and return its answer with supporting passages."""
    passages = find_passages(question, config)
    if not passages:
        return "", []
    answer = agent.run(build_prompt(question, passages), config)
    return answer, passages
