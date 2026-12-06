"""Measures how well the job posting import reads one folder of sample postings.

Run from backend/: python -m applications.measure_extraction [design | held-out]
design holds the postings the rules were tuned on; held-out holds postings they never saw.
It imports no Django, so it needs neither the database nor Docker.
"""

import json
import sys
from dataclasses import asdict
from pathlib import Path

from applications.domain import ExtractedPosting, PostingExtractionError, check_posting_text
from applications.posting_rules import PostingRulesClient

SAMPLES = Path(__file__).parent / 'samples'
FIELDS = ('job_title', 'employer', 'location', 'deadline', 'skills')


def extract(posting_text):
    try:
        check_posting_text(posting_text)
        entities = PostingRulesClient().detect_entities(posting_text)
        found = asdict(ExtractedPosting.from_entities(posting_text, entities))
    except PostingExtractionError:
        # The student sees an error and fills every field by hand, so nothing counts as found.
        return dict.fromkeys(FIELDS, '') | {'skills': [], 'refused': True}
    found['deadline'] = found['deadline'].isoformat() if found['deadline'] else ''
    return found | {'refused': False}


def is_correct(found, expected):
    if isinstance(expected, list):
        return {skill.lower() for skill in found} == {skill.lower() for skill in expected}
    return found.strip().lower() == expected.strip().lower()


def main(folder):
    samples = SAMPLES / folder
    expected = json.loads((samples / 'expected.json').read_text(encoding='utf-8'))
    rows, misses = [], []
    correct = dict.fromkeys(FIELDS, 0)
    skills_listed = skills_matched = skills_wrong = refused = 0
    for number, labels in expected.items():
        # The first line of each sample names its source; a student would not paste it.
        text = (samples / 'postings' / f'{number}.txt').read_text(encoding='utf-8')
        found = extract(text.split('\n', 1)[1])
        refused += found['refused']
        marks = []
        for field in FIELDS:
            right = is_correct(found[field], labels[field])
            correct[field] += right
            marks.append('yes' if right else 'no')
            if not right:
                misses.append(
                    f'{number} {field}: found {found[field]!r}, expected {labels[field]!r}'
                )
        listed = {skill.lower() for skill in labels['skills']}
        got = {skill.lower() for skill in found['skills']}
        skills_listed += len(listed)
        skills_matched += len(listed & got)
        skills_wrong += len(got - listed)
        rows.append(f'| {number} | ' + ' | '.join(marks) + ' |')

    print('| Posting | Title | Employer | Location | Deadline | Skills |')
    print('|---|---|---|---|---|---|')
    print('\n'.join(rows))
    print('| Correct | ' + ' | '.join(f'{correct[f]} of {len(expected)}' for f in FIELDS) + ' |')
    print(
        f'\nSkills: {skills_matched} of {skills_listed} listed skills found, '
        f'{skills_wrong} found wrongly.'
    )
    print(f'"No job details were found" shown for {refused} of {len(expected)} postings.')
    print('\nMisses:\n' + '\n'.join(misses))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'design')
