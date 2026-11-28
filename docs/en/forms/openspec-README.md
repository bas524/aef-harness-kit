# Current-behavior specifications

[Russian source](../../../openspec/schemas/aef/templates/support/openspec-README.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

`{{OPENSPEC_DIR}}/` records what the system does now. Its document class is K2, engineering knowledge (Standard 6).

## Task references and archive admission

For a change using the `aef` schema, set `task_ref` in `.openspec.yaml` to the exact path of the open change directory relative to the component root, for example `task_ref: openspec/changes/0001-example`. The working metadata template defines the fields. [Metadata template](../../../openspec/schemas/aef/metadata.yaml)

For the legacy file-based workflow, use `task_ref: <task path from component root>` to identify the SDD or maintenance task file. Name the change after its SDD (`<NN>-<slug>.md`) or maintenance task (`M-<N>-<slug>.md`), without the extension. The path must resolve inside the component. Archive rejects a missing task or one outside the component.

Beside the ID of each new or modified SDD-delta requirement keep `Источник:` (source) with its revision and fragment. Transfer scenarios, `Test` identifiers and measurement conditions. This links the delta to its basis. Keep the requirement itself in one place. The reviewer checks the contents. Historical facts are never automatically rewritten.

For an SDD in the legacy file-based workflow, the bundled `openspec.py archive` checks that limited admission has ended and that `{{HANDOFF_DIR}}/<NN>/critic.input.json` is current. It checks full admission, the SDD path and snapshot, and the source references and revisions. Removing `aef-admission` alone is insufficient. Obtain a fresh, full `clean` verdict. The `Owner` must still decide acceptance. The archiver cannot verify a human signature. A maintenance task without an SDD needs no intent critic.

A passing `validate` confirms the draft delta's form. It grants no permission to archive. Archive has separate kit-specific admission checks that the official OpenSpec CLI does not perform. The installation must prevent agent writes to the task definition and admission record and permit archiving only after the human decision.

## AEF and OpenSpec artifacts

Volume II §2.2 describes how AEF uses the change and specification artifacts defined by OpenSpec. [OpenSpec project](https://github.com/Fission-AI/OpenSpec)

| Artifact | Location | Purpose |
|---|---|---|
| SDD with Standard 2's ten fields | `{{SPEC_DIR}}/NN-*.md` | Proposes the change. Passes through the critic, author, reviewer and gates. Becomes K4 history after acceptance. |
| Delta with ADDED, MODIFIED or REMOVED Requirements sections | `{{OPENSPEC_DIR}}/changes/<NN-slug>/specs/<capability>/spec.md` | After acceptance, the `doc-writer` describes the implementation here. |
| Current-behavior specification with `## Purpose` and `## Requirements` | `{{OPENSPEC_DIR}}/specs/<capability>/spec.md` | Authoritative account of current behavior, assembled by `archive` from deltas. |
| Change archive | `{{OPENSPEC_DIR}}/changes/archive/<YYYY-MM-DD>-<NN-slug>/` | Historical K4 material excluded from the agent's working-context index. |

Keep `Entity inventory`, `Stop-conditions`, `Owner`, `Autonomy Level`, `Rollback`, evidence packets and chain gates in the AEF layer. OpenSpec does not define them.

## Format compatible with OpenSpec CLI 1.13

```markdown
### Requirement: <name>
The system SHALL <observable behavior>.

ID: `<{{REQ_ID_FORMAT}}>`
#### Scenario: <name>
- **WHEN** <condition or action>
- **THEN** <observable result>
- Test: `<{{TEST_ID_FORMAT}}>`
```

Use the exact name as the `MODIFIED` or `REMOVED` key. Use `SHALL` or `MUST`. Every requirement needs at least one scenario with a body. The `Test:` line is a kit extension for executable criteria (Standard 3). The `spec-critic` and reviewer check it, while OpenSpec itself does not. Explicitly label and justify manual validation when a scenario lacks a test.

Within `## Requirements` and each delta section, reserve level-three headings (`### `) for requirements. The shared requirement parser in `openspec.py` and `trace.py` ignores fenced code and HTML comments beginning a line with `<!--`. Headings in those blocks do not define requirements.

## Requirement IDs

The `ID:` line after the `SHALL` statement comes from the SDD and survives transfer (Standard 3). Incidents use it to find violated requirements and maintenance tasks cite it in `Spec ref`. `openspec.py validate` rejects ADDED or MODIFIED without an ID, ADDED with an ID already in use in a current specification, MODIFIED changing an ID, and duplicate IDs across current specifications. A missing ID on a legacy requirement in a current specification raises a warning. Backfill that ID when appropriate. The official CLI reads the ID line as requirement body text.

## Tool

`.claude/chain/openspec.py` implements the necessary subset of the official CLI without dependencies. The directory layout remains readable by `openspec`.

```sh
python3 .claude/chain/openspec.py validate            # all current specifications
python3 .claude/chain/openspec.py validate <NN-slug>  # include this change's deltas
python3 .claude/chain/openspec.py archive  <NN-slug>  # merge deltas and move to archive/ at the human boundary
```

## Capabilities

List the project's closed set of capabilities (`<capability>` in paths) by object model. The knowledge writer introduces a capability in its first delta. The gardener fills in `Purpose` on archive.

## Versioned delivery

Applies when `{{RELEASE_MODEL}}` has the value `поставка версиями` (“versioned delivery”). A single deployed instance uses one knowledge coordinate, the main branch. For versioned releases the current-behavior specification lives alongside the code and branches with it (Volume II §2.2). Identify it by support branch or release tag.

- Apply the delta to every branch that receives the change. A backport to a support branch requires updating that branch's specification. A main-only update leaves the customer's version incorrectly documented from the first backport.
- One backport into three support branches requires three deltas, one per branch.
- A version outside `{{SUPPORTED_VERSIONS}}` is no longer maintained. Preserve its K4 knowledge and exclude it from the active index.
- When answering what the system does now, always identify the branch or tag.

## Retrospective documentation

For SDDs closed before current-behavior specifications were introduced, the gardener uses review reports and code to document one capability per pass in a maintenance task.
