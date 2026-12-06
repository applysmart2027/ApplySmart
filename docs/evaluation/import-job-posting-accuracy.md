# Import job posting accuracy

On 15 real postings from the Government of Canada Job Bank, the import fills the job title correctly 9 times and the skills correctly 14 times, but finds the employer, location and deadline 0 times. Six of the 15 postings are refused with "No job details were found in this text", although each one is a job posting. The rules were written for postings in prose, and Job Bank puts every field under a heading on its own line, which none of the rules read.

Extraction uses the patterns in `backend/applications/posting_rules.py`, because the ApplySmart AWS account's service control policy denies Amazon Comprehend. Comprehend's accuracy could not be measured.

## Results

Measured on 2026-12-05 against commit `237aace`. A field counts as correct when it matches the hand-labelled value, ignoring case and surrounding spaces. A deadline must be the exact date. Skills must be the exact set. When the import refuses a posting, every field counts as found empty, because the student fills in the whole form by hand.

| Field | Correct | Why the misses happen |
|---|---|---|
| Job title | 9 of 15 | The first-line rule was right on all 15. The six misses are the six refused postings, where the title is never shown. |
| Employer | 0 of 15 | Job Bank shows the employer on its own line under "Posted on ... by". The rules look for a `Company:` label, "X is hiring" or "Join X". |
| Location | 0 of 15 | Job Bank shows "Location" as a heading with the value on the next line, often glued to the street address, as in `1255 Bay Street suite 401Toronto, ON`. The rules need `Location:` on the same line or "in City, Province". Posting 04 returned "Remote" for a remote job based in Québec, QC. |
| Deadline | 0 of 15 | Job Bank writes the closing date as "Advertised until" with the date on the next line. "Advertised until" is not one of the deadline words. |
| Skills | 14 of 15 | All 31 listed skills were found. One was found wrongly: posting 02 lists the task "JavaScript Object Notation (JSON)", which reads as JavaScript. Six of the 14 are refused postings that list no skills from the list, so they match by being empty. |

The per-posting table and every miss come from the script; see [Run the measurement](#run-the-measurement).

## Cost and speed

The rules run inside the backend process and cost nothing per call. Timing 100 runs over the 15 postings gave about 1.3 ms per posting (Python 3.13, development container).

Comprehend DetectEntities is billed in units of 100 characters, with a minimum of 3 units per request, at $0.0001 per unit for the first 10 million units a month ([AWS pricing page](https://aws.amazon.com/comprehend/pricing/); the per-unit figure is from its worked examples and [CloudZero's summary of the table](https://www.cloudzero.com/blog/amazon-comprehend-pricing/)). Counted from the sample files, the 15 postings average 1,911 characters, so they would take 294 units: $0.0294 in total, or about $0.002 per import. The 20,000 character limit caps one import at $0.02. The free tier covers 50,000 units a month for the first 12 months.

## Limits

- All 15 postings come from one site with one layout. The results describe Job Bank pages, not postings in general. The unit tests in `backend/applications/tests.py` cover prose postings with `Company:` and `Location:` labels and "is hiring" sentences.
- The rules cannot read a value that sits on the line after its heading. That one gap causes most of the employer, location and deadline misses.
- The province list has no territories, so a location such as "Whitehorse, YT" is never found.
- Skills come from a fixed list of 25 names. A skill outside the list, such as MySQL or PHP, is never found, and the labels count only names on the list.
- A word inside a longer phrase can count as a skill, as JavaScript did in "JavaScript Object Notation".
- The labels are one person's reading of each posting. Posting 04 could also be labelled "Remote".

## Samples

`backend/applications/samples/postings/` holds the 15 postings as a student would copy them from the page: the visible text from the job title to the "Advertised until" date, without the employment groups list and the page's buttons. The first line of each file names its Job Bank address and is skipped. `backend/applications/samples/expected.json` holds the labels.

## Run the measurement

From `backend/`:

```bash
python -m applications.measure_extraction
```

The script imports no Django and needs no database. With Docker, from the repository root: `docker compose run --rm --no-deps backend python -m applications.measure_extraction`. It prints a mark for each posting and field, the totals, the skill counts, the number of refused postings, and each miss.
