import tempfile
import unittest
from pathlib import Path

from kit.app import App, Request
from kit.config import Config
from kit.core import library, search


class SearchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.config = Config(data_dir=root / "data", library_dir=root / "library")

    def tearDown(self):
        self.tmp.cleanup()

    def test_case_is_ignored(self):
        corpus = ["RAG retrieves passages"]
        lower = search.keyword_score("rag", corpus[0], corpus)
        upper = search.keyword_score("RAG", corpus[0], corpus)
        self.assertEqual(lower, upper)

    def test_common_words_do_not_score(self):
        self.assertEqual(search.keyword_score("the and is", "the and is"), 0.0)

    def test_search_returns_ranked_results_and_excludes_zero_scores(self):
        documents = [
            {"title": "A", "passages": ["rag rag search", "cooking recipe"]},
            {"title": "B", "passages": ["rag search engine"]},
        ]
        results = search.search("rag", documents)
        self.assertTrue(results)
        self.assertLessEqual(len(results), 10)
        self.assertTrue(all(result["score"] > 0 for result in results))
        self.assertGreaterEqual(results[0]["score"], results[-1]["score"])

    def test_empty_query_shows_type_a_query(self):
        response = App().dispatch(Request(method="GET", path="/search", config=self.config))
        self.assertIn("Type a query", response.body)

    def test_search_feature_shows_no_results(self):
        response = App().dispatch(Request(method="GET", path="/search", query={"q": "missing"}, config=self.config))
        self.assertIn("No results", response.body)

    def test_result_shows_section_and_line_citation(self):
        self.config.library_dir.mkdir()
        (self.config.library_dir / "source.md").write_text(
            "# Source\n## Details\nrareterm appears here", encoding="utf-8"
        )
        library.ingest(self.config)

        response = App().dispatch(
            Request(method="GET", path="/search", query={"q": "rareterm"}, config=self.config)
        )

        self.assertIn("Source &gt; Details, line 3", response.body)


if __name__ == "__main__":
    unittest.main()
