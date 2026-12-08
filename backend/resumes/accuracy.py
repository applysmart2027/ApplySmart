"""Measures how well parsing sorts sample resumes into sections, for the report.

Each sample is a PDF next to a JSON file with the same name that holds the expected text of each
section, keyed by SectionType value. Words are compared per section, so the score doesn't depend on
how the PDF breaks lines.

A section is correct when at least SECTION_THRESHOLD of its expected words were parsed into it and
at least SECTION_THRESHOLD of the words parsed into it belong there. Section accuracy is correct
sections over expected sections. Word recall is the share of expected words that landed in the
right section; word precision is the share of parsed words that did.
"""

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .domain import SectionType
from .parsing import ResumeTextExtractor, SectionSplitter

SECTION_THRESHOLD = 0.8
SAMPLES_DIR = Path(__file__).resolve().parent / 'samples'


@dataclass
class Score:
    correct: int = 0  # words in the right section
    expected: int = 0
    parsed: int = 0

    def add(self, other):
        self.correct += other.correct
        self.expected += other.expected
        self.parsed += other.parsed

    @property
    def recall(self):
        return self.correct / self.expected if self.expected else 1.0

    @property
    def precision(self):
        return self.correct / self.parsed if self.parsed else 1.0

    @property
    def is_correct(self):
        return self.recall >= SECTION_THRESHOLD and self.precision >= SECTION_THRESHOLD


@dataclass
class SampleResult:
    name: str
    sections: dict = field(default_factory=dict)  # SectionType -> Score, expected sections only
    words: Score = field(default_factory=Score)  # every section, including unexpected ones

    @property
    def wrong(self):
        return [s for s, score in self.sections.items() if not score.is_correct]


def words(text):
    return Counter(re.findall(r'[a-z0-9]+', text.lower()))


def score_sample(name, expected, parsed):
    """expected and parsed map SectionType to text."""
    result = SampleResult(name)
    for section in SectionType:
        want, got = words(expected.get(section, '')), words(parsed.get(section, ''))
        score = Score(sum((want & got).values()), sum(want.values()), sum(got.values()))
        result.words.add(score)
        if want:
            result.sections[section] = score
    return result


def measure(samples_dir=SAMPLES_DIR):
    extractor, splitter = ResumeTextExtractor(), SectionSplitter()
    results = []
    for pdf in sorted(Path(samples_dir).glob('*.pdf')):
        labels = json.loads(pdf.with_suffix('.json').read_text(encoding='utf-8'))
        expected = {SectionType(name): text for name, text in labels.items()}
        sections = splitter.split(extractor.extract(pdf.read_bytes(), 'pdf'))
        parsed = {s.section_type: s.text for s in sections}
        results.append(score_sample(pdf.stem, expected, parsed))
    return results


def report(results):
    """The results as a Markdown table, one row per sample, then one row per section."""
    lines = [
        '| Sample | Sections correct | Word recall | Word precision | Not correct |',
        '|---|---|---|---|---|',
    ]
    total_sections = total_correct = 0
    words_total, per_section = Score(), {}
    for result in results:
        correct = len(result.sections) - len(result.wrong)
        total_sections += len(result.sections)
        total_correct += correct
        words_total.add(result.words)
        for section, score in result.sections.items():
            per_section.setdefault(section, []).append(score)
        wrong = ', '.join(s.value for s in result.wrong) or '–'
        lines.append(
            f'| {result.name} | {correct} of {len(result.sections)} | '
            f'{result.words.recall:.0%} | {result.words.precision:.0%} | {wrong} |'
        )
    accuracy = total_correct / total_sections if total_sections else 1.0
    lines.append(
        f'| **All {len(results)}** | **{total_correct} of {total_sections} ({accuracy:.0%})** | '
        f'**{words_total.recall:.0%}** | **{words_total.precision:.0%}** | |'
    )
    lines += ['', '| Section | Samples with it | Correct | Word recall | Word precision |',
              '|---|---|---|---|---|']
    for section in SectionType:
        scores = per_section.get(section, [])
        if not scores:
            continue
        combined = Score()
        for score in scores:
            combined.add(score)
        correct = sum(score.is_correct for score in scores)
        lines.append(
            f'| {section.value} | {len(scores)} | {correct} | '
            f'{combined.recall:.0%} | {combined.precision:.0%} |'
        )
    return '\n'.join(lines)
