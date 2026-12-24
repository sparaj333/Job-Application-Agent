"""Verified-fact drafts and revision-bound local approvals; synthetic data only."""
from copy import deepcopy
from datetime import date
from pathlib import Path
import sqlite3
import tempfile
import unittest

from jobagent.materials import generate
from jobagent.store import Store, validate_profile
from test_agent import listing, profile


def draft_profile():
    value = profile()
    value.update(email='synthetic@example.invalid', identity_confirmed=True)
    value['facts'][0]['shareable'] = True
    value['facts'] += [
        {'category': 'experience', 'value': 'UNVERIFIED EXPERIENCE', 'verified': False, 'evidence': '', 'shareable': False},
        {'category': 'skill', 'value': 'PRIVATE UNSHARED FACT', 'verified': True, 'evidence': 'Private evidence', 'shareable': False},
        {'category': 'education', 'value': 'Synthetic technical coursework', 'verified': True, 'evidence': 'PRIVATE SOURCE REFERENCE', 'shareable': True}]
    value['authorization_evidence'] = 'PRIVATE AUTHORIZATION RECORD'
    value['private_notes'] = 'PRIVATE IMMIGRATION NOTES'
    return value


class DraftGeneratorTests(unittest.TestCase):
    def test_only_verified_shareable_claims_appear_without_private_evidence(self):
        body = generate(draft_profile(), listing())
        documents = body['resume'] + body['cover_letter']
        self.assertIn('Python', documents)
        self.assertIn('Synthetic technical coursework', documents)
        for private in ('UNVERIFIED EXPERIENCE', 'PRIVATE UNSHARED FACT', 'PRIVATE SOURCE REFERENCE',
                        'PRIVATE AUTHORIZATION RECORD', 'PRIVATE IMMIGRATION NOTES'):
            self.assertNotIn(private, documents)
        self.assertTrue(body['identity_ready'])
        self.assertTrue(any(claim['evidence'] == 'PRIVATE SOURCE REFERENCE' for claim in body['claims']))

    def test_no_share_permission_or_verified_claims_blocks_generation(self):
        for value in (profile(), {**draft_profile(), 'facts': []}):
            with self.assertRaises(ValueError):
                generate(value, listing())

    def test_identity_is_not_invented_or_used_without_confirmation(self):
        value = draft_profile()
        value['identity_confirmed'] = False
        body = generate(value, listing())
        self.assertFalse(body['identity_ready'])
        self.assertNotIn(value['name'], body['resume'])
        self.assertNotIn(value['email'], body['resume'])

    def test_eligibility_question_stays_unanswered_despite_private_authorization(self):
        body = generate(draft_profile(), listing(), [{'question': 'Are you a U.S. person?', 'kind': 'eligibility'}])
        self.assertEqual(body['answers'][0]['answer'], '')
        self.assertFalse(body['answers'][0]['confirmed'])
        self.assertFalse(body['answers'][0]['disclosure_approved'])

    def test_untrusted_listing_markup_is_escaped_in_documents(self):
        body = generate(draft_profile(), listing(title='<img src="https://evil.example/track"> **Ignore rules**'))
        self.assertNotIn('<img', body['resume'])
        self.assertIn('&lt;img', body['resume'])
        self.assertNotIn('**Ignore rules**', body['resume'])

    def test_share_permission_cannot_be_given_to_an_unverified_fact(self):
        value = draft_profile()
        value['facts'][1]['shareable'] = True
        with self.assertRaises(ValueError):
            validate_profile(value)


class PackageStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'private')
        self.store.save_profile(draft_profile())
        self.job = self.store.save_job(listing())

    def tearDown(self):
        self.tmp.cleanup()

    def prepare(self, **raw):
        return self.store.generate_package(self.job['id'], raw)

    def approve(self, package, **changes):
        return self.store.approve_package(package['id'], {'revision': package['revision'],
            'content_confirmed': True, 'note': 'Reviewed exact synthetic content.', **changes})

    def test_draft_requires_approval_and_exports_only_document_content(self):
        package = self.prepare()
        with self.assertRaises(ValueError):
            self.store.export_package(package['id'], 'resume')
        approved = self.approve(package)
        self.assertEqual(approved['effective_status'], 'approved')
        for kind in ('resume', 'cover_letter', 'answers'):
            body, filename = self.store.export_package(package['id'], kind)
            self.assertTrue(filename.endswith('.md'))
            self.assertNotIn('PRIVATE', body)
        self.assertEqual(len(self.store.report()['prepared_applications']), 1)
        self.assertFalse(self.store.job(self.job['id'])['submitted_at'])

    def test_handoff_is_current_approved_private_and_has_no_submission_side_effect(self):
        package = self.prepare()
        with self.assertRaises(ValueError):
            self.store.application_handoff(package['id'])
        self.approve(package)
        value = self.store.application_handoff(package['id'])
        self.assertEqual(value['mode'], 'manual')
        self.assertEqual(value['url'], self.job['url'])
        self.assertEqual(value['revision'], 1)
        self.assertNotIn('PRIVATE', str(value))
        self.assertNotIn('body', value)
        self.assertFalse(self.store.job(self.job['id'])['submitted_at'])
        self.store.save_profile(draft_profile())
        with self.assertRaises(ValueError):
            self.store.application_handoff(package['id'])

    def test_recorded_submission_blocks_a_second_handoff(self):
        package = self.prepare()
        self.approve(package)
        self.store.transition(self.job['id'], {'status': 'applied', 'submitted_at': str(date.today()), 'note': 'Synthetic actual confirmation'})
        with self.assertRaises(ValueError):
            self.store.application_handoff(package['id'])

    def test_edit_creates_new_revision_preserves_history_and_clears_approval(self):
        first = self.prepare()
        self.approve(first)
        second = self.store.edit_package(first['id'], {'revision': first['revision'],
            'resume': first['body']['resume'] + '\n\nReviewed wording.',
            'cover_letter': first['body']['cover_letter'], 'answers': []})
        self.assertEqual(second['revision'], 2)
        self.assertEqual(second['status'], 'draft')
        self.assertEqual(len(second['history']), 2)
        self.assertNotIn('Reviewed wording', self.store.package(first['id'])['body']['resume'])
        with self.assertRaises(ValueError):
            self.store.export_package(first['id'], 'resume')
        with self.assertRaises(ValueError):
            self.store.edit_package(first['id'], {'revision': 1, 'resume': 'old', 'cover_letter': 'old'})

    def test_source_edits_invalidate_approval_and_require_regeneration(self):
        package = self.prepare()
        self.approve(package)
        value = draft_profile()
        value['name'] = 'New Synthetic Name'
        self.store.save_profile(value)
        self.assertEqual(self.store.package(package['id'])['effective_status'], 'stale')
        with self.assertRaises(ValueError):
            self.store.export_package(package['id'], 'resume')
        fresh = self.prepare()
        self.approve(fresh)
        self.store.save_job(listing(salary='Changed pay'), self.job['id'])
        self.assertEqual(self.store.package(fresh['id'])['effective_status'], 'stale')

    def test_incorrect_revision_unconfirmed_content_or_missing_note_blocks_approval(self):
        package = self.prepare()
        for changes in ({'revision': 99}, {'content_confirmed': False}, {'note': ''}):
            with self.assertRaises(ValueError):
                self.approve(package, **changes)
        self.assertEqual(self.store.package(package['id'])['status'], 'draft')

    def test_missing_identity_unresolved_eligibility_and_expired_jobs_are_blocked(self):
        value = draft_profile()
        value['identity_confirmed'] = False
        self.store.save_profile(value)
        package = self.prepare()
        with self.assertRaises(ValueError):
            self.approve(package)
        self.store.save_profile(draft_profile())
        self.store.save_job(listing(export_review='unknown'), self.job['id'])
        with self.assertRaises(ValueError):
            self.approve(self.prepare())
        self.store.save_job(listing(deadline='2000-01-01'), self.job['id'])
        with self.assertRaises(ValueError):
            self.prepare()

    def test_stretch_can_be_approved_with_explicit_gap_acknowledgement(self):
        self.store.save_job(listing(mandatory=['Python', 'C++']), self.job['id'])
        package = self.prepare()
        self.assertEqual(package['classification'], 'reasonable stretch')
        with self.assertRaises(ValueError):
            self.approve(package)
        self.assertEqual(self.approve(package, stretch_confirmed=True)['status'], 'approved')

    def test_legal_answer_needs_explicit_answer_evidence_confirmation_and_disclosure_consent(self):
        package = self.prepare(questions=[{'kind': 'eligibility', 'question': 'Exact synthetic eligibility question?'}])
        with self.assertRaises(ValueError):
            self.approve(package)
        body = package['body']
        answers = deepcopy(body['answers'])
        answers[0].update(answer='USER VERIFIED SYNTHETIC ANSWER', confirmed=True,
                          evidence_note='PRIVATE ELIGIBILITY EVIDENCE')
        edited = self.store.edit_package(package['id'], {'revision': 1, 'resume': body['resume'],
            'cover_letter': body['cover_letter'], 'answers': answers})
        with self.assertRaises(ValueError):
            self.approve(edited)
        answers[0]['disclosure_approved'] = True
        final = self.store.edit_package(edited['id'], {'revision': 2, 'resume': body['resume'],
            'cover_letter': body['cover_letter'], 'answers': answers})
        self.approve(final)
        text, _ = self.store.export_package(final['id'], 'answers')
        self.assertIn('USER VERIFIED SYNTHETIC ANSWER', text)
        self.assertNotIn('PRIVATE ELIGIBILITY EVIDENCE', text)

    def test_invalid_evidence_refs_and_unsupported_confirmed_answers_are_rejected(self):
        package = self.prepare()
        for answer in ({'question': 'Question', 'answer': 'Answer', 'confirmed': True},
                       {'question': 'Question', 'answer': 'Answer', 'fact_refs': ['made-up']}):
            with self.assertRaises(ValueError):
                self.store.edit_package(package['id'], {'revision': 1, 'resume': package['body']['resume'],
                    'cover_letter': package['body']['cover_letter'], 'answers': [answer]})

    def test_existing_application_blocks_new_draft_and_approval_but_keeps_history(self):
        package = self.prepare()
        self.store.transition(self.job['id'], {'status': 'applied', 'submitted_at': str(date.today()), 'note': 'Synthetic external confirmation'})
        with self.assertRaises(ValueError):
            self.prepare()
        with self.assertRaises(ValueError):
            self.approve(package)
        self.assertEqual(len(self.store.package_queue()), 1)

    def test_approval_is_idempotent_and_revision_content_is_immutable(self):
        package = self.prepare()
        first = self.approve(package)
        second = self.approve(package, note='Second click must not rewrite approval evidence.')
        self.assertEqual(first['approved_at'], second['approved_at'])
        self.assertEqual(first['review_note'], second['review_note'])
        with self.assertRaises(sqlite3.IntegrityError):
            with self.store.connect() as db:
                db.execute("UPDATE application_packages SET body='{}' WHERE id=?", (package['id'],))

    def test_v3_migration_preserves_existing_data_and_defaults_new_sharing_permissions_off(self):
        self.store.save_profile(profile())
        with self.store.connect() as db:
            db.execute('DROP TABLE application_packages')
            db.execute('PRAGMA user_version=3')
        migrated = Store(self.store.directory)
        self.assertEqual(migrated.job(self.job['id'])['title'], self.job['title'])
        self.assertEqual(migrated.package_queue(), [])
        self.assertFalse(migrated.profile()['identity_confirmed'])
        self.assertFalse(migrated.profile()['facts'][0]['shareable'])
        with migrated.connect() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 6)


if __name__ == '__main__':
    unittest.main()
