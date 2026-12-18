import os
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
import requests

from server import PubMedClient, PubMedMCPServer, PubMedError


def snapshot(*ids, count=None):
    return {"esearchresult": {"count": str(len(ids) if count is None else count), "idlist": list(ids)}}


class TestCaptains(unittest.TestCase):
    def setUp(self):
        self.server = PubMedMCPServer()
        self.client = self.server.client
        self.queries = dict(baseline="a", expanded="b")

    def compare(self, a, b, **options):
        with patch.object(self.client, "_get_json", side_effect=[a, b]):
            return self.client.compare({**self.queries, **options})

    def test_both_directions(self):
        d = self.compare(snapshot("1", "2"), snapshot("2", "3"))
        self.assertEqual((d["overlap"], d["added_count"], d["removed_count"]), (1, 1, 1))
        self.assertEqual(d["removed"][0]["pmid"], "1")

    def test_more_than_50(self):
        ids = list(map(str, range(1, 56)))
        d = self.compare(snapshot(*ids[:42]), snapshot(*ids), limit=3)
        self.assertEqual((d["added_count"], d["next_offset"]), (13, 3))
        self.assertEqual(len(d["added"]), 3)
        self.assertEqual(self.compare(snapshot(*ids[:42]), snapshot(*ids), offset=12)["added"][0]["pmid"], "43")

    def test_bad_snapshot(self):
        for data in (snapshot("1", count=2), snapshot("1", "1"), snapshot(count=10000),
                     snapshot("non-pmid"), {"esearchresult": {"error": "x"}}):
            with self.assertRaises(PubMedError):
                self.compare(data, snapshot())

    def test_empty(self):
        self.assertEqual(self.compare(snapshot(), snapshot())["added_count"], 0)

    def test_invalid_limits(self):
        for limit in (0, True, 51):
            self.assertTrue(self.server._tool_call_result(
                dict(name="compare_pubmed", arguments={**self.queries, "limit": limit}))["isError"])

    def test_no_key(self):
        with patch.dict(os.environ, {}, clear=True), patch("server.Path.exists", return_value=False):
            self.assertNotIn("api_key", self.client._request_params({}))

    def test_redacted_error(self):
        with patch.object(self.client.session, "get", side_effect=requests.Timeout("secret")), \
                patch.object(self.client, "_load_auth_data", return_value={}):
            with self.assertRaises(PubMedError) as err:
                self.client.search("example")
            self.assertNotIn("secret", str(err.exception))

    def test_doi(self):
        xml = ElementTree.fromstring("""<PubmedArticle><MedlineCitation><PMID>7</PMID>
        <Article><ArticleTitle>A <i>title</i></ArticleTitle></Article></MedlineCitation>
        <PubmedData><ArticleIdList><ArticleId IdType="doi">10.0000/test</ArticleId>
        </ArticleIdList></PubmedData></PubmedArticle>""")
        article = self.client._parse_pubmed_article(xml)
        self.assertEqual((article["title"], article["doi"]), ("A title", "10.0000/test"))


if __name__ == "__main__":
    unittest.main()
