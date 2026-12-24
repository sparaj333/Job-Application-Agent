"""Small, dependency-free Word exports of reviewed document text only."""
import html
from io import BytesIO
import re
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
ET.register_namespace('w', W)


def word_document(markdown):
    """Render headings/bullets; keep unsupported Markdown as literal text.

    Never interpret HTML, URLs, images, fields, or external relationships.
    Backslash escapes and HTML entities in generated Markdown become text.
    """
    if any(not (c in '\t\n\r' or 0x20 <= ord(c) <= 0xD7FF or
                    0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF)
           for c in markdown):
        raise ValueError('Document contains a control character unsupported by Word; edit it before downloading.')
    root = ET.Element(f'{{{W}}}document')
    body = ET.SubElement(root, f'{{{W}}}body')
    for line in markdown.split('\n'):
        line = line.removesuffix('\r')
        style = 'Normal'
        if line.startswith('# '):
            style, line = 'Title', line[2:]
        elif line.startswith('## '):
            style, line = 'Heading1', line[3:]
        elif line.startswith('- '):
            line = '• ' + line[2:]
        line = html.unescape(re.sub(r'\\([\\`*_{}\[\]()#+.!|>~])', r'\1', line))
        # Entity decoding can introduce an XML-invalid character too.
        if any(not (c in '\t\n\r' or 0x20 <= ord(c) <= 0xD7FF or
                        0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF)
               for c in line):
            raise ValueError('Document contains text unsupported by Word.')
        paragraph = ET.SubElement(body, f'{{{W}}}p')
        properties = ET.SubElement(paragraph, f'{{{W}}}pPr')
        ET.SubElement(properties, f'{{{W}}}pStyle', {f'{{{W}}}val': style})
        run = ET.SubElement(paragraph, f'{{{W}}}r')
        # Word uses explicit elements for tabs and line breaks.
        for token in re.split(r'([\t\r\n])', line):
            if token in ('\r', '\n'):
                ET.SubElement(run, f'{{{W}}}br')
            elif token == '\t':
                ET.SubElement(run, f'{{{W}}}tab')
            elif token:
                ET.SubElement(run, f'{{{W}}}t', {'{http://www.w3.org/XML/1998/namespace}space': 'preserve'}).text = token
    section = ET.SubElement(body, f'{{{W}}}sectPr')
    ET.SubElement(section, f'{{{W}}}pgSz', {f'{{{W}}}w': '12240', f'{{{W}}}h': '15840'})
    ET.SubElement(section, f'{{{W}}}pgMar', {f'{{{W}}}{key}': '1080' for key in ('top','right','bottom','left')})
    parts = {
        '[Content_Types].xml': '''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>''',
        '_rels/.rels': '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>''',
        'word/_rels/document.xml.rels': '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>''',
        'word/styles.xml': f'''<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:spacing w:after="120"/></w:pPr></w:style><w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="26"/></w:rPr></w:style></w:styles>''',
        'word/document.xml': ET.tostring(root, encoding='utf-8', xml_declaration=True),
    }
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        for path, content in parts.items():
            archive.writestr(path, content)
    return output.getvalue()
