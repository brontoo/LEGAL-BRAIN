"""Offline regression fixtures; these are not production acceptance evidence."""
import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from tests import fake_deps
fake_deps.install()
import main
from attribution import extract_attributions, verify_attributions
from citations import Evidence, OriginalArchiveAnchor, CITATIONS_BEGIN, CITATIONS_END
from enterprise.database import current_access, ResourceDenied
from provider_execution import invoke, IncompleteModelResponse, bounded_execution, ExecutionBudgetExceeded
from chat_execution import admit, DuplicateGeneration


class ProviderFailure(Exception):
    def __init__(self, code, retry_after=None):
        super().__init__("PRIVATE prompt token source text must never be logged")
        self.code = code
        self.headers = {} if retry_after is None else {"Retry-After": retry_after}


class ProviderRecovery(unittest.TestCase):
    def test_duplicate_generation_is_bounded_and_scoped(self):
        access = SimpleNamespace(subject=uuid4(), scope=SimpleNamespace(organization=uuid4(), entity=uuid4(), matter=None))
        with admit(access, None, "fixture"):
            with self.assertRaises(DuplicateGeneration):
                with admit(access, None, "fixture"):
                    self.fail("duplicate admitted")
            other = SimpleNamespace(subject=uuid4(), scope=access.scope)
            with admit(other, None, "fixture"):
                pass
        with self.assertRaises(DuplicateGeneration):
            with admit(access, None, "fixture"):
                self.fail("immediate replay admitted")

    def test_retryable_statuses_retry_once_and_reauthorize(self):
        for status in (429, 500, 502, 503, 504):
            with self.subTest(status=status), patch("provider_execution.time.sleep") as sleep:
                model = Mock(invoke=Mock(side_effect=[ProviderFailure(status, "2"), "ok"]))
                authorize = Mock()
                self.assertEqual(invoke(model, [], stage="generation", authorize=authorize), "ok")
                self.assertEqual(model.invoke.call_count, 2)
                self.assertEqual(authorize.call_count, 2)
                sleep.assert_called_once_with(2)

    def test_terminal_and_ambiguous_errors_are_never_retried(self):
        for error in [ProviderFailure(x) for x in (400, 401, 403, 404, 422)] + [TimeoutError(), ConnectionError(), RuntimeError()]:
            model = Mock(invoke=Mock(side_effect=error))
            with self.assertRaises(type(error)):
                invoke(model, [], stage="generation")
            self.assertEqual(model.invoke.call_count, 1)

    def test_retry_after_is_not_shortened(self):
        for value in ("60", "invalid", "NaN", "Infinity", "Mon, 07 Dec 2099 10:00:00 GMT"):
            model = Mock(invoke=Mock(side_effect=ProviderFailure(429, value)))
            with patch("provider_execution.time.sleep") as sleep, self.assertRaises(ProviderFailure):
                invoke(model, [], stage="review")
            sleep.assert_not_called()

    def test_retry_exhaustion_and_sanitized_diagnostics(self):
        model = Mock(invoke=Mock(side_effect=ProviderFailure(503)))
        with patch("provider_execution.time.sleep"), self.assertLogs("legal_brain.execution") as logs:
            with self.assertRaises(ProviderFailure):
                invoke(model, ["PRIVATE"], stage="independent_review")
        self.assertEqual(model.invoke.call_count, 2)
        self.assertNotIn("PRIVATE", " ".join(logs.output))
        event = json.loads(logs.records[0].getMessage())
        self.assertEqual(event["provider_status"], 503)
        self.assertEqual(event["stage"], "independent_review")
        self.assertIn("request_id", event)
        self.assertIn("duration_ms", event)

    def test_wrapped_google_error_retains_cause_status(self):
        cause = ProviderFailure(403)
        wrapped = RuntimeError("PRIVATE")
        wrapped.__cause__ = cause
        model = Mock(invoke=Mock(side_effect=wrapped))
        with self.assertLogs("legal_brain.execution") as logs, self.assertRaises(RuntimeError):
            invoke(model, [], stage="generation")
        event = json.loads(logs.records[0].getMessage())
        self.assertEqual(event["cause_category"], "ProviderFailure")
        self.assertEqual(event["provider_status"], 403)
        self.assertEqual(model.invoke.call_count, 1)

    def test_partial_generation_is_not_a_completed_response(self):
        model = Mock(invoke=Mock(return_value=SimpleNamespace(content="partial", response_metadata={"finish_reason": "MAX_TOKENS"})))
        with self.assertRaises(IncompleteModelResponse):
            invoke(model, [], stage="generation")
        self.assertEqual(model.invoke.call_count, 1)

    def test_total_execution_budget(self):
        model = Mock()
        @bounded_execution
        def run():
            yield invoke(model, [], stage="generation")
        with patch("provider_execution.time.monotonic", side_effect=[0, 220, 220]):
            with self.assertRaises(ExecutionBudgetExceeded):
                list(run())
        model.invoke.assert_not_called()


