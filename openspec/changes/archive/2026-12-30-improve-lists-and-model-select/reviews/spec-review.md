# Spec review — improve-lists-and-model-select

Verdict: READY

| ID | Severity | Where | Finding | Evidence | Suggested action |
|---|---|---|---|---|---|
| S1 | minor | review-pages › "Reviews without a verdict in the history"; list-controls › "Row with the sum on two pages" | Two choices are settled as assumptions. No recorded answer backs them. First: the history shows "Done" and "No result" after a merge of the base branch, while the list row shows "Ready" for the same review. Second: the row "All" shows on every page. | proposal.md, Assumptions; review-pages/spec.md:57-59, 84-87; list-controls/spec.md:57-59; Q6 | Show both assumptions to the user. Ask: "After a merge of the base branch the list shows 'Ready', and the history entry shows 'Done' and 'No result'. Is this right?" |
| S2 | minor | review-records › "The list of reviews is searched and sorted by the server" | The cell can show two numbers, "7 → 3". The spec does not say that the sorting by "Findings" uses the present number. | review-records/spec.md:88-91; review-pages/spec.md:44-46 | Write "the number of findings of the last review" in the requirement. |
| S3 | minor | review-records › "Failed review between two verdicts" | The name says "failed", but the scenario has a cancelled review. The name becomes a test key. | review-records/spec.md:21-23 | Rename it to "Cancelled review between two verdicts". |
| S4 | minor | ui-inventory.md › settings, log | `other-model-field` does not link the scenario "Field for the exact name". `clear-filters-button` of the log is `existing`, but it now empties the new search too, and a new scenario covers this. | ui-inventory.md; management-pages/spec.md:44-46, 81-83 | Add the link. Set the log button to `in scope` with "Search the log without a result". |
