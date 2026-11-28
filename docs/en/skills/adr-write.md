# adr-write

[Russian source](../../../.claude/skills/adr-write/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Use this skill to record an architectural decision for {{PROJECT_NAME}} in MADR format (Knowledge, Standard 9). Typical requests include “create an ADR” and “record this decision.” It applies to changes in invariants such as inherited constraints, data formats, threading models, build layouts and technology choices. Keep numbered records in `{{ADR_DIR}}` so readers can revisit the reasoning.

## Check for duplicates before writing (Standard 16, item 9)

1. **REUSE** a decision already on record by citing it.
2. **EXTEND** a related ADR by adding a section or marking the previous decision `superseded`.
3. **JUSTIFY** a new decision by explaining how it differs from the closest existing record.
4. **ESCALATE** uncertainty to a human.

Two records for one invariant leave readers unsure which applies.

## Procedure

1. Check both `{{ADR_DIR}}/README.md` and the `NNNN-*.md` files. Assign the next ADR number by adding one to the largest number and formatting the result as four digits.
2. Create `{{ADR_DIR}}/NNNN-<slug>.md` from `openspec/schemas/aef/templates/support/adr.md`. Cover context, options, decision and consequences.
3. Set the status to `proposed`, `accepted`, `superseded by ADR-XXXX` or `deprecated`. Include `Review Date` (Standard 7).
4. Add an entry to the table in `{{ADR_DIR}}/README.md`.

## When an ADR is required

Record deviations from `{{INHERITED_CONSTRAINTS}}`. If you accept a nonfunctional requirement (NFR) regression as a deliberate trade-off, document the regression and its justification here. When a defect has recurred twice, record the resulting invariant (`{{RECURRING_DEFECTS}}`). Explain the reason for the decision. A restatement of the code leaves that question unanswered.
