# Import job posting accuracy

On 15 Job Bank postings that the rules were never tuned on, the import now fills the employer, location and deadline correctly 15 times out of 15, the job title 14 times and the skills 14 times. Before the rules learned Job Bank's layout, the same postings scored 0 of 15 on employer, location and deadline, and 7 of them were refused with "No job details were found in this text".

Extraction uses the patterns in `backend/applications/posting_rules.py`, because the ApplySmart AWS account's service control policy denies Amazon Comprehend. Comprehend's accuracy could not be measured.

## Results

The samples are 30 real postings from the Government of Canada Job Bank, in two sets of 15:

- **design**: the postings used to find the gaps and write the fixes.
- **held-out**: 15 other postings, collected and labelled before any rule changed, so the fixes could not be shaped to them.

"Before" is the rules at commit `c496069`; "after" is the rules with the Job Bank layout fixes. A field counts as correct when it matches the hand-labelled value, ignoring case and surrounding spaces. A deadline must be the exact date. Skills must be the exact set. When the import refuses a posting, every field counts as found empty, because the student fills in the whole form by hand.

| Field | Design, before | Design, after | Held-out, before | Held-out, after |
|---|---|---|---|---|
| Job title | 9 of 15 | 15 of 15 | 7 of 15 | 14 of 15 |
| Employer | 0 of 15 | 15 of 15 | 0 of 15 | 15 of 15 |
| Location | 0 of 15 | 14 of 15 | 0 of 15 | 15 of 15 |
| Deadline | 0 of 15 | 15 of 15 | 0 of 15 | 15 of 15 |
| Skills | 14 of 15 | 14 of 15 | 14 of 15 | 14 of 15 |
| Refused as "no job details" | 6 | 0 | 7 | 0 |

Every listed skill was found in both sets (31 of 31 and 35 of 35); each set has one skill found wrongly.

The misses that remain after the fixes:

- Held-out 10: the page shows the title as "Computer programmer LMIA requested", and the title rule takes the whole first line.
- Design 04: a remote job "based in Québec, QC" returns "Remote", because "Remote" comes first on the line. The label is "Québec, QC"; "Remote" is a defensible answer, but the label was set before the run and stays.
- Design 02: the task "JavaScript Object Notation (JSON)" reads as the skill JavaScript.
- Held-out 14: "MS SQL Server" reads as the skill SQL. The labels count a skill only when the posting names it on its own, so this counts as wrong; a reader could fairly count it as right.

## What changed in the rules

Job Bank puts each value on the line under its heading, which no rule read. Three changes fixed that:

- The employer is the line after "Posted on <date> by" or "... for".
- A location is any "City, Province" in the text, where a city word has no capital after its first letter. In a pasted address such as `401Toronto, ON` or `YaletownVancouver, BC` only the city matches. The province list now includes the three territories.
- "Advertised until" counts as a deadline word.

The tests in `backend/applications/tests.py` cover each change, and the earlier tests for postings written in sentences still pass.

## Cost and speed

The rules run inside the backend process and cost nothing per call. Timing 100 runs over all 30 postings gave about 1.4 ms per posting (Python 3.13, development container).

Comprehend DetectEntities is billed in units of 100 characters, with a minimum of 3 units per request, at $0.0001 per unit for the first 10 million units a month ([AWS pricing page](https://aws.amazon.com/comprehend/pricing/); the per-unit figure is from its worked examples and [CloudZero's summary of the table](https://www.cloudzero.com/blog/amazon-comprehend-pricing/)). Counted from the sample files, the 30 postings average 1,953 characters, so they would take 600 units: $0.06 in total, or about $0.002 per import. The 20,000 character limit caps one import at $0.02. The free tier covers 50,000 units a month for the first 12 months.

## Limits

- All 30 postings come from one site with one layout. The held-out set shows the fixes work on Job Bank pages the rules never saw, not on postings in general. The unit tests cover postings with `Company:` and `Location:` labels and "is hiring" sentences, but no real postings from other sites were measured.
- The employer rule depends on Job Bank's "Posted on ... by" line. A copy that includes other text between that line and the employer name gets the wrong employer.
- The job title is always the first line, so anything the site adds to it, such as "LMIA requested", stays in the title.
- Skills come from a fixed list of 25 names. A skill outside the list, such as MySQL or PHP, is never found, and the labels count only names on the list.
- A skill name inside a longer phrase still counts, as JavaScript did in "JavaScript Object Notation" and SQL in "MS SQL Server".
- The labels are one person's reading of each posting.

## Samples

`backend/applications/samples/design/` and `backend/applications/samples/held-out/` each hold 15 postings in `postings/` and their labels in `expected.json`. Each posting is the text a student would copy from the page: the visible text from the job title to the "Advertised until" date, without the employment groups list and the page's buttons. The first line of each file names its Job Bank address and is skipped.

## Run the measurement

From `backend/`:

```bash
python -m applications.measure_extraction design
python -m applications.measure_extraction held-out
```

The script imports no Django and needs no database. With Docker, from the repository root: `docker compose run --rm --no-deps backend python -m applications.measure_extraction held-out`. It prints a mark for each posting and field, the totals, the skill counts, the number of refused postings, and each miss.
