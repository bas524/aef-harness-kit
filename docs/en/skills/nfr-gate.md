# nfr-gate

[Russian source](../../../.claude/skills/nfr-gate/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Run this quality and verification gate for {{PROJECT_NAME}} whenever `{{HOT_PATHS}}` change. Use for “check performance,” “run the benchmarks” or “check for regression.” A hot-path regression above `{{NFR_THRESHOLD}}` blocks the change unless an ADR justifies the trade-off.

## Procedure

1. Build the release configuration with `{{BUILD_RELEASE_CMD}}`.
2. Run the benchmarks with a filter for the affected hot path and save the output.

   ```sh
   mkdir -p {{HANDOFF_DIR}}/<spec>/logs
   {{BENCH_CMD}} 2>&1 | tee {{HANDOFF_DIR}}/<spec>/logs/bench-<path>.log
   ```

3. Compare the baseline (`{{BASELINE_REF}}`) with the branch using `{{BENCH_METRIC}}`. Measure the main-branch baseline in a separate working copy and alternate baseline and branch runs in ABBA order. Two runs on the changed branch execute the same new code and cannot establish its cost. Repeat measurements with high variance. Base the verdict on measurements.
4. For an unjustified regression above `{{NFR_THRESHOLD}}` return `status: rejected` and report before/after values, metric and filter. Return `status: approved` when the difference is within noise or the trade-off has an ADR.

## Missing measurements and evidence

Without a benchmark, a performance regression on the changed hot path remains possible. Add a benchmark before issuing the verdict. Put paths to your own run logs in `evidence`. Record numbers in `evidence_summary` and the report in `{{REVIEWS_DIR}}`. Only the logs count as evidence under Standard 15. Restore the working tree to its initial state before exiting.
