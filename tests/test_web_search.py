"""网页搜索：DuckDuckGo 没给结果页时要说清楚，不能当成「0 条结果」。"""

import asyncio
import json
import unittest
from unittest import mock

from app import web_tools

RESULTS = ('<div class="result"><a rel="nofollow" class="result__a" '
           'href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fa&amp;rut=x">Example <b>A</b></a></div>')
NO_RESULTS = '<div class="no-results">No results.</div>'
CHALLENGE = ('<div class="anomaly-modal__title">Unfortunately, bots use DuckDuckGo too.</div>'
             '<form id="challenge-form" action="/anomaly.js"></form>')


def search(page: str) -> str:
    async def fake_download(url):
        return url, "text/html", page
    with mock.patch.object(web_tools, "_download", fake_download):
        return asyncio.run(web_tools.web_search("天气"))


class WebSearchTest(unittest.TestCase):
    def test_reads_results_and_unwraps_the_redirect(self):
        data = json.loads(search(RESULTS))
        self.assertEqual(data["results"], [{"title": "Example A", "url": "https://example.com/a"}])

    def test_a_real_empty_result_is_still_empty(self):
        self.assertEqual(json.loads(search(NO_RESULTS))["results"], [])

    def test_the_bot_check_page_is_an_error(self):
        with self.assertRaisesRegex(web_tools.WebToolError, "机器人"):
            search(CHALLENGE)

    def test_an_unknown_page_is_an_error(self):
        with self.assertRaisesRegex(web_tools.WebToolError, "格式"):
            search("<html><body>something else</body></html>")


if __name__ == "__main__":
    unittest.main()
