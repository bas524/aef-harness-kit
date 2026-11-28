# security-review

[Russian source](../../../.claude/skills/security-review/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Review {{PROJECT_NAME}} changes within `{{SECURITY_SCOPE}}`. That setting defines both the scope and the trigger for this security gate. Use for “review security” and changes involving external input, authentication, secrets or destructive operations. Return `N/A` for an out-of-scope change.

## Review scope

1. Check that the execution path enforces authentication and authorization. Configuration alone cannot establish enforcement.
2. Check that secrets stay out of logs, commits, defaults and session context (Standard 23).
3. Check handling of invalid external input lengths, truncation, overflow and bounds.
4. Check input backpressure, buffer limits and limits on concurrent streams or threads against hostile clients, as applicable to the component.
5. Check that destructive operations require permission and confirmation.

## Verdict

```text
status:   approved | rejected | N/A
evidence: ["{{HANDOFF_DIR}}/<spec>/logs/security-*.log"]
artifact: <what was checked, or why the change falls outside scope for N/A>
```

Use run-log paths as `evidence` (Standard 15). For `rejected` identify the specific vulnerability and affected criterion. Record a systemic decision in an ADR. Leave the code untouched and send the issue back to the author for correction.
