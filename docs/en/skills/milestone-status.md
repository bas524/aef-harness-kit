# milestone-status

[Russian source](../../../.claude/skills/milestone-status/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Update the progress map for {{PROJECT_NAME}} after task closure (“task closed,” “update the plan”). Maintain `{{TASKS_DIR}}/PLAN.md` and `{{TASKS_DIR}}/CONTINUE-HERE.md` using recorded evidence (Knowledge, Standard 8).

## Prerequisites

Set `done` only after the reviewer and every gate have supplied `approved` packets with evidence, and the `doc-writer` has supplied `documented`. Open the files at the packet's evidence paths and verify that the checks ran (Standard 15). If an agent's `*.json` disagrees with `{{HANDOFF_DIR}}/<spec>/chain.log`, the harness-written log takes precedence. Report the discrepancy as its own finding (Standard 20).

## Procedure

0. Archive the delta with `python3 .claude/chain/openspec.py archive <NN>-<slug>`. Require zero errors and include the merge into `{{OPENSPEC_DIR}}/specs/` in the closure commit. If the change record is missing, the gardener documents the behavior retrospectively.
1. Change `planned` to `done` on the task row in `{{TASKS_DIR}}/PLAN.md`. State what was implemented and identify the test that confirms it.
2. Record the next step according to dependencies in `{{TASKS_DIR}}/CONTINUE-HERE.md`.
3. For a decision that changed an invariant, verify the ADR exists (`adr-write`).
4. Open maintenance tasks for remaining debt in `{{TASKS_DIR}}`.

Use the note format `✅ done (completed behavior; key test identifier)`.
