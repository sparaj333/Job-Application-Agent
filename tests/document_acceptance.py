"""Render known synthetic browser downloads in LibreOffice and inspect layout.

Optional development tools only: libreoffice, pdftotext and pdftoppm. No owner
documents are accepted; the browser fixture marker and fixed names are required.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from jobagent.documents import word_document


def command(args, **kwargs):
    return subprocess.run(args, check=True, timeout=90, capture_output=True, text=True, **kwargs)


def inspect_pdf(path, expected, multipage=False):
    xml = command(['pdftotext', '-bbox-layout', str(path), '-']).stdout
    root = ET.fromstring(xml)
    pages = root.findall('.//{*}page')
    assert pages and len(pages) <= (8 if multipage else 3), 'Unexpected pagination.'
    if multipage:
        assert len(pages) > 1, 'Pagination fixture did not reach a second page.'
    text = []
    for page in pages:
        width, height = float(page.attrib['width']), float(page.attrib['height'])
        words = page.findall('.//{*}word')
        assert words, 'Unexpected blank page.'
        for word in words:
            left, right = float(word.attrib['xMin']), float(word.attrib['xMax'])
            top, bottom = float(word.attrib['yMin']), float(word.attrib['yMax'])
            assert 24 <= left < right <= width-24, 'Text clips the printable horizontal margin.'
            assert 24 <= top < bottom <= height-24, 'Text clips the printable vertical margin.'
        text.extend(word.text or '' for word in words)
    text = ' '.join(text)
    assert 'PRIVATE_ACCEPTANCE_ONLY' not in text, 'Private proof appeared in rendered content.'
    for phrase in expected:
        assert phrase in text, 'Expected synthetic content missing from rendered document.'
    return {'pages': len(pages), 'words': len(text.split()), 'expected_text_present':True, 'text_within_page':True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    marker = json.loads((output/'browser-summary.json').read_text())
    assert marker.get('synthetic_only') is True
    assert [b['name'] for b in marker['browsers']] == ['chromium','firefox']
    for name in ('libreoffice','pdftotext','pdftoppm'):
        assert shutil.which(name), 'Install the optional development rendering tool: '+name
    documents = []
    for browser in ('chromium','firefox'):
        for kind in ('resume','cover-letter'):
            file = output/f'{browser}-{kind}.docx'
            with ZipFile(file) as archive:
                xml = archive.read('word/document.xml')
                assert b'Synthetic Acceptance Applicant' in xml
                assert b'PRIVATE_ACCEPTANCE_ONLY' not in xml
            documents.append(file)
    stress = ['# Pagination acceptance fixture']
    for index in range(1,121):
        if index % 10 == 1:
            stress.append('## Synthetic section '+str(index))
        stress.append(f'- Synthetic row {index:03} — café résumé Ω; verified fixture text only.')
    pagination = output/'synthetic-pagination.docx'
    pagination.write_bytes(word_document('\n'.join(stress)))
    documents.append(pagination)
    # A fresh profile prevents attaching to an owner's running office session.
    with tempfile.TemporaryDirectory(prefix='jobagent-office-acceptance-') as folder:
        command(['libreoffice', '-env:UserInstallation='+Path(folder).as_uri(), '--headless',
                 '--convert-to','pdf:writer_pdf_Export','--outdir',str(output), *map(str,documents)])
    results = {}
    for document in documents:
        pdf = document.with_suffix('.pdf')
        assert pdf.is_file(), 'LibreOffice did not produce a rendered PDF.'
        expected = ['Synthetic Acceptance Applicant','Python','café résumé Ω'] if document != pagination else [f'Synthetic row {i:03}' for i in range(1,121)]
        results[document.name] = inspect_pdf(pdf,expected,document == pagination)
    command(['pdftoppm','-f','1','-singlefile','-scale-to','1200','-png',str(documents[0].with_suffix('.pdf')),str(output/'rendered-resume')])
    command(['pdftoppm','-f','2','-singlefile','-scale-to','1200','-png',str(pagination.with_suffix('.pdf')),str(output/'rendered-pagination-page2')])
    result = {'synthetic_only': True, 'renderer':command(['libreoffice','--version']).stdout.strip(), 'documents':results}
    (output/'document-summary.json').write_text(json.dumps(result,indent=2))
    print('LibreOffice rendered all five synthetic documents; expected Unicode/text, page margins and multi-page pagination passed.')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'],'a') as stream:
                stream.write('result='+str(error).replace('\n',' ').replace('\r',' ')[:350]+'\n')
        raise
