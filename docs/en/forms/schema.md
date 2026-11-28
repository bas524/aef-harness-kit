# AEF OpenSpec schema and change metadata

Schema `aef`, version `1`, defines one bundle for intent, requirements, and acceptance. Each artifact below is a distinct section of that bundle. Complete its corresponding template. File presence alone provides no evidence of substantive review or of an Owner decision. [Working schema](../../../openspec/schemas/aef/schema.yaml) · [Working metadata template](../../../openspec/schemas/aef/metadata.yaml)

| Artifact ID | Generates | Template | Required artifacts |
|---|---|---|---|
| `proposal` | `proposal.md` | [proposal.md](proposal.md) | None |
| `specs` | `specs/*/spec.md` | [spec.md](spec.md) | `proposal` |
| `design` | `design.md` | [design.md](design.md) | `proposal` |
| `tasks` | `tasks.md` | [tasks.md](tasks.md) | `specs`, `design` |
| `acceptance` | `acceptance.md` | [acceptance.md](acceptance.md) | `tasks` |

The `apply` step requires `tasks` and tracks progress in `tasks.md`. Execute the workflow through `aef.py`. Critique, an architecture decision, independent review, and acceptance are mandatory.

## Change metadata

Fill in the change’s `.openspec.yaml` using the working metadata template and the field names below.

| Field | Value in the template or value to supply |
|---|---|
| `schema` | `aef` |
| `task_ref` | For `schema: aef`, use the exact path of the change directory relative to the component root, for example `openspec/changes/01-feature`. |
| `Version` | `1` |
| `Review Date` | Supply a date in `YYYY-MM-DD` format. |
| `Examples` | Point to the scenarios in `specs`. The working template’s “сценарии specs” means “scenarios in specs.” |
| `Machine Readability` | `Markdown` |
| `Cross References` | `proposal.md, design.md, tasks.md` |

The earlier file-based workflow stores its task definition separately. In that workflow, `task_ref` points to the SDD or maintenance task file whose name matches the change ID. For the native `aef` schema, the change directory itself contains the task definition. [File-based archive rules](openspec-README.md)
