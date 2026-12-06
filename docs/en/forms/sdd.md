# Task specification (SDD) — change name

[Russian source](../../../openspec/schemas/aef/templates/support/sdd.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Describe what must change and why (Standard 2). The second-level headings follow the ten Standard 2 fields in order, with the additional `Entity inventory` from Standard 5 and the supplementary `Open questions` section, as in Appendix H. Third-level headings subdivide fields for this kit.

Use a closed model (Standard 5). Name every entity introduced by the change in `Entity inventory`. Avoid open-ended wording such as “etc.,” “and others,” or “and similar.” It makes implementation drift undetectable. Validate before handoff. Only a valid SDD may go to the agent. During execution it is K1, executable knowledge (Standard 6). After acceptance it becomes K4 history. The `doc-writer` records a delta describing the accepted behavior for the current-behavior specifications in `{{OPENSPEC_DIR}}/specs/`.

```text
Version: <revision>
Review Date: <YYYY-MM-DD>
Examples: <Acceptance Criteria scenarios>
Machine Readability: Markdown, Requirement/Scenario/ID/Источник/Test
Cross References: <full INT, active ADRs and contracts>
```

## Problem

This mandatory Standard 2 field starts with the source of the higher-level requirement this SDD refines in `{{PRODUCT_KB}}` and the commit where it was read (Standard 3, Appendix H). Multiple source lines are allowed. Use the exact format so `trace.py sdd` can distinguish references from prose. An external `{{REQ_LEGACY_SOURCE}}` reference can provide context. Before admission, every individual requirement's source must resolve at a pinned Git revision of the full INT or supporting document.

```text
Источник: `product-kb:<full INT ID>@<commit>`
Компонент: `{{COMPONENT}}`
```

`Источник:` means source. Include exactly one `Компонент:` (component) line. Each SDD applies to one component (Standard 6). A change spanning components uses a composite intent (Standard 1) and a separate SDD for each. Add `Намерение: product-kb:<intent ID>@<commit>` to identify the revision whose decomposition names this component/SDD ID pair. At that revision, `trace.py sdd` checks the pair and follows `Источник: product-kb:…` references back to the full INT or business basis. Without decomposition, it checks the component map. If the source changes after drafting, the gardener records a drift flag.

Describe whose problem the task solves in terms of observable behavior.

### Reference

Identify the sections, interfaces and requirements in `{{BEHAVIOR_REFERENCE}}` covered by the change. If there is no reference, use `эталона нет, поведение задаёт эта SDD` (“no reference exists, this SDD defines the behavior”).

### Current state

Describe what exists today with `file:line` references and what is missing.

## Outcome

Mandatory Standard 2 field. Describe the observable change for a user or neighboring component after acceptance. State what the system does and the metric or behavior that reveals the effect.

## Constraints

Mandatory Standard 2 field. Identify the affected inherited constraints (`{{INHERITED_CONSTRAINTS}}`), what stays fixed and which decisions the change builds on, including ADRs and composite-intent interfaces. Deviations from a constraint require an ADR. Cite an interface contract as `product-kb:contracts/<file>@<commit>`. The counterpart's obligations are defined through that contract alone. The critic reads it at the cited revision.

### Dependencies

List the other SDDs that must close first.

## Architecture

Mandatory Standard 2 field. Describe modules and their contracts.

### Proposed API

List public signatures introduced or changed. Give each affected module a language-independent contract with preconditions, postconditions and state invariants (Standard 10). A module without a declared contract lacks a testable boundary and cannot be assigned as a unit of work.

### Persistence / wire implications

Identify new storage or wire-format fields, protocol frames, messages and migrations.

## Entity inventory

Provide a closed machine-readable table with stable IDs (Standard 5). An empty inventory makes the SDD invalid. A code entity missing from the inventory is drift and blocks the MR. Choose `Kind` from `{{ENTITY_KINDS}}`. A domain entity (`concept`) references the concept ID in the product's domain model (Appendix H). Internal entities require no domain reference.

| ID | Kind | Name | Note |
|---|---|---|---|
| `E1` | type | `<Type>` | |
| `E2` | method | `<Type>::<method>` | |
| `E3` | config | `<parameter>` | |
| `E4` | test-suite | `<Suite>` | |
| `E5` | concept | `<Concept>` | `{{PRODUCT_KB}}:domain/<concept ID>` |

## Acceptance Criteria

Mandatory Standard 2 field. Use requirement → scenario → `Test:` (Standard 3). Each assertion becomes a requirement with scenarios. The critic checks completeness in both directions and the knowledge writer can transfer accepted behavior mechanically. The name is the delta key for `MODIFIED` or `REMOVED`. Keep the stable `ID:` in `{{REQ_ID_FORMAT}}` when editing and archiving. Tests and maintenance `Spec ref` use that ID. Trace code through tests and commits, without annotating every line of code.

```markdown
### Requirement: <requirement name>
The system SHALL <observable behavior>. <Boundaries, interactions with existing modes, ordering, concurrency and errors.>

ID: `<{{REQ_ID_FORMAT}}>`
Источник: `product-kb:<ID or document path>@<commit>#<heading or ID>`

#### Scenario: <scenario name>
- **WHEN** <condition or action>
- **THEN** <observable result>
- Test: `<{{TEST_ID_FORMAT}}>`

### Requirement: <next requirement>
…
```

Use `repo:<path.md>@<commit>#<fragment>` for local sources. A commit has 7–40 hexadecimal characters. The fragment identifies an existing ID or heading anchor. Each requirement needs its own source, even with a source in `Problem`. Multiple sources are allowed. Give an NFR its own ID, measurement conditions, expected result, scenario and test. Put the configured `{{NFR_THRESHOLD}}` in that requirement once. In `Stop-conditions`, cite the requirement ID so there is only one copy of the threshold. The `Test:` identifier comes from the test plan. `manual` requires justification.

### Test plan

- Follow existing suites to define `<Suite>` in `{{TEST_DIR}}`.
- Number the tests (`<{{TEST_ID_FORMAT}}>`). Map each to a requirement scenario with `Test:` and include a test here for every scenario. The `spec-critic` checks completeness before implementation. The author of the criteria cannot be their sole judge (Standard 3).
- `Test:` records the plan before writing test code. The test code's reference to the requirement `ID:` records the actual link. The reviewer compares these with `trace.py tests`. An unimplemented test plan entry or an orphan test blocks acceptance.
- Add a benchmark when `{{HOT_PATHS}}` are affected and existing measurements do not cover them.

## Rollback

Mandatory Standard 2 field. Explain how to undo an incorrect change, including files to remove, whether storage formats are reversible and the impact on existing data.

## Autonomy Level

Mandatory Standard 2 field. The SDD author chooses the level using Standard 14's matrix of reversibility, cost of error and user impact. The harness enforces it.

- `R1` for irreversible actions (`{{R1_ACTIONS}}`).
- `R2` for an isolated branch or working copy with human acceptance.
- `R3` only for work permitted by platform policy.

## Stop-conditions

Mandatory Standard 2 field. List conditions for pausing work after it starts. On encountering one, the author sets `status=paused` and asks the `Owner` to decide.

- <First ambiguity, what is unclear and why a silent choice is impermissible.>
- <Second ambiguity.>
- If the NFR gate violates `<NFR ID from Acceptance Criteria>`, stop with the measurement results. Read the threshold and conditions from that requirement. The `Owner` decides the trade-off.

Resolve a known question before dependent work starts. An independent part may proceed under the limited admission procedure (“Ограниченный допуск” in `HANDOFF.md`). Record here the question, allowed and dependent requirements, the stop condition and the `aef-admission` block. The critic checks that the requirements suffice and that the part is independent. Acceptance of the whole SDD requires resolving the question and obtaining a new full `clean`.

Stop on any of these conditions for every SDD:

- A deviation from `{{INHERITED_CONSTRAINTS}}` is required. This needs an ADR.
- A required entity is missing from `Entity inventory`.
- A required file falls outside the declared `target_files`.
- A scenario cannot be expressed as an executable criterion.

## Evidence

Mandatory Standard 2 field. At task definition, name expected logs in `handoffs/<NN>/logs/` (Standard 15). They need not exist before implementation. At handoff, the results must exist at the named paths and the packet's `evidence` must reference them. The reviewer runs the checks independently. An agent's statement that the tests passed is insufficient.

- `handoffs/<NN>/logs/<test-run log from Test plan>`
- `handoffs/<NN>/logs/<measurement log>` if the acceptance criteria include a measured NFR.

## Owner

Mandatory Standard 2 field. Give the first and last name of the individual serving as engineer on this task (Volume II §1.2). This person owns agent use and the session outcome and decides what to do on `status=paused` or `escalated`. A role title alone is insufficient. Enter the SDD author only if that person is also the task engineer. Fill in the field by the Specification → Architecture gate. An SDD without an owner cannot go to an agent. Consult the other accountable roles using the Volume II §1.2 table (`CALIBRATION.md`).

## Open questions

This supplementary section lists questions that do not affect implementation. Resolve questions that affect it before dependent work. For limited admission, record them and the work boundary in `Stop-conditions`.
