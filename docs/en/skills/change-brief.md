# change-brief

[Russian source](../../../.claude/skills/change-brief/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Explain a change in {{PROJECT_NAME}} to the human making the acceptance decision (Standard 4, Volume IV §§5.1 and 6.2). Describe what changed in the product's behavior and structure, choices that required judgment, and what can be rolled back. Include diagrams and traceable claims. Use this for “explain the change,” “prepare the explanation for the decision maker,” or the `explainer` stage.

## Prerequisites

The reviewer and gates returned `approved` and `doc-write` recorded the delta (`documented`). Explain the accepted implementation using the resulting artifacts. Deliver the explanation after `doc-write` and before the human checkpoint. Only the human can confirm acceptance.

## Procedure

1. Start with the delta to the current-behavior specification, then the reports in `{{REVIEWS_DIR}}/`, the ADRs, and the log and packets in `{{HANDOFF_DIR}}/<spec>/`. Read the diff last to establish structure and locate `file:line` references.
2. Fill in `openspec/schemas/aef/templates/acceptance.md`. Connect the result to the requirement, its executable check and the evidence from running it. Explain material decisions and any divergence from the original intent.
3. Verify that readers can follow each claim to a requirement, test or report. Include a reproducible demonstration when the result is observable.
4. Write one explanation in the role's designated output directory. On receiving the `explained` packet, the controller publishes the text to `acceptance.md`. The legacy file-based chain uses the same text as its brief in `{{REVIEWS_DIR}}`. The human decides acceptance.
