# CONTINUE HERE — next step

[Russian source](../../../openspec/schemas/aef/templates/support/CONTINUE-HERE.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

The `milestone-status` skill updates this form when each task closes.

- **Next SDD.** `{{SPEC_DIR}}/<NN>-<slug>.md`. Explain why this one is next, including dependencies or its place on the critical path.
- **SDD state.** Valid, missing `Owner`, missing `Entity inventory`, or missing `Stop-conditions`.
- **Where to start.** Have the `spec-critic` run `spec-critique` on that SDD. Leave coding until after critique.
- **Open `paused` tasks.** Enter “none” or link to the packet and its question.
