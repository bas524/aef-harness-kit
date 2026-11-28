# cross-model-review

[Russian source](../../../.claude/skills/cross-model-review/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Use a different model with fresh context to review a submitted {{PROJECT_NAME}} change against the SDD, invariants and ADRs. Typical triggers include “review this diff,” “accept the SDD” and completion of `implement` (Review, Standard 13).

For `partial` admission, run your own checks for `allowed`. Read the diff to verify that `blocked` behavior has no implementation. Both scopes may share a file, so matching filenames alone proves too little. The packet's `requirement_ids` must exactly match `allowed`. An `approved` verdict covers only that scope.

## Two independent checks (Standard 13)

1. **Model.** A different model reduces shared blind spots (Law 6). See both model-binding columns in [CALIBRATION.md](../chain/CALIBRATION.md). The author and reviewer must differ in both.
2. **Context.** Begin with empty context. Receive only the SDD, the diff, `target_files` and paths to the author's logs. Exclude the author's analysis and self-assessment.

Apply both conditions whenever code is involved. The project records this rule in the calibration document because applying both costs less than classifying each task.

## Run the checks yourself (Standard 15)

Build and test through `verify`. Compare your results with the author's logs. If they disagree, report a separate blocking finding of fabricated verification. A `rejected` verdict also requires you to reproduce the defect and attach the log. Supply paths to your own logs in the `evidence` array.

## Review checklist

1. Each SDD `Test plan` scenario has a test (`{{TEST_ID_FORMAT}}`) that exercises the stated behavior. For traceability (Standard 3), run `python3 .claude/chain/trace.py tests <SDD> {{TEST_DIR}}`. Require zero errors and attach the log in `evidence`.
2. Flag every change that falls outside the SDD scope.
3. For hot paths run `nfr-gate` and check the regression against `{{NFR_THRESHOLD}}`. Check inherited constraints `{{INHERITED_CONSTRAINTS}}`, paired changes `{{PAIRED_CHANGES}}` and recurring defects `{{RECURRING_DEFECTS}}`.
4. Check the decisions in `{{ADR_DIR}}`. A changed invariant requires a new ADR.
5. For the closed-world drift audit (Standard 5), compare two sets, the new public entities in the diff and the `Entity inventory`. An unlisted entity blocks the MR. The orchestrator updates the inventory.
6. Every changed file must be within `target_files` (Standard 18).

## Handoff verdict (Volume IV §5.2)

```text
status:   approved | rejected | escalated
evidence: ["{{HANDOFF_DIR}}/<spec>/logs/reviewer-verify.log", ...]
artifact: <detailed review in {{REVIEWS_DIR}}/ with scenario-to-test map, drift audit and findings>
```

Approve only with full coverage of the admitted scope and intact invariants. On rejection, name the violated scenario or invariant and provide the reproduction. Return the fix to the author. After `CHAIN_MAX_ITER` unsuccessful rounds, set `escalated`. Disputed work stays out of the merge (default denial, §5.3).
