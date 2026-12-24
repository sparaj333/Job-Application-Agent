"""Explicit private authorization-record choices, never legal-status inference."""
from pathlib import Path
import tempfile
import unittest

from jobagent.screening import screen
from jobagent.store import Store, validate_profile
from test_agent import listing, profile


class AuthorizationRecordTests(unittest.TestCase):
    def no_expiry_profile(self):
        value = profile()
        value.update(authorization_expires='', authorization_no_expiry=True,
                     authorization_evidence='Synthetic explicit no-expiry attestation for tests')
        return value

    def test_explicit_evidence_backed_record_can_resolve_only_the_date_question(self):
        value = validate_profile(self.no_expiry_profile())
        result = screen(value, listing())
        self.assertEqual(result['classification'], 'strong match')
        self.assertFalse(any('validity date' in question for question in result['questions']))

    def test_flag_is_never_inferred_from_document_names_private_notes_or_missing_date(self):
        value = profile()
        value.update(authorization_expires='', authorization_evidence='Synthetic EAD record',
                     private_notes='Synthetic note says never expires')
        validated = validate_profile(value)
        self.assertFalse(validated['authorization_no_expiry'])
        self.assertEqual(screen(validated, listing())['classification'], 'eligibility confirmation required')

    def test_conflicting_date_missing_evidence_or_unknown_authorization_rejects_flag(self):
        for changes in ({'authorization_expires': '2099-01-01'}, {'authorization_evidence': ''},
                        {'work_authorization': 'unknown'}, {'work_authorization': 'no'},
                        {'authorization_no_expiry': 'yes'}):
            value = self.no_expiry_profile()
            value.update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_profile(value)

    def test_record_does_not_establish_export_eligibility(self):
        value = validate_profile(self.no_expiry_profile())
        result = screen(value, listing(export_review='unknown', description='Export-control review required.'))
        self.assertEqual(result['classification'], 'eligibility confirmation required')
        self.assertTrue(any('export-control' in question for question in result['questions']))

    def test_default_false_and_explicit_choice_persist_without_schema_change(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / 'private')
            self.assertFalse(store.profile()['authorization_no_expiry'])
            store.save_profile(self.no_expiry_profile())
            reopened = Store(store.directory)
            self.assertTrue(reopened.profile()['authorization_no_expiry'])
            with reopened.connect() as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 6)


if __name__ == '__main__':
    unittest.main()
