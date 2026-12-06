import re

PROVINCES = (
    'Ontario', 'Quebec', 'British Columbia', 'Alberta', 'Manitoba', 'Saskatchewan',
    'Nova Scotia', 'New Brunswick', 'Newfoundland and Labrador', 'Prince Edward Island',
    'ON', 'QC', 'BC', 'AB', 'MB', 'SK', 'NS', 'NB', 'NL', 'PE',
)
MONTHS = (
    r'Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?'
    r'|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?'
)
# Capitalised words on one line, such as 'Lakeshore Health Analytics' or 'Northwind Inc.'
NAME = r"[A-Z][\w&'.-]*(?: [A-Z][\w&'.-]*)*"
PATTERNS = (
    ('ORGANIZATION', r'^(?:Company|Employer|Organization):[ \t]*(.+)$'),
    ('ORGANIZATION', rf'({NAME}) is (?:hiring|looking|seeking)'),
    ('ORGANIZATION', rf'\bJoin ({NAME})'),
    ('LOCATION', r'^Location:[ \t]*(.+)$'),
    ('LOCATION', rf"\bin ({NAME}, (?:{'|'.join(map(re.escape, PROVINCES))}))\b"),
    ('LOCATION', r'\b(Remote)\b'),
    ('DATE', rf'\b((?:{MONTHS})\.? \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}|\d{{4}}-\d{{2}}-\d{{2}})\b'),
)


class PostingRulesClient:
    """Finds employers, locations and dates with patterns, in the shape Comprehend returns.

    The ApplySmart AWS account's service control policy denies Amazon Comprehend, so these
    rules stand in for it. ComprehendClient has the same method if that access opens.
    """

    def detect_entities(self, text):
        entities = [
            {'Type': entity_type, 'Text': match.group(1).strip(), 'BeginOffset': match.start(1)}
            for entity_type, pattern in PATTERNS
            for match in re.finditer(pattern, text, re.MULTILINE)
        ]
        return sorted(entities, key=lambda entity: entity['BeginOffset'])
