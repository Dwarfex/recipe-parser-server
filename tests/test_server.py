import json
from http.client import HTTPConnection
import threading
import unittest
from urllib.request import Request, urlopen
from unittest.mock import patch

from waitress import create_server

from app import MAX_REQUEST_BODY_SIZE, SERVER_OPTIONS, app


class StubScraper:
    def to_json(self):
        return json.dumps({"recipe": "x" * (2 * 1024 * 1024)})


class WaitressBufferingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(
            app,
            host="127.0.0.1",
            port=0,
            **SERVER_OPTIONS,
        )
        cls.port = cls.server.socket.getsockname()[1]
        cls.server_thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.server_thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.close()
        cls.server_thread.join(timeout=5)

    def test_large_request_and_response_stay_out_of_temporary_files(self):
        html = "<html>" + ("x" * (600 * 1024)) + "</html>"
        request_body = json.dumps({
            "contents": html,
            "url": "https://example.org/recipe",
        }).encode("utf-8")
        request = Request(
            f"http://127.0.0.1:{self.port}/parse",
            data=request_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        with patch("app.scrape_html", return_value=StubScraper()) as scrape_html:
            with patch("tempfile.TemporaryFile", side_effect=AssertionError("Disk buffer")) as temporary_file:
                with urlopen(request, timeout=30) as response:
                    result = response.read()

        self.assertEqual(response.status, 200)
        self.assertGreater(len(result), 1024 * 1024)
        self.assertEqual(json.loads(result)["recipe"], "x" * (2 * 1024 * 1024))
        self.assertEqual(scrape_html.call_args.args[0], html)
        temporary_file.assert_not_called()

    def test_request_over_limit_is_rejected_without_temporary_files(self):
        with patch("tempfile.TemporaryFile", side_effect=AssertionError("Disk buffer")) as temporary_file:
            connection = HTTPConnection("127.0.0.1", self.port, timeout=30)
            try:
                connection.putrequest("POST", "/parse")
                connection.putheader("Content-Length", str(MAX_REQUEST_BODY_SIZE + 1))
                connection.endheaders()
                response = connection.getresponse()
                self.assertEqual(response.status, 413)
                response.read()
            finally:
                connection.close()
        temporary_file.assert_not_called()

    def test_recipe_is_parsed_offline(self):
        recipe = {
            "@context": "https://schema.org",
            "@type": "Recipe",
            "name": "Test soup",
            "recipeIngredient": ["1 cup water", "1 tsp salt"],
            "recipeInstructions": "Combine and boil.",
            "totalTime": "PT10M",
            "recipeYield": "2 servings",
        }
        html = '<html><script type="application/ld+json">' + json.dumps(recipe) + '</script></html>'
        request = Request(
            f"http://127.0.0.1:{self.port}/parse",
            data=json.dumps({"contents": html, "url": "https://www.allrecipes.com/recipe/123/test/"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with patch("requests.sessions.Session.request", side_effect=AssertionError("Unexpected download")):
            with urlopen(request, timeout=30) as response:
                result = json.loads(response.read())
        self.assertEqual(result["title"], "Test soup")
        self.assertEqual(result["ingredients"], recipe["recipeIngredient"])

    def test_large_response_for_small_request_stays_in_memory(self):
        request = Request(
            f"http://127.0.0.1:{self.port}/parse",
            data=b'{"contents":"<html></html>","url":"https://example.org/recipe"}',
            headers={"Content-Type": "application/json"},
        )
        with patch("app.scrape_html", return_value=StubScraper()):
            with patch("tempfile.TemporaryFile", side_effect=AssertionError("Disk buffer")) as temporary_file:
                with urlopen(request, timeout=30) as response:
                    self.assertEqual(json.loads(response.read())["recipe"], "x" * (2 * 1024 * 1024))
                temporary_file.assert_not_called()


if __name__ == "__main__":
    unittest.main()