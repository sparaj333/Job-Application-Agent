"""Synthetic Word exports: content, privacy, and approval boundaries."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from jobagent.documents import W, word_document
from jobagent.materials import markdown
from jobagent.store import Store
from test_agent import listing
from test_materials import draft_profile


class WordTests(unittest.TestCase):
    def test_text_round_trip_and_no_active_or_hidden_content(self):
        value = 'C++ & robotics <img src="https://evil.invalid/pixel"> José 🛠 \\ *literal*'
        with ZipFile(BytesIO(word_document('# Name\n## Skills\n- ' + markdown(value)))) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {'[Content_Types].xml', '_rels/.rels',
                'word/document.xml', 'word/styles.xml', 'word/_rels/document.xml.rels'})
            for path in archive.namelist():
                ET.fromstring(archive.read(path))
                self.assertNotIn(b'TargetMode="External"', archive.read(path))
            root = ET.fromstring(archive.read('word/document.xml'))
            paragraphs = [''.join(p.itertext()) for p in root.findall(f'.//{{{W}}}p')]
            self.assertEqual(paragraphs, ['Name', 'Skills', '• ' + value])
            self.assertFalse(root.findall(f'.//{{{W}}}hyperlink'))

    def test_unsupported_format_is_literal_and_tabs_preserved(self):
        with ZipFile(BytesIO(word_document('**manual text**\tMore\n[link](https://example.invalid)'))) as archive:
            root = ET.fromstring(archive.read('word/document.xml'))
            self.assertIn('**manual text**', ''.join(root.itertext()))
            self.assertIn('[link](https://example.invalid)', ''.join(root.itertext()))
            self.assertEqual(len(root.findall(f'.//{{{W}}}tab')), 1)
        with self.assertRaises(ValueError):
            word_document('text\x01')

    def test_approved_only_exports_and_private_proofs_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / 'private')
            store.save_profile(draft_profile())
            job = store.save_job(listing())
            package = store.generate_package(job['id'], {})
            with self.assertRaises(ValueError):
                store.export_package(package['id'], 'resume', 'docx')
            store.approve_package(package['id'], {'revision': 1, 'content_confirmed': True, 'note': 'PRIVATE review proof'})
            for kind in ('resume', 'cover_letter', 'answers'):
                data, filename = store.export_package(package['id'], kind, 'docx')
                self.assertTrue(filename.endswith('.docx'))
                with ZipFile(BytesIO(data)) as archive:
                    self.assertNotIn(b'PRIVATE', b''.join(archive.read(p) for p in archive.namelist()))
            with self.assertRaises(ValueError):
                store.export_package(package['id'], 'resume', 'html')
            store.save_profile(draft_profile())
            with self.assertRaises(ValueError):
                store.export_package(package['id'], 'resume', 'docx')


if __name__ == '__main__':
    unittest.main()
