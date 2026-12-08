"""Score the independently annotated synthetic Matching evaluation corpus."""

import json
from pathlib import Path

from .analysis import analyze_comparison

PAIRS_PATH = Path(__file__).with_name('samples') / 'evaluation_pairs.json'


def measure(pairs):
    report = []
    for pair in pairs:
        expected = {
            (label, skill): priority
            for label in ('matches', 'gaps')
            for skill, priority in pair[label].items()
        }
        result = analyze_comparison(pair['resume'], pair['posting'])
        predicted = {
            (label, item.qualification.id): item.qualification.priority.value
            for label, items in (
                ('matches', result.matched_qualifications), ('gaps', result.qualification_gaps),
            )
            for item in items
        }
        correct = expected.keys() & predicted.keys()
        report.append({
            'id': pair['id'],
            'fit_score': result.fit_score,
            'true_positives': len(correct),
            'false_positives': sorted(predicted.keys() - expected.keys()),
            'false_negatives': sorted(expected.keys() - predicted.keys()),
            'priority_errors': sorted(
                (key, expected[key], predicted[key]) for key in correct if expected[key] != predicted[key]
            ),
        })
    return report


def main():
    pairs = json.loads(PAIRS_PATH.read_text(encoding='utf-8'))
    report = measure(pairs)
    true_positives = sum(row['true_positives'] for row in report)
    false_positives = sum(len(row['false_positives']) for row in report)
    false_negatives = sum(len(row['false_negatives']) for row in report)
    priority_errors = sum(len(row['priority_errors']) for row in report)
    precision = true_positives / (true_positives + false_positives) if true_positives else 0.0
    recall = true_positives / (true_positives + false_negatives) if true_positives else 0.0
    f1 = 2 * precision * recall / (precision + recall) if true_positives else 0.0

    for row in report:
        print(f"{row['id']}: fit {row['fit_score']:.1f}%, TP {row['true_positives']}, "
              f"FP {row['false_positives']}, FN {row['false_negatives']}, "
              f"priority errors {row['priority_errors']}")
    print(f'{len(report)} pairs | TP {true_positives} | FP {false_positives} | FN {false_negatives}')
    print(f'Precision {precision:.2%} | Recall {recall:.2%} | F1 {f1:.2%}')
    print(f'Priority correct for {true_positives - priority_errors}/{true_positives} true positives')


if __name__ == '__main__':
    main()
