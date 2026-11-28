# doc-write

[Russian source](../../../.claude/skills/doc-write/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Document the accepted behavior of an SDD in {{PROJECT_NAME}} as a delta to the current-behavior specification (AEF and OpenSpec, Standards 6 and 7, Volume II §2.2). Use for “document this change,” “describe SDD NN's behavior” and the `doc-writer` stage after review and gates, before `milestone-status`.

## Admission and reuse

Skip this stage on `partial` admission. After full admission, set `task_ref: <path to original task>` in `.openspec.yaml`. Keep the complete `Источник:` (source), including revision and fragment, alongside the ID. Preserve scenarios and measurement conditions (see `{{OPENSPEC_DIR}}/README.md`). The reviewer and all gates must return `approved` and `verify` must pass.

Apply `REUSE > EXTEND > JUSTIFY > ESCALATE` before writing (Standard 16, item 9). If the requirement already exists in `{{OPENSPEC_DIR}}/specs/<capability>/spec.md`, use `MODIFIED` and its exact name to avoid duplicating overlapping behavior.

## Procedure

1. Read `Acceptance Criteria`, `Test plan`, `Open questions` and `Dependencies` in `{{SPEC_DIR}}/<NN>-*.md`, the diff and the tests. Check public API signatures against the code.
2. Build `{{OPENSPEC_DIR}}/changes/<NN>-<slug>/` following `{{OPENSPEC_DIR}}/README.md`. Include `.openspec.yaml`, `proposal.md`, `design.md` and `specs/<capability>/spec.md`. Use the appropriate `## ADDED Requirements`, `## MODIFIED Requirements` or `## REMOVED Requirements` heading. For each requirement use `### Requirement:`, `SHALL` and the SDD's `ID:` (preserve the existing ID on modification). Each `#### Scenario:` has WHEN, THEN and `- Test: <{{TEST_ID_FORMAT}}>`. Run `python3 .claude/chain/openspec.py validate <NN>-<slug>`. Require zero errors and save the log to `{{HANDOFF_DIR}}/<spec>/logs/openspec-validate.log`.
3. Limit the description to behavior evidenced by the SDD and code (Law 1). Where they diverge, describe the implementation and call out the discrepancy.
4. Use concise, verifiable statements.
5. If a product function changed or the domain model gained a concept, prepare `{{HANDOFF_DIR}}/<spec>/product-delta.md` using `openspec/schemas/aef/templates/support/product-delta.md` (Volume IV §10.6). Give function and concept IDs, the SDD reference and target files for a separate knowledge task. Only that task writes to `{{PRODUCT_KB}}`.

## Output and boundaries

Write `{{HANDOFF_DIR}}/<spec>/docwriter.json` with `status: documented`, `artifact` naming the change directory, `evidence` pointing to the validation log, `target_files` listing the change files and `product_delta` containing the path or `null`. The human boundary follows with `openspec.py archive <NN>-<slug>`, `milestone-status` and commit. For a product delta, the human opens a knowledge task with the component MR using `openspec/schemas/aef/templates/support/knowledge-task.md`.

Architectural decisions belong to `adr-write`, knowledge-base maintenance to `knowledge-gardener` and `milestone-status`, product-knowledge writes to the knowledge task (`.claude/chain/kb-task.py`), and tests to `implement`.
