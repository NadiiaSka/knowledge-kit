import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.request import urlopen

from kit.app import App, Request
from kit.config import Config
from kit.core import library
from kit.features import import_url


class ImportUrlTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.config = Config(data_dir=root / "data", library_dir=root / "library")
        self.fixture = Path(__file__).parent / "fixtures" / "import_page.html"
        self.address = "https://example.test/page"

    def tearDown(self):
        self.tmp.cleanup()

    def _request(self, method="GET", form=None):
        return Request(method=method, path="/import-url", form=form or {}, config=self.config)

    def _fixture_response(self, address, timeout):
        return urlopen(self.fixture.as_uri(), timeout=timeout)

    def test_page_has_address_field_and_add_button(self):
        response = App().dispatch(self._request())

        self.assertIn('name="url"', response.body)
        self.assertIn(">Add</button>", response.body)

    def test_import_removes_tags_keeps_title_and_makes_passages(self):
        with mock.patch.object(import_url, "urlopen", self._fixture_response):
            response = App().dispatch(self._request("POST", {"url": self.address}))

        [document] = library.list_all(self.config)
        self.assertEqual(document["title"], "Retrieval & Generation Basics")
        text = " ".join(passage["text"] for passage in document["passages"])
        self.assertIn("It finds passages in a library.", text)
        self.assertIn("It cites each passage <by number>.", text)
        self.assertNotIn("<strong>", text)
        self.assertNotIn("secretScript", text)
        self.assertIn("Retrieval &amp; Generation Basics", response.body)

    def test_failed_page_shows_error_without_changing_library(self):
        before = library.list_all(self.config)
        with mock.patch.object(import_url, "urlopen", side_effect=OSError("unavailable")):
            response = App().dispatch(self._request("POST", {"url": self.address}))

        self.assertIn('class="error"', response.body)
        self.assertIn("unavailable", response.body)
        self.assertEqual(library.list_all(self.config), before)


if __name__ == "__main__":
    unittest.main()
