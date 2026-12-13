"""Deterministic qualification evidence and pairwise text similarity."""

import re
import unicodedata
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .domain import Qualification, QualificationGap, QualificationMatch, QualificationPriority
from .skill_dictionary import SKILL_PATTERNS

_TOKEN = re.compile(r'\.net(?:\b|$)|c\+\+|c#|\w+(?:[./-]\w+)*', re.IGNORECASE)
_CLAUSE_BREAK = re.compile(r'(?<=[.!?])[ \t]+|;\s*|,\s+(?=(?:but|while|whereas)\b)', re.I)
_DASHES = str.maketrans(dict.fromkeys('‐‑‒–—−', '-'))
_REQUIRED = r'required|requirements?|must(?: have)?|essential|mandatory|minimum|basic'
_PREFERRED = r'preferred|desirable|nice[ -]to[ -]have|optional|bonus|(?:an? )?(?:plus|asset)'
_HEADING = re.compile(
    rf'^(?:(?P<preferred>{_PREFERRED})|(?P<required>{_REQUIRED}))'
    r'(?: (?:skills|qualifications|requirements|experience))?\s*(?::|$)',
    re.I,
)
_NEUTRAL_HEADING = re.compile(
    r'^(?:qualifications|skills|responsibilities|duties|about (?:you|us|the role)|'
    r'what (?:you will do|we offer|you bring)|benefits|education|experience|how to apply)'
    r'\s*(?::|$)',
    re.I,
)
_PREFERRED_CUE = re.compile(rf'\b(?:{_PREFERRED}|not required)\b', re.I)
_REQUIRED_CUE = re.compile(rf'\b(?:{_REQUIRED})\b', re.I)
_NEGATED_PREFIX = re.compile(
    r'\b(?:no|without|lack(?:ing)?|never)\s+(?:(?:prior |professional )?'
    r'(?:experience|knowledge|familiarity|worked|used)(?: (?:with|in|of|using))?\s+)?$',
    re.I,
)
_NEGATED_SUFFIX = re.compile(r'^\s+(?:experience\s+)?(?:is\s+)?(?:not needed|not necessary)\b', re.I)
_PRIORITY_RANK = {
    QualificationPriority.UNSPECIFIED: 0,
    QualificationPriority.PREFERRED: 1,
    QualificationPriority.REQUIRED: 2,
}


@dataclass(frozen=True)
class AnalysisResult:
    matched_qualifications: list[QualificationMatch]
    qualification_gaps: list[QualificationGap]
    fit_score: float


def normalize(text: str) -> str:
    return ' '.join(unicodedata.normalize('NFKC', text).translate(_DASHES).split())


def _tokens(text: str) -> list[str]:
    return [token for token in _TOKEN.findall(text.casefold()) if any(c.isalnum() for c in token)]


def has_usable_text(text: object) -> bool:
    return isinstance(text, str) and bool(_tokens(normalize(text)))


def _clauses(text):
    for line in text.splitlines():
        for clause in _CLAUSE_BREAK.split(line):
            excerpt = clause.strip()
            if excerpt:
                yield excerpt, normalize(excerpt).lstrip('•*- ')


def _mentions(text):
    for skill_id, title, pattern in SKILL_PATTERNS:
        for match in pattern.finditer(text):
            if not (
                _NEGATED_PREFIX.search(text[:match.start()])
                or _NEGATED_SUFFIX.match(text[match.end():])
            ):
                yield skill_id, title
                break


def extract_job_qualifications(text: str) -> list[Qualification]:
    qualifications = {}
    section_priority = QualificationPriority.UNSPECIFIED

    for excerpt, clause in _clauses(text):
        heading = _HEADING.match(clause)
        neutral_heading = _NEUTRAL_HEADING.match(clause)
        if heading:
            section_priority = QualificationPriority(heading.lastgroup.title())
            clause = clause[heading.end():].strip()
        elif neutral_heading:
            section_priority = QualificationPriority.UNSPECIFIED
            clause = clause[neutral_heading.end():].strip()

        priority = section_priority
        if _PREFERRED_CUE.search(clause):
            priority = QualificationPriority.PREFERRED
        elif _REQUIRED_CUE.search(clause):
            priority = QualificationPriority.REQUIRED

        for skill_id, title in _mentions(clause):
            previous = qualifications.get(skill_id)
            if previous is None or _PRIORITY_RANK[priority] > _PRIORITY_RANK[previous.priority]:
                qualifications[skill_id] = Qualification(skill_id, title, priority, excerpt)

    return list(qualifications.values())


def _resume_evidence(text):
    evidence = {}
    for excerpt, clause in _clauses(text):
        for skill_id, _ in _mentions(clause):
            evidence.setdefault(skill_id, excerpt)
    return evidence


def similarity_score(resume_text: str, posting_text: str) -> float:
    """Cosine of the L2-normalized TF-IDF unigram vectors, as a percentage."""
    if not (has_usable_text(resume_text) and has_usable_text(posting_text)):
        raise ValueError('Similarity requires two documents containing text.')

    vectors = TfidfVectorizer(tokenizer=_tokens, token_pattern=None, lowercase=False).fit_transform(
        [normalize(resume_text), normalize(posting_text)],
    )
    similarity = cosine_similarity(vectors[0], vectors[1])[0, 0]
    return round(float(min(1.0, max(0.0, similarity))) * 100, 1)


def analyze_comparison(resume_text: str, posting_text: str) -> AnalysisResult:
    score = similarity_score(resume_text, posting_text)
    resume_evidence = _resume_evidence(resume_text)
    matches = []
    gaps = []
    for qualification in extract_job_qualifications(posting_text):
        evidence = resume_evidence.get(qualification.id)
        if evidence:
            matches.append(QualificationMatch(qualification, evidence))
        else:
            gaps.append(QualificationGap(
                qualification, 'No matching evidence was found in the selected resume.',
            ))
    return AnalysisResult(matches, gaps, score)
