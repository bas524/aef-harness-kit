# Product knowledge task — ID and title

[Russian source](../../../openspec/schemas/aef/templates/support/knowledge-task.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

A separate task updates product knowledge in `{{PRODUCT_KB}}` (Volume IV §10.6). For an accepted implementation, a human opens the task at the acceptance boundary with the component MR and links to it in the MR description. For a change to the meaning of an existing domain concept, open it when the component task pauses under `Stop-conditions`. Accept the knowledge MR before coding resumes.

Use `.claude/chain/kb-task.py open` to work in a separate copy of `{{PRODUCT_KB}}`. Write only the target files below. Component code is read-only. Keep the clone identified by `PRODUCT_KB_PATH` read-only, since component task sessions use it.

- **MR компонента:** Component MR. Link to the merge request.
- **SDD:** Give the path.
- **Продуктовая дельта:** Product delta. For a transfer of accepted behavior, give the path to `product-delta.md`.
- **Принятая редакция компонента:** Accepted component revision. For a transfer, give the commit after the component MR merges. Leave the field empty until then.
- **Принимает:** Acceptance authority. The product owner accepts a function. The product analyst or business analyst accepts the domain model. The product owner acts when no such analyst is available.

## Вид

**Task kind.** Select one.

- [ ] Transfer an accepted implementation. Merge the knowledge MR after the component MR.
- [ ] Change the meaning of an existing concept (Volume IV §10.5). The component task has already paused under `Stop-conditions`. Accept the knowledge MR before coding resumes.

## Целевой набор

**Target set.** List exact relative paths to files in `{{PRODUCT_KB}}`. The `open` command rejects directories and glob patterns.

- `<path in product-kb>`

## Статус и исход — перенос принятой реализации

**Status and outcome for transfers of accepted implementations.** Close this task when a description consistent with the running code has merged. A decision to fix or revert code leaves the task open. For a change to an existing concept's meaning, the model is changed first. Accept that MR before implementation resumes.

| Event | Action |
|---|---|
| Component MR is pending | Wait. Keep the knowledge MR unmerged. |
| Component code returned for rework | Update the product delta when the implementation is finally accepted. |
| Component MR definitively rejected | Close the task without merging. |
| Component MR merged | Record the accepted component revision and open the knowledge MR. The period of known discrepancy starts here. |
| Knowledge MR contains an incorrect description | Correct the delta and reopen the MR. |
| Accepted behavior differs from the product function | Treat it as a post-acceptance defect. The product owner makes a Business Priority decision to fix or revert the behavior in a new component task. Past an irreversible boundary, reversion is impossible and the defect is an incident. Keep the knowledge task waiting, then describe the code in effect. |

The component acceptance decision covers the user-visible behavior before enablement. Acceptance of the knowledge MR covers only its description. Before opening the knowledge MR, run `.claude/chain/kb-task.py check <task-directory>` and require exit code 0. It detects writes outside the target set after they occur. Execution still requires a sandbox.

## Составное намерение

**Composite intent.** Use one knowledge task for the entire intent when the delta belongs to a composite intent.

- **Намерение:** Intent. `product-kb:<ID>`.
- **SDD и принятые редакции компонентов:** SDDs and accepted component revisions. Record each `<SDD> → <commit>`.
- Transfer the end-to-end scenario after all required component MRs have merged and its executable criterion has passed.
- Assess outcomes for the intent as a whole. If it is canceled after some component MRs merged, describe what remains in the running code after that decision. Canceling the unmerged tasks leaves the knowledge task open until the description of accepted changes has merged.
