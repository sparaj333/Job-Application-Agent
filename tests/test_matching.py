"""Search expansions improve suggestions without changing qualification evidence."""
import unittest
from jobagent.matching import contains_phrase, title_matches, career_priority
from jobagent.discovery import relevance
from jobagent.screening import screen
from test_agent import profile, listing


class TitleMatchingTests(unittest.TestCase):
    def test_it_support_includes_desktop_service_desk_and_helpdesk(self):
        for title in ('Desktop Support Technician', 'Service Desk Analyst', 'Helpdesk Analyst', 'Technical Support Specialist'):
            with self.subTest(title=title):
                result = title_matches(title, ['IT support'])
                self.assertEqual(result[0]['interest'], 'IT support')
                self.assertTrue(result[0]['expanded'])

    def test_title_normalization_handles_hyphens_unicode_and_case(self):
        self.assertTrue(contains_phrase('ENTRY–LEVEL Electronics Technician', 'entry level'))
        self.assertTrue(title_matches('Help-Desk Analyst', ['help desk']))
        self.assertTrue(title_matches('Early Career Programmer', ['entry-level', 'software']))

    def test_word_boundaries_avoid_substring_false_positives(self):
        self.assertEqual(title_matches('Community Writer', ['IT']), [])
        self.assertEqual(title_matches('Developmental Psychologist', ['developer']), [])
        self.assertFalse(contains_phrase('Javascript developer', 'Java'))
        self.assertFalse(contains_phrase('C++ developer', 'C'))
        self.assertFalse(contains_phrase('C# developer', 'C'))

    def test_technical_starter_terms_cover_common_role_abbreviations(self):
        self.assertTrue(title_matches('QA Engineer I', ['quality assurance']))
        self.assertTrue(title_matches('IT Intern', ['internship']))
        self.assertTrue(title_matches('Cyber Security Analyst', ['cybersecurity']))
        self.assertEqual(career_priority('IT Intern')['rank'], 0)
        self.assertEqual(career_priority('Internal Operations Analyst')['rank'], 1)
        self.assertFalse(title_matches('Internal Operations Analyst', ['internship']))

    def test_custom_terms_and_programming_language_symbols_are_preserved(self):
        self.assertTrue(title_matches('C++ Developer', ['C++']))
        self.assertTrue(title_matches('C# Developer', ['C#']))
        self.assertEqual(title_matches('Network Technician', ['underwater welding']), [])

    def test_manufacturing_and_robotics_alternatives_are_explained(self):
        job = listing(title='Mechatronics Assembler')
        result = relevance(job, profile(), {'terms': ['robotics', 'manufacturing'], 'locations': [], 'strict_locations': False})
        self.assertIsNotNone(result)
        reasons = ' '.join(result['reasons'])
        self.assertIn('robotics → mechatronics', reasons)
        self.assertIn('manufacturing → assembler', reasons)

    def test_alias_does_not_create_or_verify_applicant_qualifications(self):
        p = profile()
        job = listing(title='Desktop Support Technician', mandatory=['Desktop support experience'])
        before = screen(p, job)
        self.assertIsNotNone(relevance(job, p, {'terms': ['IT support'], 'locations': [], 'strict_locations': False}))
        self.assertEqual(screen(p, job), before)
        self.assertEqual(before['classification'], 'reasonable stretch')
        self.assertFalse(before['mandatory'][0]['supported'])

    def test_tier_three_and_senior_roles_are_retained_below_junior_titles(self):
        config = {'terms': ['IT support'], 'locations': [], 'strict_locations': False}
        junior = relevance(listing(title='Tier I Service Desk Engineer'), profile(), config)
        senior = relevance(listing(title='Tier III Service Desk Engineer'), profile(), config)
        self.assertIsNotNone(senior)
        self.assertGreater(junior['score'], senior['score'])
        self.assertEqual(career_priority('Tier III Service Desk Engineer')['rank'], 2)
        self.assertEqual(career_priority('Early Career Electronics Technician')['rank'], 0)

    def test_career_title_heuristic_avoids_material_and_version_number_false_positives(self):
        for title in ('Lead-free Electronics Assembler', 'Python 3 Developer', 'Service Desk Analyst II'):
            self.assertEqual(career_priority(title)['rank'], 1)
        self.assertEqual(career_priority('Senior Junior Developer')['rank'], 2)

    def test_stretch_titles_remain_available_but_rank_lower(self):
        config = {'terms': ['software'], 'locations': [], 'strict_locations': False}
        junior = relevance(listing(title='Junior Developer'), profile(), config)
        senior = relevance(listing(title='Sr. Software Developer'), profile(), config)
        self.assertIsNotNone(senior)
        self.assertGreater(junior['score'], senior['score'])


if __name__ == '__main__':
    unittest.main()
