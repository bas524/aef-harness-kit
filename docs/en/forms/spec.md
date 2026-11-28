# Requirement delta

[Russian source](../../../openspec/schemas/aef/templates/spec.md)

Keep tool-readable field names and values exactly as shown.

Use a requirement ID matching `REQ_ID_PATTERN` and a source pinned to a Git commit and fragment. The literal `Источник:` means “source.” Each scenario names an action, an observable result and the check that verifies it.

```markdown
## ADDED Requirements

### Requirement: <observable behavior>
The system SHALL <verifiable obligation>.
ID: <requirement ID>
Источник: `repo:<path>@<commit>#<fragment>`

#### Scenario: <condition>
- **WHEN** <action>
- **THEN** <observable result>
- Test: <path::test or manual with justification>
```
