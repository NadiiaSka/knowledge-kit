"""Run the configured headless AI agent."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any


def run(prompt: str, config: Any) -> str:
    """Run the configured agent in an empty temporary directory."""
    command, stdin = config.command_for(prompt)
    environment = os.environ.copy()
    project_root = str(Path(__file__).resolve().parents[2])
    existing_pythonpath = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = (
        project_root
        if not existing_pythonpath
        else project_root + os.pathsep + existing_pythonpath
    )

    with tempfile.TemporaryDirectory() as working_directory:
        try:
            completed = subprocess.run(
                command,
                cwd=working_directory,
                input=stdin,
                capture_output=True,
                text=True,
                timeout=config.agent_timeout,
                env=environment,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise TimeoutError(f"Agent timed out after {config.agent_timeout:g} seconds") from error
        except OSError as error:
            raise RuntimeError(f"Could not start agent: {error}") from error

    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip()
        message = f"Agent failed with exit code {completed.returncode}"
        if detail:
            message += f": {detail}"
        raise RuntimeError(message)
    return completed.stdout.strip()
