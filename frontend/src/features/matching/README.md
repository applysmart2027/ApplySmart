# Matching

Resume Matching and Gap Analysis is available at `/matching`. The feature exports its route through `index.ts` and reads saved Applications records and actual Resume versions through those features' public APIs. The selection form enables confirmed resumes and postings that include source text.

Confirmation must be persisted by the Resumes API. Until the Resumes review UI adopts the SCRUM-415 responses and confirmation endpoint, confirm a test version through the backend workflow and reopen Matching to load it.

**Start Comparison** calls the Matching API and displays the current queue status. **Refresh Status** reads status and results. The failure screen presents the backend's reason and can retry a failed attempt. The results screen shows the document names, a fit score and counts, and separate matched and missing qualification panels with source evidence and priority. The score describes text similarity and hiring decisions depend on other factors.

The screen follows the layout and controls of the local Visual Paradigm **Match and Gap Results** wireframe. The numeric fit score occupies the wireframe's alignment summary. Missing evidence, empty result lists, and unavailable results have dedicated messages. The workflow was checked against the **Review Matches and Gaps** use-case details and the **Matching Overview** class diagram. Message-by-message verification still requires the dedicated UC-MG-02 collaboration diagram.

From `frontend/`, run:

```bash
npm test -- src/features/matching
npm test
npm run build
npm run lint
```

[Local demo, service contract, and ECS configuration](../../../../backend/README.md#resume-matching-and-gap-analysis)
