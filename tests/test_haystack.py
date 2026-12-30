"""Run the real Haystack Pipeline and Agent with local test doubles at service boundaries."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import httpx
from fastapi import HTTPException
from pymongo.errors import PyMongoError

from backend import agent
from backend.haystack_workflow import run_agent, run_policy


def request(save=False, question="Investigate this return"):
    claim = SimpleNamespace(return_reason="Changed Mind", model_dump=lambda: {"return_reason": "Changed Mind"})
    return SimpleNamespace(claim=claim, question=question, save=save)


class HaystackWorkflow(TestCase):
    def setUp(self):
        self.doc = dict(code="S3", summary="Check the listing for change-of-mind returns.", cosine=0.94)
        self.search = Mock()
        self.search.query.return_value = [self.doc]
        self.save = Mock(return_value="RF-0123456789AB")
        self.score = dict(predicted_class="Legitimate", outside_sample_range=False,
                          scores={"Legitimate": 0.938}, shap={"previous_dispute_count": 0.1668})
        self.prediction = self.enterContext(patch.object(agent, "prediction_tool", return_value=self.score))
        self.hosted = self.enterContext(patch.object(agent, "hosted"))

    def test_retrieve_and_ask(self):
        question = "Can a buyer return an item after changing their mind?"
        self.assertEqual(run_policy(self.search, question), [self.doc])
        self.hosted.assert_not_called()
        self.hosted.return_value = ({"answer": "Check listing terms.", "codes": ["S3"]}, "mock")
        response = run_policy(self.search, question, live=True)
        self.assertEqual(response["citations"], [self.doc])
        self.assertEqual(self.hosted.call_args.args[1]["notes"], [self.doc])
        self.assertEqual(self.hosted.call_args.args[1]["question"], question)
        self.hosted.return_value = ({"answer": "Invented.", "codes": ["NOT_FOUND"]}, "mock")
        self.assertEqual(run_policy(self.search, question, live=True)["citations"], [])

    def test_hosted_investigation(self):
        self.hosted.side_effect = [
            ({"tools": ["policy_search", "predict_api", "predict_api", "create_case"],
              "query": "change of mind"}, "mock"),
            ({"answer": "Check the return terms in the listing.", "codes": ["S3"]}, "mock"),
        ]
        out = run_agent(request(), True, self.search, self.save)
        self.assertEqual(self.hosted.call_count, 2)
        self.prediction.assert_called_once()
        self.save.assert_not_called()
        self.assertEqual(self.search.query.call_args_list[0].args, ("change of mind",))
        self.assertEqual(self.search.query.call_count, 2)
        payload = self.hosted.call_args.args[1]
        self.assertEqual(payload["notes"], [self.doc])
        self.assertEqual(payload["model_result"], self.score)
        self.assertEqual(out["tools"], ["predict_api", "policy_search", "hosted_answer", "review_template"])
        self.assertTrue(out["draft"])
        self.assertTrue(out["human_review"])

    def test_authorised_save_once(self):
        self.hosted.side_effect = [
            ({"tools": ["create_case", "create_case"]}, "mock"),
            ({"answer": "Check the listing.", "codes": ["S3"]}, "mock"),
        ]
        result = run_agent(request(True), True, self.search, self.save)
        self.save.assert_called_once()
        self.assertEqual(result["ticket_id"], self.save.return_value)
        self.assertEqual(result["tools"], ["predict_api", "policy_search", "hosted_answer",
                                            "review_template", "create_case"])

    def test_unknown_or_empty_plan(self):
        self.hosted.return_value = ({"tools": ["issue_refund"]}, "mock")
        with self.assertRaises(HTTPException) as failure:
            run_agent(request(True), True, self.search, self.save)
        self.assertEqual(failure.exception.status_code, 502)
        self.hosted.return_value = ({"tools": []}, "mock")
        self.assertEqual(run_agent(request(), True, self.search, self.save)["tools"], [])
        self.prediction.assert_not_called()
        self.save.assert_not_called()

    def test_no_claim(self):
        req = request(True)
        req.claim = None
        with self.assertRaises(HTTPException) as failure:
            run_agent(req, True, self.search, self.save)
        self.assertEqual(failure.exception.status_code, 422)
        self.hosted.assert_not_called()
        self.save.assert_not_called()

    def test_timeout_preserved_no_retry_or_write(self):
        self.hosted.side_effect = [({"tools": ["policy_search"]}, "mock"), HTTPException(504, "timeout")]
        with self.assertRaises(HTTPException) as failure:
            run_agent(request(True), True, self.search, self.save)
        self.assertEqual(failure.exception.status_code, 504)
        self.assertEqual(self.hosted.call_count, 2)
        self.save.assert_not_called()

    def test_unavailable_search_or_score(self):
        self.prediction.side_effect = HTTPException(502, "unavailable")
        with self.assertRaises(HTTPException) as failure:
            run_agent(request(True), False, self.search, self.save)
        self.assertEqual(failure.exception.status_code, 502)
        self.prediction.side_effect = None
        self.search.query.side_effect = httpx.ConnectError("unavailable")
        with self.assertRaises(httpx.ConnectError):
            run_agent(request(True), False, self.search, self.save)
        self.search.query.side_effect = None
        self.search.query.return_value = []
        with self.assertRaises(HTTPException) as failure:
            run_agent(request(True), False, self.search, self.save)
        self.assertEqual(failure.exception.status_code, 503)
        self.save.assert_not_called()

    def test_database_error_no_resubmit(self):
        self.save.side_effect = PyMongoError("write failed")
        with self.assertRaises(PyMongoError):
            run_agent(request(True), False, self.search, self.save)
        self.save.assert_called_once()

    def test_interleaved_requests(self):
        inputs = [request(True), request(question="Score only"), request(), request(question="Risk only")]
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda r: run_agent(r, False, self.search, self.save), inputs))
        self.assertEqual([r["tools"][-1] for r in results],
                         ["create_case", "predict_api", "review_template", "predict_api"])
        self.assertEqual([i for i, r in enumerate(results) if "ticket_id" in r], [0])
        self.save.assert_called_once()
        self.hosted.assert_not_called()
