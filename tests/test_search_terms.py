"""Keyword terms for the Knowledge Hub search.

    python -m unittest tests.test_search_terms -v
"""
import unittest

from knowledge.terms import search_terms, tsquery


class SearchTermsTest(unittest.TestCase):
    def test_long_arabic_question_keeps_meaningful_stems(self):
        terms = search_terms("الحد القيمي لتقديم طلب الضبط والإحضار في ملف التنفيذ")
        self.assertIn("احضار", terms)
        self.assertIn("ضبط", terms)
        self.assertIn("تنفيذ", terms)
        self.assertNotIn("في", terms)

    def test_query_is_or_not_and(self):
        self.assertIn(" | ", tsquery("طلب التنفيذ"))
        self.assertNotIn("&", tsquery("طلب التنفيذ"))

    def test_only_stopwords_falls_back_to_all_words(self):
        self.assertEqual(tsquery("في من"), "'في' & 'من'")

    def test_terms_are_distinct_and_capped(self):
        self.assertEqual(search_terms("تنفيذ التنفيذ تنفيذ"), ["تنفيذ"])
        self.assertLessEqual(len(search_terms(" ".join(f"كلمة{i}" for i in range(40)))), 12)

    def test_no_quote_can_reach_the_query(self):
        self.assertNotIn("'; drop", tsquery("x'; drop table y"))
        self.assertEqual(search_terms("'''"), [])


if __name__ == "__main__":
    unittest.main()
