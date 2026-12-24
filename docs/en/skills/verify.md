# verify

[Russian source](../../../.aef/skills/verify.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Build {{PROJECT_NAME}}, run its complete test suite and check build cleanliness. Use for “check the build,” “run the tests,” “verify” and before submitting any change for review or commit. These checks define completion for the verification stage.

## Procedure

0. Replace `<output_dir>` with the output directory from the task before running the commands. Save each run to a separate file. In the handoff packet `evidence` contains log paths (Standard 15).

   ```sh
   mkdir -p <output_dir>/logs
   ```

1. Build the verification configuration.

   ```sh
   {{BUILD_CMD}} 2>&1 | tee <output_dir>/logs/build.log
   ```

2. Run all tests.

   ```sh
   {{TEST_CMD}} 2>&1 | tee <output_dir>/logs/verify.log
   ```

   To run a single suite, use `{{TEST_FILTER_CMD}} <identifier>`.
3. Apply the project's warning policy. When warnings are errors, fix their causes and leave the warnings enabled.
4. If the release configuration differs, run `{{BUILD_RELEASE_CMD}}` and save the output in `<output_dir>/logs/build-release.log`. Release flags and disabled debug tracing can reveal issues missed by the verification build.

## Passing and reporting

Both configurations must build without errors and all tests must pass (zero failures). Return paths to nonempty logs in `evidence`. The router checks that each file exists and is nonempty. It treats missing evidence as fabricated verification. Establish whether the run passed from its actual results. Put the human-readable result in `evidence_summary`, which has no evidentiary weight. Require a passing run before declaring completion.
