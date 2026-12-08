"""Small resume files built in code, for the tests."""

import io
import zipfile
from xml.sax.saxutils import escape

from .accuracy import SAMPLES_DIR

RESUME_LINES = [
    'Jordan Lee',
    'jordan.lee@example.com | 416-555-0100',
    'EDUCATION',
    'Computer Science, Sheridan College (2023 - 2027)',
    'EXPERIENCE',
    'Co-op Developer, ABC Corp (May - Aug 2025)',
    'Skills: Python, Django, React, AWS',
]

# Looks like a PDF to the upload check, but has no cross-reference table, so it can't be opened.
DAMAGED_PDF = b'%PDF-1.7\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n'


def make_pdf(lines=RESUME_LINES):
    """A one-page PDF showing each line, or with no text layer at all when lines is empty."""

    def pdf_string(text):
        return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')

    shown = ' '.join(f'({pdf_string(line)}) Tj T*' for line in lines)
    stream = f'BT /F1 11 Tf 14 TL 72 720 Td {shown} ET' if lines else ''
    objects = [
        '<< /Type /Catalog /Pages 2 0 R >>',
        '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] '
        '/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>',
        f'<< /Length {len(stream)} >>\nstream\n{stream}\nendstream',
        '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ]
    pdf = b'%PDF-1.7\n'
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f'{number} 0 obj\n{body}\nendobj\n'.encode('latin-1')
    xref = len(pdf)
    pdf += f'xref\n0 {len(objects) + 1}\n0000000000 65535 f \n'.encode()
    pdf += ''.join(f'{offset:010d} 00000 n \n' for offset in offsets).encode()
    pdf += f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n'.encode()
    pdf += f'startxref\n{xref}\n%%EOF\n'.encode()
    return pdf


def make_docx(lines=()):
    """A DOCX package with one paragraph per line."""
    paragraphs = ''.join(f'<w:p><w:r><w:t>{escape(line)}</w:t></w:r></w:p>' for line in lines)
    document = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{paragraphs}</w:body></w:document>'
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as package:
        package.writestr('[Content_Types].xml', '<Types/>')
        package.writestr('word/document.xml', document)
    return buffer.getvalue()


def sample_pdf(name='r01-amara-singh'):
    """One of the sample resumes used to measure section accuracy, printed from a browser."""
    return (SAMPLES_DIR / f'{name}.pdf').read_bytes()
