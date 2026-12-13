# SCRUM-416 matching evaluation

The 20-pair synthetic evaluation produced **96.61% precision**, **91.94% recall**, and **94.21% F1** for identifying qualifications as matched or missing. These measurements describe this synthetic corpus. Performance on real resumes and postings remains unmeasured.

## Dataset and method

[evaluation_pairs.json](../../backend/matching/samples/evaluation_pairs.json) contains 20 synthetic resume and posting pairs across cloud computing, software development, data, networking, security, service, and documentation. The examples include qualifications that use aliases, ambiguous spellings, unrelated uses of technical words, missing skills, and required, preferred, or unspecified priority. All document text was written for this evaluation.

The ground truth was annotated by reading the pairs before running the extractor against the corpus. A qualification explicitly supported in the resume is a match. A qualification requested in the posting without explicit resume support is a gap. Annotation includes domain terms outside the dictionary and excludes incidental mentions. One annotator labelled the pairs and assigned priorities from posting wording and section headings. The extractor was held fixed for this evaluation.

Each evaluation item is the tuple of pair ID, canonical qualification ID, and expected outcome (`matches` or `gaps`). A true positive (TP) has the same qualification ID and outcome as the annotation. An extra finding is a false positive (FP), and a missed annotation is a false negative (FN). A wrong match/gap outcome creates one FP and one FN. Priority agreement is measured separately on true positives. The evaluator micro-averages across pairs by summing the counts before computing ratios.

## Measured results

| Measure | Calculation | Result |
|---|---|---:|
| Labelled qualifications | TP + FN | 62 |
| Predicted qualifications | TP + FP | 59 |
| True positives | | 57 |
| False positives | | 2 |
| False negatives | | 5 |
| Precision | TP / (TP + FP) | 96.61% |
| Recall | TP / (TP + FN) | 91.94% |
| F1 | 2 × TP / (2 × TP + FP + FN) | 94.21% |
| Correct priorities on true positives | Correct priorities / TP | 57/57 |

- The two extra findings were Ruby in a benefits paragraph about gemstones and GitHub as a separate skill inside a GitHub Actions qualification.
- The five missed findings were Splunk, ITIL, service desk ticket triage, Power Query, and remote desktop support. All five fall outside the current dictionary.
- Text similarity was 100.0% on the identical pair and 0.0% on the unrelated pair. It was also 0.0% on two pairs with supported qualifications expressed in different words, including `.NET` and `ASP.NET Core` in pair 02. Alias matching and literal token overlap measure different aspects of the text.

## Score and limitations

The engine normalizes Unicode and whitespace, lowercases for similarity, and preserves skill tokens such as `C++`, `C#`, and `.NET`. It fits a unigram TF-IDF vectorizer to the two input documents. The smoothed inverse document frequency for each token is `ln((1 + 2) / (1 + document frequency)) + 1`. It applies L2 normalization and reports cosine similarity scaled to 0–100 and rounded to one decimal place. A separate known-example test checks `Python SQL` versus `Python Docker` at 33.6%. The score measures overlap in wording. Hiring and interview decisions depend on factors outside this score. [scikit-learn TF-IDF documentation](https://scikit-learn.org/stable/modules/feature_extraction.html#tfidf-term-weighting)

The English-language rules recognize a fixed set of canonical skills and common aliases. Ambiguous terms, long wrapped lines, unusual headings, implicit skills, complex negation, and overlapping aliases can change the results. Evidence confirms a text mention. Judging proficiency, years of experience, equivalent education, and alternative qualifications requires human review. The corpus is small and has no independent second annotator or real-world sample.

## Reproduce

From the repository root, with the backend Compose image built:

```bash
docker compose run --rm --no-deps backend python -m matching.measure_accuracy
```

From `backend/` with requirements installed, run `python -m matching.measure_accuracy`. The script prints scores, discrepancies by pair, priority agreement, and aggregate metrics.
