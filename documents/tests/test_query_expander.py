from django.test import SimpleTestCase

from documents.services.query_expander import expand_uzbek_query


class QueryExpansionTests(SimpleTestCase):
    def test_salary_synonym_expands_to_payroll_terms(self):
        expanded = expand_uzbek_query("Oylik maosh qanday hisoblanadi?").casefold()
        self.assertIn("ish haqi", expanded)
        self.assertIn("mehnat haqi", expanded)

    def test_natural_leave_question_expands_to_labor_leave_terms(self):
        expanded = expand_uzbek_query("Xodim yiliga necha kun dam oladi?").casefold()
        self.assertIn("mehnat ta'tili", expanded)
        self.assertIn("ta'til kunlari", expanded)

    def test_cyrillic_uzbek_query_is_supported(self):
        expanded = expand_uzbek_query("Иш ҳақи қандай ҳисобланади?").casefold()
        self.assertIn("oylik maosh", expanded)

    def test_unknown_topic_is_left_unchanged(self):
        query = "Qora tuynuklar qanday paydo bo'ladi?"
        self.assertEqual(expand_uzbek_query(query), query)
