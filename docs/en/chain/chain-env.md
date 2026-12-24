# Chain environment settings

[Русский](../../../.aef/policies/chain.env) · **English**

The router, `route.py`, reads its executable chain bindings from `chain.env`. This is its sole source for wrapper names and repository layout. Record the rationale for each value in the working calibration document and keep the two in agreement. A value without a corresponding calibration entry is an undocumented local adjustment (AEF Appendix A, item 17). Make assignments in the working file. [Working chain.env](../../../.aef/policies/chain.env) · [Calibration reference](CALIBRATION.md)

| Setting | Binding and purpose |
|---|---|
| `WRAPPER_CRITIC`, `WRAPPER_PRODUCER`, `WRAPPER_REVIEWER`, `WRAPPER_NFR`, `WRAPPER_CONFORMANCE`, `WRAPPER_SECURITY`, `WRAPPER_DOCWRITER`, `WRAPPER_EXPLAINER` | Process launch wrappers for the corresponding stages. Specify the executable name in `PATH` or a path relative to the project root. Protected execution requires a protocol 1 wrapper. The optional event adapter passes client-specific command-line flags instead. Each slot has the same name as its setting. |
| `MODEL_CRITIC`, `MODEL_PRODUCER`, `MODEL_REVIEWER`, `MODEL_NFR`, `MODEL_CONFORMANCE`, `MODEL_SECURITY`, `MODEL_DOCWRITER`, `MODEL_EXPLAINER` | Model IDs that the stages must record in `provenance.model`. The calibration table records each choice. The specialist settings use the slots `MODEL_SPECIALIST_NFR`, `MODEL_SPECIALIST_CONFORMANCE`, and `MODEL_SPECIALIST_SECURITY`, respectively. The other slot names match their settings. |
| `SPECIALIST_GATES` | For event mode only. The protected controller reads `gates` from the selected JSON profile. This setting lists the specialist gates after review in execution order. Choose a subset of `nfr conformance security`. The kit ships with `nfr`. An empty string goes straight to the knowledge agent (`doc-writer`). Record that choice in the working `CALIBRATION.md`. |
| `SPEC_DIR`, `HANDOFF_DIR`, `REVIEWS_DIR`, `OPENSPEC_DIR`, `TEST_DIR` | Repository layout from `PROJECT.md`. Each setting uses its matching project slot. |
| `REQ_ID_PATTERN` | Regular expression used to find requirement IDs in test code for requirement traceability (Standard 3). |
| `PRODUCT_KB_PATH` | Path to the local product knowledge repository clone, absolute or relative to the project root (Standards 6 and 18). Use the literal em dash `—` for a single-repository product without a knowledge repository. Working-tree changes or unpushed commits in the clone stop the chain with `KB-WRITE`. |
| `COMPONENT_BINDING` | Project binding for the local clones used to check intent decomposition. The project settings describe the tab-separated file and its `@kb` entry. |
| `PILOT_UNTIL`, `PILOT_RECORD` | For a pilot on an incomplete harness (Standard 16, Appendix E), supply the exception end date (`YYYY-MM-DD`) and the path to the risk acceptance decision with its evaluation plan, using `openspec/schemas/aef/templates/support/pilot-exception.md`. Use `—` for a complete harness. The router stops the chain after the end date (`PILOT-EXPIRED`). Extension requires evaluation of the previous period, a new decision record, and a new end date. The router checks the plan’s structure (`PILOT-PLAN-*`). A person reviews its content. |
| `PLATFORM_FILES` | Space-separated path substrings. Matching a file routes a consultation to the agent platform owner. The template combines the project’s `PLATFORM_FILES` slot with `.aef/` and `handoffs/`. |
| `CHAIN_MAX_CRITIC_ROUNDS` | Intent critique round limit from the `CALIB_CRITIC_ROUNDS` slot. Implementation rounds have their own limit, `CHAIN_MAX_ITER`. |
| `WORKFLOW_CONFIG`, `WORKFLOW_STORE` | Native OpenSpec bindings defined in `PROJECT.md`. The first names the project’s workflow JSON. The second is the absolute path to protected storage outside the worktree. |

The project slot definitions are available in [English](../../../PROJECT.en.md).
