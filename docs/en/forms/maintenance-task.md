# Maintenance task — short name and ID

[Russian source](../../../openspec/schemas/aef/templates/support/maintenance-task.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Use this task class for a defect fix or environment maintenance (Standard 2). A maintenance task lacks the SDD's closed entity inventory, `Stop-conditions` and independent review of acceptance criteria. Passing a work plan off as a specification is antipattern 15.

A defect is a discrepancy with an active requirement in an SDD or current-behavior specification (`Spec ref`). A customer or tester report supplies a symptom. If there is no recorded requirement, recover one using an authoritative document (`{{REFERENCE_DOCS}}`) as described below. If there is no such document or the sources conflict, treat the request as a new requirement, even when reported as a bug. Use an SDD in the OpenSpec change package, or `openspec/schemas/aef/templates/support/sdd.md` on the legacy file-based route. If classification remains unclear, `ESCALATE` to a human.

- **Класс:** Class. Maintenance covering a defect fix, build environment, test infrastructure or harness.
- **Статус:** Status. Use `открыта` (open), `в работе` (in progress) or `закрыта` (closed).
- **Autonomy Level:** R1 | R2 | R3. Choose a level under Standard 14. R1 applies to irreversible actions. R3 requires permission under platform policy.
- **Заведено:** Opened. Record date and origin, such as SDD NN, incident or gardener audit.
- **Owner:** Name the individual acting as engineer on this task (Volume II §1.2).

## Symptom

Quote the exact observable output, log and platform and give reproduction steps. Treat the symptom as a hypothesis until you reproduce it. Reproduce it before opening a maintenance task.

## Spec ref

Identify the violated requirement by its stable `ID:` (`{{REQ_ID_FORMAT}}`). Use the accepted requirement's ID in `{{OPENSPEC_DIR}}/specs/<capability>/spec.md`. A defect may also be found against an SDD still under development. In that case cite `<component>/<SDD ID>:<requirement ID>@<commit>`. The commit pins the SDD in the component repository (`{{SPEC_DIR}}/<NN>-*.md`, `Acceptance Criteria`, Appendix I). A requirement name can change. Its identifier persists (Standard 3). Assign an ID to a legacy requirement the first time a task touches it (Appendix E).

If a supporting document defines the expected behavior, recover a missing requirement under Standard 2. Use only these four kinds of `{{REFERENCE_DOCS}}`:

- `docs` — user documentation published to customers.
- `contract` — a contract or specification agreed with the customer.
- `api` — the public API contract.
- `standard` — a standard or regulatory requirement the product claims to meet.

Correspondence, support tickets and oral requests do not establish expected behavior. Add the recovered requirement to the current-behavior delta with a new `ID:`, point `Spec ref` to that ID and record the supporting document with the literal source prefix:

```text
Источник: doc:<kind>:<document address>@<revision>
```

With no authoritative document, or conflicting documents, take the new-requirement route above.

When shipping versions (`{{RELEASE_MODEL}}`), specify `<requirement ID>@<product version>`. Use the specification on that version's branch. Checking main cannot establish whether the customer's version has the defect. For multicomponent products, find this component's branch and tag through the release manifest in `{{PRODUCT_KB}}` (Standards 2 and 6).

## Cause

Explain the mechanism that makes the code diverge from the requirement. Attach evidence such as a stack trace, diff or CI log. If the cause is unknown, record that and make establishing it the first step.

## Done criteria

List the test identifier (`{{TEST_ID_FORMAT}}`), a passing run and the applicable project checks, such as available dynamic analysis. The criterion is restored conformance to `Spec ref`. “Improved” is not a done criterion. Add any missing scenario and its test while preserving the requirement's meaning. New behavior needs an SDD. For a recovered requirement, also include the current-behavior delta, its source line and a test that refers to the requirement.

## Scope-lock

List the files the task may touch. If another file is needed, keep the scope fixed and revisit the task definition.

## Evidence

Give paths to the run logs that verify closure.
