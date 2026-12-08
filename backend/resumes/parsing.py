"""Reads the text out of a resume file and sorts it into sections (Upload Resume collaboration)."""

import io
import re
import zipfile
from xml.etree import ElementTree

from pypdf import PdfReader

from .domain import ParsedSection, SectionType

# word/document.xml is compressed; refuse to unpack one that would be larger than this.
MAX_DOCX_XML_BYTES = 20 * 1024 * 1024
WORD_NAMESPACE = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


class ResumeTextExtractor:
    def extract(self, content, file_type):
        """All the text in the file, one line per line of the page. Empty when there is none.

        Raises an exception when the file cannot be opened at all.
        """
        text = _pdf_text(content) if file_type == 'pdf' else _docx_text(content)
        # PostgreSQL text can't hold NUL characters, which some PDFs produce.
        return text.replace('\x00', '')


def _pdf_text(content):
    reader = PdfReader(io.BytesIO(content))
    if reader.is_encrypted:
        # Many PDFs are encrypted with an empty password only to stop editing. Others can't be read.
        reader.decrypt('')
    return '\n'.join(page.extract_text() or '' for page in reader.pages)


def _docx_text(content):
    with zipfile.ZipFile(io.BytesIO(content)) as package:
        if package.getinfo('word/document.xml').file_size > MAX_DOCX_XML_BYTES:
            raise ValueError('word/document.xml is too large to read.')
        root = ElementTree.fromstring(package.read('word/document.xml'))
    paragraphs = []
    for paragraph in root.iter(f'{WORD_NAMESPACE}p'):
        parts = []
        for node in paragraph.iter():
            if node.tag == f'{WORD_NAMESPACE}t':
                parts.append(node.text or '')
            elif node.tag == f'{WORD_NAMESPACE}tab':
                parts.append('\t')
        paragraphs.append(''.join(parts))
    return '\n'.join(paragraphs)


# Headings as students write them, lower case, with "&" written as "and". A heading in OTHER starts
# a section the review screen does not show, so its lines don't end up in the section above it.
OTHER = 'other'
HEADINGS = {
    SectionType.CONTACT: [
        'contact', 'contact information', 'contact info', 'contact details',
        'personal information', 'personal details',
    ],
    SectionType.SUMMARY: [
        'summary', 'professional summary', 'career summary', 'profile', 'professional profile',
        'personal profile', 'objective', 'career objective', 'professional objective', 'about',
        'about me', 'summary of qualifications', 'highlights of qualifications', 'overview',
    ],
    SectionType.EDUCATION: [
        'education', 'educational background', 'academic background', 'academic history',
        'academics', 'education and training', 'education and certifications',
        'academic qualifications', 'relevant coursework', 'coursework',
    ],
    SectionType.EXPERIENCE: [
        'experience', 'work experience', 'professional experience', 'relevant experience',
        'employment', 'employment history', 'work history', 'career history',
        'professional history', 'co-op experience', 'coop experience', 'internship experience',
        'internships', 'industry experience', 'technical experience', 'work and co-op experience',
    ],
    SectionType.SKILLS: [
        'skills', 'technical skills', 'key skills', 'core skills', 'core competencies',
        'competencies', 'skills and abilities', 'skills and tools', 'skills and technologies',
        'tools and technologies', 'technologies', 'technical proficiencies', 'skill set',
        'skillset', 'areas of expertise', 'expertise', 'programming languages',
    ],
    SectionType.PROJECTS: [
        'projects', 'academic projects', 'personal projects', 'technical projects',
        'selected projects', 'key projects', 'project experience', 'relevant projects',
        'side projects', 'capstone project', 'course projects', 'portfolio',
    ],
    OTHER: [
        'certifications', 'certificates', 'certifications and awards',
        'licenses and certifications',
        'awards', 'honours', 'honors', 'awards and honours', 'awards and honors', 'achievements',
        'accomplishments', 'volunteer', 'volunteer experience', 'volunteering',
        'community involvement', 'interests', 'hobbies', 'hobbies and interests', 'languages',
        'publications', 'references', 'activities', 'extracurricular activities',
        'extracurriculars', 'leadership', 'memberships', 'professional development', 'training',
        'courses', 'additional information',
    ],
}
SECTION_FOR_HEADING = {
    heading: section for section, headings in HEADINGS.items() for heading in headings
}
# A heading followed on the same line by its content, such as "Skills: Python, SQL".
INLINE_HEADING = re.compile(
    r'^(?P<heading>[^:|]{3,40}?)\s*(?::|\s\|\s|\s[–—-]\s)\s*(?P<rest>.+)$'
)
# Words that start a line inside a section far more often than they head one, such as
# "Languages: Python, Java" under Skills or "Technologies: React" under a project.
INLINE_LABELS = {'technologies', 'tools and technologies', 'programming languages', 'expertise',
                 'overview', 'about', 'languages'}
# "E X P E R I E N C E", which letter-spaced headings often extract as.
SPACED_LETTERS = re.compile(r'^(?:\w ){3,}\w$')


class SectionSplitter:
    def split(self, text):
        """Sorts the lines into sections by their headings.

        Lines before the first heading are the contact details. A section appears once, in
        SectionType order, and only when it has text; a repeated heading adds to the same section.
        """
        lines = {section: [] for section in SectionType}
        current = SectionType.CONTACT
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            heading, rest = _read_heading(line)
            if heading is not None:
                current = heading
                line = rest
            if line and current is not OTHER:
                lines[current].append(line)
        return [
            ParsedSection(section, '\n'.join(lines[section]))
            for section in SectionType
            if lines[section]
        ]


def _read_heading(line):
    """(section, rest of the line) when the line is a heading, otherwise (None, line).

    The section is OTHER for a heading the review screen doesn't show.
    """
    key = _heading_key(line)
    if key in SECTION_FOR_HEADING:
        return SECTION_FOR_HEADING[key], ''
    inline = INLINE_HEADING.match(line)
    if inline:
        key = _heading_key(inline['heading'])
        if SECTION_FOR_HEADING.get(key, OTHER) is not OTHER and key not in INLINE_LABELS:
            return SECTION_FOR_HEADING[key], inline['rest']
    return None, line


def _heading_key(line):
    line = line.strip()
    if SPACED_LETTERS.match(line):
        line = line.replace(' ', '')
    line = line.lower().replace('&', ' and ')
    line = re.sub(r'^[\d.)\s•▪●◦*#–—-]+', '', line)  # "01 Experience", "• Skills"
    line = re.sub(r'[:.\s]+$', '', line)
    return re.sub(r'\s+', ' ', line).strip()
