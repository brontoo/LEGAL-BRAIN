"""
اختبارات تعديل المسودّة بتعليمة (`POST /edit`).

تشغيل:
    python -m unittest tests.test_edit -v

لا شبكة ولا نموذج: النداء إلى المزوّد يُبدَّل بمزيّف، فيُفحَص ما يُرسَل إليه
وما يُعاد منه.
"""

import pathlib
import re
import unittest
from unittest import mock

from tests import fake_deps

fake_deps.install()

import main  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


class EditByInstructionTests(unittest.TestCase):
    def run_edit(self, reply, text="المادة 1: الأطراف", instruction="اختصر", doc_type="عقد"):
        calls = []

        def fake_invoke(model, messages, *, stage, authorize=None):
            calls.append((messages, stage))
            return mock.Mock(content=reply)

        with mock.patch("provider_execution.invoke", fake_invoke), \
                mock.patch("legal_agent.ensure_model_access", lambda: None), \
                mock.patch.object(main, "_message_text", lambda message: message.content):
            result = main._edit_by_instruction(text, instruction, doc_type)
        return result, calls

    def test_returns_the_edited_text_trimmed(self):
        result, _ = self.run_edit("  نص معدّل \n")
        self.assertEqual(result, "نص معدّل")

    def test_sends_draft_and_instruction_in_one_labelled_call(self):
        _, calls = self.run_edit("x", text="نصّ المسودّة", instruction="شدّد البند 3")
        self.assertEqual(len(calls), 1)
        messages, stage = calls[0]
        self.assertEqual(stage, "edit")
        body = messages[1].content
        self.assertIn("نصّ المسودّة", body)
        self.assertIn("شدّد البند 3", body)

    def test_system_prompt_forbids_invented_facts(self):
        _, calls = self.run_edit("x")
        system = calls[0][0][0].content
        self.assertIn("لا تُضف وقائع", system)
        self.assertIn("بيانات", system)

    def test_edit_route_is_registered_and_gated(self):
        routes = {(method, path) for path in re.findall(r'@app\.post\("(/[a-z/]+)"', (ROOT / "main.py").read_text())
                  for method in ("POST",)}
        self.assertIn(("POST", "/edit"), routes)
        ingress = (ROOT / "enterprise" / "ingress.py").read_text()
        self.assertRegex(ingress, r'\("POST", "/edit"\): "draft\.generate"')

    def test_quick_contract_is_gated_by_clm_manage(self):
        ingress = (ROOT / "enterprise" / "ingress.py").read_text()
        self.assertRegex(ingress, r'"POST", "/enterprise/clm/contracts/quick", "clm\.manage"')
        api = (ROOT / "clm" / "api.py").read_text()
        for code in ("request.submitted", "request.accept", "request.convert", "contract.created"):
            self.assertIn(f'"{code}"', api)


if __name__ == "__main__":
    unittest.main()
