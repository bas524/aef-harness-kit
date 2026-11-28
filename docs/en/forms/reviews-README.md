# Review and gate reports

[Russian source](../../../openspec/schemas/aef/templates/support/reviews-README.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

`{{REVIEWS_DIR}}/` contains review and gate reports. This current index is K2 engineering knowledge. Keep it up to date with navigation. Classify each document individually. Active reading instructions are K2. Conclusions and acceptance records are K4. A K2 index does not authorize indexing the entire directory in an agent's working context.

## Historical reports (K4)

- `<NN>-<slug>.review.md` contains the reviewer's detailed scenario-to-test map, drift audit and findings.
- `<NN>-<slug>.nfr.md` records before and after measurements, metric, filter and baseline working copy.
- `<NN>-<slug>.security.md` and `<NN>-<slug>.conformance.md` cover the applicable specialist gates.

The chain stage writes its report when issuing its verdict. Link to logs in `{{HANDOFF_DIR}}/<NN>/logs/` and include numbers and conclusions in the report. Even when run logs are excluded from Git, retain evidence needed to reconstruct and replay a session (Standard 20).

Preserve historical reports as written when standard numbers, the SDD template or calibration change. References identify the edition in effect at the time of the run. Exclude reports from active agent context unless the SDD or maintenance task explicitly references them.
