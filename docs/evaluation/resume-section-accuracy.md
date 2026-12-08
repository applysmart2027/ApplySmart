# Resume section accuracy

Measured 2026-12-07 for Review Parsed Resume (SCRUM-194, SCRUM-196), with pypdf 7.3.0 on Python 3.13 in the backend's Docker image. To repeat it, run `docker compose run --rm backend python manage.py measure_section_accuracy` from the repository root.

## Method

The samples are 10 one-page resumes for fictional students, in `backend/resumes/samples/`. Each was written as an HTML page and printed to PDF with Microsoft Edge, so the PDFs have real fonts and a real text layer, the same as a resume exported from a browser or word processor. They differ on purpose in layout and heading style:

| Sample | Layout | Headings |
|---|---|---|
| r01 | Single column, serif | Upper case: EDUCATION, EXPERIENCE |
| r02 | Single column, sans serif | Professional Summary, Work Experience, Technical Skills, Academic Projects, Certifications |
| r03 | Short sections on the heading's line | Objective: ..., Skills: ... |
| r04 | Two columns, contact and skills in a sidebar | Contact, Profile |
| r05 | Letter-spaced headings | S U M M A R Y as the PDF stores it |
| r06 | Dates in a table column | Employment History, Academic Background, Core Competencies, Volunteer Experience |
| r07 | Numbered headings | 01 — Summary, 02 — Experience |
| r08 | Two experience headings | Career Objective, Relevant Experience, Co-op Experience, Skills & Tools, Awards |
| r09 | Single column, serif | Summary of Qualifications, Technical Proficiencies, Languages, Interests |
| r10 | Single column, sans serif | What I've Built, Toolbox |

Each PDF has a JSON file with the text that belongs in each of the six sections the review screen shows (Contact, Summary, Education, Experience, Skills, Projects). Text under Certifications, Volunteer, Awards, Languages or Interests belongs in none of them.

The command runs the same extractor and section splitter as an upload, then compares words section by section, so the result doesn't depend on where the PDF breaks lines. A section counts as correct when at least 80% of its expected words were parsed into it and at least 80% of the words parsed into it belong there. Section accuracy is correct sections divided by expected sections. Word recall is the share of expected words that ended up in the right section, and word precision is the share of parsed words that did.

## Results

Section accuracy is 95% (53 of 56 sections). Word recall and word precision are both 97%.

| Sample | Sections correct | Word recall | Word precision | Not correct |
|---|---|---|---|---|
| r01-amara-singh | 5 of 5 | 100% | 100% | – |
| r02-daniel-osei | 6 of 6 | 100% | 100% | – |
| r03-lina-haddad | 6 of 6 | 100% | 100% | – |
| r04-mateo-alvarez | 6 of 6 | 100% | 100% | – |
| r05-grace-kim | 6 of 6 | 100% | 100% | – |
| r06-omar-farouk | 4 of 4 | 100% | 100% | – |
| r07-sophie-tremblay | 6 of 6 | 100% | 100% | – |
| r08-priya-nair | 5 of 5 | 100% | 100% | – |
| r09-ethan-wong | 6 of 6 | 100% | 100% | – |
| r10-noah-brennan | 3 of 6 | 68% | 63% | Education, Skills, Projects |
| **All 10** | **53 of 56 (95%)** | **97%** | **97%** | |

| Section | Samples with it | Correct | Word recall | Word precision |
|---|---|---|---|---|
| Contact | 10 | 10 | 100% | 100% |
| Summary | 8 | 8 | 100% | 100% |
| Education | 10 | 9 | 100% | 80% |
| Experience | 10 | 10 | 100% | 100% |
| Skills | 10 | 9 | 90% | 100% |
| Projects | 8 | 7 | 88% | 100% |

## What the results show

The splitter finds sections by their headings. It handled every heading on its list, whatever the case, punctuation, numbering or letter spacing, and pypdf kept the reading order of the two-column and table layouts.

All three errors come from r10, which uses two headings the splitter doesn't know: "What I've Built" for projects and "Toolbox" for skills. Their lines stayed in the section above them, Education, so Education has words that don't belong (precision 80%) and Projects and Skills are empty. This is the main weakness of a heading list. A resume with an unusual heading loses that section, and the student has to notice it on the review screen.

## Limits of this measurement

These numbers are optimistic. The same person wrote the heading list and the samples, and nine of the ten use headings the list already had. Real student resumes have more unusual headings, multi-page layouts and decorative text. A fairer test is 10 real resumes from students who agree to share them, with names and contact details removed. Put each PDF in a folder next to a JSON file of its expected sections, in the same format as the samples, and run the command with `--samples <folder>`.

The samples have no scanned resumes. A file with no text layer fails parsing with the scanned-image message, and the automated tests cover that case separately.
