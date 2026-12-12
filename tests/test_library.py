import tempfile
import unittest
from pathlib import Path

from kit.app import App, Request
from kit.config import Config
from kit.core import library, store


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.library_dir = root / "library"
        self.data_dir = root / "data"
        self.library_dir.mkdir()
        (self.library_dir / "a.md").write_text("# Alpha\none two three", encoding="utf-8")
        (self.library_dir / "nested").mkdir()
        (self.library_dir / "nested" / "b.txt").write_text("plain text", encoding="utf-8")
        self.config = Config(data_dir=self.data_dir, library_dir=self.library_dir)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ingests_markdown_and_text_recursively(self):
        documents = library.ingest(self.config)

        self.assertEqual(len(documents), 2)
        by_title = {document["title"]: document for document in documents}
        self.assertIn("Alpha", by_title)
        self.assertIn("b.txt", by_title)
        self.assertIn("passages", by_title["Alpha"])

    def test_ingesting_twice_has_no_duplicates(self):
        library.ingest(self.config)
        documents = library.ingest(self.config)

        self.assertEqual(len(documents), 2)

    def test_passages_keep_document_section_and_start_line(self):
        documents = library.ingest(self.config)
        alpha = next(document for document in documents if document["title"] == "Alpha")

        self.assertEqual(alpha["passages"], [{
            "text": "# Alpha one two three",
            "document_id": alpha["id"],
            "section": "Alpha",
            "line": 1,
        }])

    def test_legacy_library_is_reingested_with_citations(self):
        store.save(self.data_dir, "library", {
            "documents": [{
                "id": "legacy",
                "title": "Old",
                "path": "old.md",
                "passages": ["old passage"],
            }]
        })

        library.ensure_citations(self.config)

        documents = library.list_all(self.config)
        self.assertEqual(len(documents), 2)
        self.assertTrue(all(
            isinstance(passage, dict) and {"document_id", "section", "line"} <= passage.keys()
            for document in documents
            for passage in document["passages"]
        ))

    def test_add_get_list_and_remove(self):
        document = {"id": "one", "title": "One", "path": "one.md", "passages": ["one"]}
        library.add(document, self.config)

        self.assertEqual(library.get("one", self.config)["title"], "One")
        self.assertEqual(len(library.list_all(self.config)), 1)
        self.assertTrue(library.remove("one", self.config))
        self.assertIsNone(library.get("one", self.config))

    def test_home_has_ingest_button(self):
        response = App(features=[]).dispatch(Request(method="GET", path="/", config=self.config))

        self.assertIn("0 documents", response.body)
        self.assertIn("Ingest", response.body)


if __name__ == "__main__":
    unittest.main()
