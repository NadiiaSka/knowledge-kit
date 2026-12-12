import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from kit.app import App, Request
from kit.config import Config
from kit.core import agent, store


class AskTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.config = Config(data_dir=root / "data", library_dir=root / "library")
        self.config.library_dir.mkdir()
        self.app = App()

    def tearDown(self):
        self.tmp.cleanup()

    def post(self, question):
        request = Request(
            method="POST",
            path="/ask",
            form={"question": question},
            config=self.config,
        )
        with contextlib.redirect_stderr(io.StringIO()):
            return self.app.dispatch(request)

    def add_documents(self, *passages):
        store.save(
            self.config.data_dir,
            "library",
            {
                "documents": [
                    {
                        "id": str(index),
                        "title": f"Document {index}",
                        "passages": [
                            {
                                "text": passage,
                                "document_id": str(index),
                                "section": "Section",
                                "line": index,
                            }
                        ],
                    }
                    for index, passage in enumerate(passages, start=1)
                ]
            },
        )

    def test_ask_page_shows_question_field(self):
        response = self.post("")
        self.assertEqual(response.status, 200)
        self.assertIn('name="question"', response.body)

    def test_prompt_contains_question_and_five_best_passages(self):
        self.add_documents(
            "Python functions make reusable code.",
            "Python modules organize code.",
            "Python tests check behavior.",
            "Python types document interfaces.",
            "Python files use indentation.",
            "Unrelated text.",
        )
        log_path = Path(self.tmp.name) / "prompt.txt"
        old_log = os.environ.get("KIT_FAKE_LOG")
        os.environ["KIT_FAKE_LOG"] = str(log_path)
        try:
            response = self.post("How does Python organize code?")
        finally:
            if old_log is None:
                os.environ.pop("KIT_FAKE_LOG", None)
            else:
                os.environ["KIT_FAKE_LOG"] = old_log

        self.assertEqual(response.status, 200)
        prompt = log_path.read_text(encoding="utf-8")
        self.assertIn("How does Python organize code?", prompt)
        for passage in [
            "Python functions make reusable code.",
            "Python modules organize code.",
            "Python tests check behavior.",
            "Python types document interfaces.",
            "Python files use indentation.",
        ]:
            self.assertIn(passage, prompt)
        self.assertNotIn("Unrelated text.", prompt)

    def test_answer_shows_citations_and_escapes_agent_output(self):
        self.add_documents("Python organizes code in modules.")
        old_reply = os.environ.get("KIT_FAKE_REPLY")
        os.environ["KIT_FAKE_REPLY"] = "<script>bad</script> [1]"
        try:
            response = self.post("How does Python organize code?")
        finally:
            if old_reply is None:
                os.environ.pop("KIT_FAKE_REPLY", None)
            else:
                os.environ["KIT_FAKE_REPLY"] = old_reply

        self.assertIn("&lt;script&gt;bad&lt;/script&gt;", response.body)
        self.assertNotIn("<script>bad</script>", response.body)
        self.assertIn("Document 1 &gt; Section, line 1", response.body)

    def test_no_matches_do_not_run_agent(self):
        self.add_documents("Python organizes code in modules.")
        log_path = Path(self.tmp.name) / "prompt.txt"
        old_log = os.environ.get("KIT_FAKE_LOG")
        os.environ["KIT_FAKE_LOG"] = str(log_path)
        try:
            response = self.post("astronomy")
        finally:
            if old_log is None:
                os.environ.pop("KIT_FAKE_LOG", None)
            else:
                os.environ["KIT_FAKE_LOG"] = old_log

        self.assertIn("Nothing in your library matches this question", response.body)
        self.assertFalse(log_path.exists())

    def test_agent_failure_shows_error_page(self):
        self.add_documents("Python organizes code in modules.")
        old_exit = os.environ.get("KIT_FAKE_EXIT")
        os.environ["KIT_FAKE_EXIT"] = "1"
        try:
            response = self.post("How does Python organize code?")
        finally:
            if old_exit is None:
                os.environ.pop("KIT_FAKE_EXIT", None)
            else:
                os.environ["KIT_FAKE_EXIT"] = old_exit

        self.assertEqual(response.status, 500)
        self.assertIn("Agent failed", response.body)

    def test_agent_timeout_is_reported(self):
        self.add_documents("Python organizes code in modules.")
        old_sleep = os.environ.get("KIT_FAKE_SLEEP")
        os.environ["KIT_FAKE_SLEEP"] = "0.1"
        self.config.agent_timeout = 0.01
        try:
            response = self.post("How does Python organize code?")
        finally:
            if old_sleep is None:
                os.environ.pop("KIT_FAKE_SLEEP", None)
            else:
                os.environ["KIT_FAKE_SLEEP"] = old_sleep

        self.assertEqual(response.status, 500)
        self.assertIn("Agent timed out", response.body)

    def test_agent_runs_in_empty_directory_with_project_on_pythonpath(self):
        marker = Path(self.tmp.name) / "agent-info.json"
        command = [
            "{python}",
            "-c",
            (
                "import json, os, pathlib; "
                f"p=pathlib.Path({str(marker)!r}); "
                "p.write_text(json.dumps({'cwd': os.getcwd(), "
                "'has_kit': pathlib.Path(os.environ['PYTHONPATH'].split(os.pathsep)[0], "
                "'kit').is_dir()}))"
            ),
        ]
        self.config.agent_command = command
        self.config.agent_timeout = 1

        result = agent.run("test prompt", self.config)
        self.assertEqual(result, "")
        info = json.loads(marker.read_text(encoding="utf-8"))
        self.assertTrue(info["has_kit"])
        self.assertNotEqual(Path(info["cwd"]).resolve(), Path.cwd().resolve())


if __name__ == "__main__":
    unittest.main()
