# Business intent (INT) — ID and title

[Russian source](../../../openspec/schemas/aef/templates/support/intent.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

An INT records the full business requirement under Standard 1. Identify whose problem is being solved and what outcome they need. One INT covers one need or several inseparable needs. The SDD is the unit of implementation and verification. The intent is the unit of value and release decision. Record it once above its SDDs in `{{PRODUCT_KB}}/intents/` (Appendix I). Component task sessions have read-only access to this record. Changing the intent requires its own task and MR in `{{PRODUCT_KB}}` (Standard 18).

A human writes the five business fields. The `analyst` may propose interfaces and decomposition during requirement breakdown (Volume IV §5.1). A human records them. Capture the entire need in the five fields, including the problem, boundary and outcome. You may cite a contract, study or active constraint with revision and fragment. A separate copy of the requirement or user story is unnecessary.

A changed source does not automatically update an accepted intent. The gardener checks field sources and opens a drift flag. A human records whether to retain or revise the intent, with reasons. After revision, recheck the affected criteria, interfaces and SDDs. The tracker entry links to the intent. Maintain interfaces, decomposition and criteria here once.

```text
Version: <revision>
Review Date: <YYYY-MM-DD>
Examples: <reference to the end-to-end scenario below>
Machine Readability: Markdown, five named fields and addressable headings or IDs
Cross References: <links to active constraints, contracts or studies>
```

## Цель

**Goal.** Identify whose problem is being solved and what observable result must follow.

## Ограничения

**Constraints.** State what stays fixed and what the intent relies on, including relevant inherited constraints (`{{INHERITED_CONSTRAINTS}}`) and ADRs. Under `Граница работы` (scope of work), specify what this need includes and excludes.

## Критерии успеха

**Success criteria.** Define an executable end-to-end scenario across all SDDs (Standard 3). Passing each SDD's criteria alone does not establish the overall effect. Contract and integration checks may cover interfaces, but coverage of the whole intent must be explicit. Write the scenario before coding the first task and run it before the irreversible boundary (Standard 21). Include it in regression when shipping versions. If the accepted scenario moves to a function file, preserve its ID and update the intent's links to the new location. Keep one editable copy. If business impact will become visible after release, say how and when to evaluate it. Include a financial metric only if needed.

- End-to-end scenario: `WHEN … THEN …`, `Test: <{{TEST_ID_FORMAT}}>`.

## Критерии отмены

**Cancellation criteria.** Specify a condition under which the intent should not be undertaken. If one task drops out and the effect is unattainable without it, leave the remaining tasks out too. If other tasks have already merged, cancel the whole intent through the Business Priority decision (Standard 4).

## Ожидаемый бизнес-эффект

**Expected business impact.** Describe what will change for the business and how the change can be observed.

## Стыки

**Interfaces.** Optional for a single SDD. For multiple SDDs, describe existing and new interfaces, including names and data formats that create dependencies. The intent owns each interface. Store cross-component contracts in `{{PRODUCT_KB}}/contracts/`. Make tasks independent by fixing the interface before coding through architecture approval and an executable contract check (Standard 10). Record a changed invariant in an ADR.

The columns give the interface name, provider, consumer, contract (structure, field and format), and contract check, respectively.

| Стык | Кто отдаёт | Кто принимает | Контракт (структура, поле, формат) | Проверка контракта |
|---|---|---|---|---|
| `<interface name>` | `<providing component>` | `<consuming component>` | `<exact structure, field and format>` | `<{{TEST_ID_FORMAT}}>` |

## Декомпозиция

**Decomposition.** Optional for a single SDD. Remove the whole unused section, including the table. Use one SDD per component (Standard 6). Identify each by the pair of component and SDD ID (Appendix I). IDs can coincide across components. Use the component name from `components.yaml` in `{{PRODUCT_KB}}` and the SDD filename number from that component's `spec_dir`. Preserve leading zeros as a string. Mark maintenance and knowledge tasks with their own classes to exclude them from SDD checks. Duplicate pairs and unmapped components are errors.

Each SDD uses `Намерение: product-kb:<intent ID>@<commit>`. At that revision, `trace.py sdd` checks the pair against this table. Specify each SDD's scope and dependencies. The `Зависит от` (depends on) column accepts:

- `—` for no dependency.
- `технически: стык «<name>»` for work against a fixed interface contract that can start independently.
- `технически: <component>/<SDD ID>` for a technical dependency on a preceding task.
- `по усилию: <component>/<SDD ID>` for ordering by effort with no technical wait.

Separate multiple links with `;`. Technical dependencies between SDDs must be acyclic. `trace.py sdd` checks dependency kinds and the graph. If the interface cannot be fixed before coding, order the tasks sequentially and name downstream tasks in each task's `Rollback`.

| Класс | Компонент | ID SDD | Граница задачи | Зависит от |
|---|---|---|---|---|
| SDD | `<component from map>` | `<NN>` | `<task scope>` | `<typed dependency from the list above>` |
| задача знания | — | — | `<transfer of accepted description into {{PRODUCT_KB}}>` | `<SDD acceptance>` |

`Класс` means class, `Компонент` component, `ID SDD` SDD ID, `Граница задачи` task boundary and `задача знания` knowledge task.

## Owner

Enter the given name and surname of the engineer leading the intent. For Standard 4 decisions, follow Volume II §1.2. The product owner decides value and cancellation. Each SDD has its own `Owner`.
