from unittest import TestCase
from unittest.mock import patch
from server import PubMedMCPServer

class WritingTest(TestCase):
    def setUp(self):
        self.s = PubMedMCPServer()
        self.article = {"pmid":"16507066","doi":"10.1001/a","title":"Study","abstract":"Test."}

    def invoke(self, text, audit=None):
        with patch.object(self.s.client, "_fetch_articles", return_value={"16507066":self.article}) as fetch, patch("writing.audit", return_value=audit or {"status":"PASS"}):
            result = self.s._tool_call_result({"name":"audit_pubmed_citations","arguments":{"markdown":text}})
            self.sent = fetch.call_args
            return result

    def test_private(self):
        out=self.invoke("PMID: 1234\n## References\n[1] PMID: 16507066 DOI: 10.1001/A.")
        self.assertEqual(self.sent.args, (["16507066"],))
        self.assertEqual(out["structuredContent"]["records"][0]["doi_check"],"match")
        self.assertFalse(out["structuredContent"]["claims_verified"])

    def test_mismatch(self):
        out=self.invoke("## References\nPMID: 16507066 DOI: 10.1001/b")
        self.assertEqual(out["structuredContent"]["records"][0]["doi_check"],"mismatch")

    def test_missing(self):
        out=self.invoke("## References\nPMID: 1234")
        self.assertEqual(out["structuredContent"]["records"][0]["lookup"],"not_returned")

    def test_no_ids(self):
        out=self.invoke("Private PMID: 1234\n## References\nA. Title.\n## Appendix\nPMID: 4321")
        self.assertIsNone(self.sent)
        self.assertFalse(out["structuredContent"]["records"])

    def test_limit(self):
        self.assertTrue(self.invoke("## References\n"+"\n".join("PMID: "+str(i) for i in range(1,52)))["isError"])
        self.assertIsNone(self.sent)

    def test_no_network_when_offline(self):
        with patch.object(self.s.client, "_fetch_articles") as f, patch("writing.audit",return_value={"status":"PASS"}):
            out=self.s._tool_call_result({"name":"audit_pubmed_citations","arguments":{"markdown":"## References\nPMID: 1234","lookup":False}})
            f.assert_not_called()
            self.assertEqual(out["structuredContent"]["records"][0]["lookup"],"offline")
