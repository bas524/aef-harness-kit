# implement

[Russian source](../../../.claude/skills/implement/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Implement one SDD for {{PROJECT_NAME}} from `{{SPEC_DIR}}/<NN>-*.md`. Use for “implement SDD NN” or “complete task NN.” Convert the `Test plan` to executable acceptance criteria, write the minimum code that satisfies them, run `verify` and the applicable `nfr-gate`, and prepare the review packet. The SDD defines the contract (Standards 2 and 3).

On `partial` admission work only on `allowed` from the admission record. Pass on that exact set of `requirement_ids` and stay within the admitted files. The full `Test plan` cannot expand admission beyond `allowed`. Stop if work depends on any `blocked` question. See “Ограниченный допуск” (limited admission) in [HANDOFF.md](../chain/HANDOFF.md).

## Procedure

0. Declare `target_files` before modifying anything (Standard 18). The router checks the working tree against the list and stops the chain for out-of-scope changes.
1. Read `Acceptance Criteria`, `Persistence / wire implications`, `Dependencies`, `Stop-conditions`, `Entity inventory`, `Open questions` and `Test plan`. Check `{{TASKS_DIR}}/PLAN.md` for completion of every dependency. Stop and tell the orchestrator if any are open.
2. Turn each admitted scenario into a separate test in `{{TEST_DIR}}` using the ID in its `Test:` line (`{{TEST_ID_FORMAT}}`). These scenarios define the complete scope of “done.”
3. List the inherited constraints (`{{INHERITED_CONSTRAINTS}}`) the change must preserve. Use `adr-write` for any deviation.
4. Implement the minimum behavior required. Apply `{{PAIRED_CHANGES}}` and the invariants for `{{RECURRING_DEFECTS}}`. For `{{HOT_PATHS}}` prepare for `nfr-gate` and add a benchmark if one is missing.
5. Run `verify` (build and all tests), followed by `nfr-gate` if a hot path changed.
6. Produce the handoff packet (Volume IV §5.2).

```text
artifact:         <diff and new tests>
evidence:         ["{{HANDOFF_DIR}}/<NN>/logs/verify.log", "{{HANDOFF_DIR}}/<NN>/logs/bench-*.log"]
evidence_summary: <human-readable summary with no evidentiary weight>
status:           produced
target_files:     [<the set declared in step 0>]
provenance:       model=<producer-model> role=Producer autonomy=R2
sdd_ref:          {{SPEC_DIR}}/<NN>-<slug>.md
```

## Stop conditions (Standard 2)

A listed `Stop-conditions` item or a newly discovered ambiguity requires `status: paused`. Ask the `Owner` using the `question` field. The router suggests whom to consult. Work can resume after resolution. Never guess the likely answer, implement both alternatives, or defer the choice in a `// TODO`.

Keep behavior within the SDD. Introducing entities outside the `Entity inventory` constitutes drift and blocks the MR (Standard 5). If you need a file outside `target_files`, pause. Leave commits to the human checkpoint. They are R1 actions and require human confirmation. Fix the cause of warnings. Stay in the foreground as a headless process until you have written the packet.
