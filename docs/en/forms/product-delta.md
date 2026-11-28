# Product delta — SDD ID and title

[Russian source](../../../openspec/schemas/aef/templates/support/product-delta.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Describe the product function or domain-model change an accepted component task contributes to `{{PRODUCT_KB}}` (Volume IV §10.6). The `doc-writer` prepares the delta in the handoff packet. After the component MR merges, a separate knowledge task transfers it into product knowledge using `openspec/schemas/aef/templates/support/knowledge-task.md`. The component session has read-only access to `{{PRODUCT_KB}}`. Describe the accepted implementation. Where the SDD and code diverge, document actual behavior and record the discrepancy.

- **SDD:** `{{SPEC_DIR}}/<NN>-<slug>.md`.
- **Источник:** Source. Copy the source from the SDD's `Problem`, `product-kb:<ID>@<commit>`.
- **Компонент:** Component. `{{COMPONENT}}`.
- **Дельта компонента:** Component delta. `{{OPENSPEC_DIR}}/changes/<NN>-<slug>/`.
- **Составное намерение:** Composite intent. `product-kb:<intent ID>` or `—`.

## Функции

**Functions.** List changed function scenarios as users experience them. Each row cites the supporting component-delta requirement. If empty, remove the section and note that functions are unchanged.

| Function | What changed | Type | Component requirement |
|---|---|---|---|
| `product-kb:<function ID>` | `WHEN … THEN …` | ADDED / MODIFIED / REMOVED | `<requirement ID>` |

## Доменная модель

**Domain model.** List new concepts marked `new` in the SDD's `Entity inventory`, with definitions. A change in the meaning of an existing concept requires stopping the component task before coding (Volume IV §10.5).

| Concept | Definition | Type | Where used |
|---|---|---|---|
| `<concept ID>` | `<definition>` | ADDED | `<file:line>` |

## Целевой набор для задачи знания

**Target files for the knowledge task.** List the files in `{{PRODUCT_KB}}` that the task may modify. All other files are read-only.

- `<path in product-kb>`

## Принимает

**Acceptance authority.** The product owner accepts the function. The product analyst or business analyst accepts the domain model. The product owner acts when there is no such analyst.