class AttributionRecovery(unittest.TestCase):
    # Representative reported failure patterns; exact hosted passages are pending.
    def test_article_9_explanation_is_not_a_literal_quotation(self):
        self.assertEqual(extract_attributions("وبموجب المادة 9 يمكن فهم التزامات الطرفين خلال فترة التجربة في ضوء الوقائع المعروضة"), [])

    def test_article_9_legislation_reference_is_not_a_quotation(self):
        self.assertEqual(extract_attributions("المادة 9 من المرسوم بقانون اتحادي رقم 33 لسنة 2021 هي الأساس الذي يستلزم مراجعة شروط التجربة"), [])

    def test_wrong_article_quoted_or_explicit_unquoted_text_still_rejected(self):
        quote = "هذا نص اختباري طويل من المادة الأخرى للتحقق من الإسناد"
        evidence = [Evidence("L1", "1", "fixture", "المادة 9: نص مختلف تماما عن الاقتباس المنقول"),
                    Evidence("L2", "2", "fixture", "المادة 10: " + quote)]
        for draft in (f"المادة 9: «{quote}»", f"تنص المادة 9 على أنه {quote}"):
            self.assertEqual(len(verify_attributions(draft, evidence, lambda e: e.text).mismatched), 1)

    def test_literal_citation_preserves_original_provenance(self):
        quote = "هذا نص تشريعي اختباري طويل يستعمل لفحص نقل الاقتباس حرفيا"
        anchor = OriginalArchiveAnchor("public.legal_documents", "14810", "a" * 64)
        evidence = [Evidence("L1", "14810", "synthetic", "المادة 9: " + quote, original=anchor)]
        _, report = main._verify_round(f"المادة 9: «{quote}»\n{CITATIONS_BEGIN}\nL1 :: {quote}\n{CITATIONS_END}", evidence)
        self.assertEqual(report["verified"][0]["original_archive"], {"table": anchor.table, "id": anchor.id, "digest": anchor.digest})
        self.assertFalse(report["rejected"])
        self.assertEqual(report["attribution"]["error_count"], 0)


class ReviewRecovery(unittest.TestCase):
    def test_failed_review_is_never_clean(self):
        with patch.object(main.llm, "invoke", side_effect=ProviderFailure(403)):
            report, outcome = main._review_round("brief", "nonempty draft", "evidence")
        self.assertEqual(report["status"], "failed")
        self.assertFalse(report["clean"])
        self.assertTrue(report["failed"])
        self.assertIsNone(outcome)

    def test_dropped_findings_make_review_incomplete(self):
        with patch.object(main.llm, "invoke", return_value=SimpleNamespace(content='[{"message":"unbacked","quote":"invented"}]')):
            report, outcome = main._review_round("brief", "nonempty draft", "evidence")
        self.assertEqual(report["status"], "incomplete")
        self.assertFalse(report["clean"])
        self.assertIsNone(outcome)

    def test_collect_keeps_three_tuple_and_exposes_failed_review(self):
        frames = [("citations", {"verified": []}), ("review", {"status": "failed", "failed": True, "clean": False}), ("final", "draft")]
        with patch.object(main, "_stream_agent", return_value=iter(frames)):
            result = main._run_agent_collect([])
        self.assertEqual(len(result), 3)
        self.assertEqual(result[1]["review"]["status"], "failed")

    def test_chat_denial_never_runs_generation(self):
        for label in ("cross_user", "cross_organization", "stale"):
            with self.subTest(label=label):
                token = current_access.set(SimpleNamespace())
                try:
                    with patch.object(main.conversations, "retrieve", side_effect=ResourceDenied()), patch.object(main, "_run_agent_collect") as run:
                        with self.assertRaises(ResourceDenied):
                            asyncio.run(main.chat_endpoint(SimpleNamespace(session_id=str(uuid4()), prompt="fixture")))
                        run.assert_not_called()
                finally:
                    current_access.reset(token)


if __name__ == "__main__":
    unittest.main()
