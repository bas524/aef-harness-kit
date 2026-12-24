# Project settings for the harness

[Русский](PROJECT.md) · **English** · [Handoff contract](docs/en/chain/HANDOFF.md)

Document class **K1 — executable knowledge** under AEF Standard 6. Agents read the working document during execution. Use this page to look up slots. Enter project-specific values in `PROJECT.md`.

The working `PROJECT.md` is the single source of project values. Roles in `.aef/roles/`, skills in `.aef/skills/`, and the router in `.aef/checks/` use its slots and must never redefine their values locally. An unfilled slot (`{{…}}`) in the configured harness counts as fabricated harness configuration under Standard 15. Before the first chain run, `.aef/checks/check-placeholders.py` must report zero remaining slots. Record thresholds and the rationale for model selection in `.aef/policies/CALIBRATION.md` (Appendix C). The controller reads model and wrapper bindings for executable roles from `.aef/policies/chain.env`. [English calibration reference](docs/en/chain/CALIBRATION.md)

## Project

| Slot | Default | Meaning |
|---|---|---|
| `{{PROJECT_NAME}}` | | Project name as used in specifications. |
| `{{BEHAVIOR_REFERENCE}}` | | External specification or standard that defines the expected behavior of the whole product, such as an industry protocol specification. Where none exists, the working form uses `эталона нет — поведение задаёт только SDD` (“no external reference, the SDD alone defines behavior”). |
| `{{REFERENCE_DOCS}}` | | Reference documents used to reconstruct a missing requirement (Standard 2). The closed list of kinds is `docs` (user documentation published to customers), `contract` (an agreement or a specification agreed with the customer), `api` (public API contract), and `standard` (standard or regulatory requirement with which the product claims compliance). For each kind, give its address and how to retrieve a revision. Use `—` for an absent kind. The separate `{{BEHAVIOR_REFERENCE}}` applies to the whole product. |
| `{{RELEASE_MODEL}}` | | How users receive the product. The working values are `один развёрнутый экземпляр` (“one deployed instance”, knowledge is maintained on the main branch) and `поставка версиями` (“versioned releases”, each supported version has its own knowledge). |
| `{{PRODUCT_KB}}` | | Product knowledge repository URL and local clone path (Standard 6, Appendix H). It holds the higher-level requirements referenced by the SDD field `Источник:` (“Source”), the feature map, domain model, contracts, and cross-component ADRs. A requirement’s revision is the last commit that changed its file. The repository’s `components.yaml` is the sole source for neighboring components and their SDD locations (Appendix H). Leave the component list there. Task sessions have read-only access (Standard 18). |
| `{{PRODUCT_KB_PATH}}` | | Local clone of `{{PRODUCT_KB}}`, absolute or relative to the project root. Use `—` if there is no knowledge repository. The router reads the path from `chain.env` to check for writes to product knowledge (`KB-WRITE`). Lock the clone with `.aef/checks/kb-readonly.py lock <path>`. |
| `{{COMPONENT_BINDING}}` | | Local file mapping clones for intent decomposition checks (`trace.py intent`), absolute or relative to the project root. Each tab-separated row gives the component from the map, the clone path, and its main branch. For a monorepo, use a row containing `@code`, the code root, and the main branch. Include exactly one `@kb` row with the main branch of `{{PRODUCT_KB}}`. Relative paths within the file also start at the project root. Supply the file path in `chain.env`. Use `—` when there are no composite intents. |
| `{{COMPONENT}}` | | Component of this repository, the unit of merge and rollback (Standard 6). Each SDD declares it under `Компонент:` (“Component”). The value matches the component’s `name` in `components.yaml`. |
| `{{REQ_LEGACY_SOURCE}}` | `—` | During migration only, give the location of requirements awaiting transfer to `{{PRODUCT_KB}}` and a way to retrieve a revision (page version or `python3 .aef/checks/trace.py hash <file>`). Each reference to this temporary source gets a drift flag from the knowledge gardener. |
| `{{SUPPORTED_VERSIONS}}` | | For versioned releases, list every supported version and its branch. For a single deployed instance, use `—`. Knowledge about versions outside this closed list is historical (K4). |
| `{{PILOT_UNTIL}}` | | Inclusive UTC end date (`YYYY-MM-DD`) for a pilot with an incomplete harness (Standard 16, Appendix E). It must match the end date in the decision record (`PILOT-RECORD-MISMATCH`). Use `—` if items 1–6 and 9 are fulfilled. Set the value in `chain.env`. After the date, the router stops the chain (`PILOT-EXPIRED`). An extension requires evaluation of the preceding period, a new decision record, and a new date. Preserve the old record. |
| `{{PILOT_RECORD}}` | | Path to the pilot risk acceptance decision (“Принятие риска”), with an evaluation plan and evidence of plan review, using `openspec/schemas/aef/templates/support/pilot-exception.md`. Use `—` for a complete harness. A missing record (`PILOT-UNRECORDED`) or a missing, incomplete, or unreviewed plan (`PILOT-PLAN-*`) blocks pilot admission. |

## Repository layout

| Slot | Default | Meaning |
|---|---|---|
| `{{WORKFLOW_CONFIG}}` | | Path of the single JSON configuration for native execution. It defines adapters, authority, profiles, and exceptions. |
| `{{WORKFLOW_STORE}}` | | Absolute path to protected durable storage outside the worktree. Only the controller process may write state, decisions, and audit records. |
| `{{SPEC_DIR}}` | | Directory for standalone SDDs in the earlier file-based workflow. The `aef` profile defines a change in `openspec/changes/`. The previous path was `<SPEC_DIR>/<NN>-<slug>.md`, with template `openspec/schemas/aef/templates/support/sdd.md`. |
| `{{TASKS_DIR}}` | | Plan and maintenance tasks. The status map is `<TASKS_DIR>/PLAN.md` and the next step is in `<TASKS_DIR>/CONTINUE-HERE.md`. |
| `{{ADR_DIR}}` | | Directory of ADRs in MADR format (`NNNN-<slug>.md`), indexed in a table in `README.md`. |
| `{{REVIEWS_DIR}}` | | Review materials. Current engineering pointers are K2. Historical reports and acceptance records are K4. Assign the class to each document. |
| `{{OPENSPEC_DIR}}` | `openspec` | Capability specs and change deltas. The rules are in `{{OPENSPEC_DIR}}/README.md`. |
| `{{HANDOFF_DIR}}` | `handoffs` | Stage packages, run logs, and the chain log. Add the directory to `.gitignore`. |
| `{{TEST_DIR}}` | | Test directory. |

## Build and verification

| Slot | Default | Meaning |
|---|---|---|
| `{{BUILD_CMD}}` | | Full build in the verification configuration. Treat warnings as errors if the project requires it. |
| `{{BUILD_RELEASE_CMD}}` | | Release build command if the release configuration differs from the verification configuration. Otherwise use `—`. |
| `{{TEST_CMD}}` | | Full test run, with results written to standard output. |
| `{{TEST_FILTER_CMD}}` | | Run a single suite or test using `<TEST_FILTER_CMD> <identifier>`. |
| `{{TEST_ID_FORMAT}}` | | Executable criterion identifier format in a `Test:` line, for example `Suite.Case` or `path::test_name`. |
| `{{REQ_ID_FORMAT}}` | | Stable requirement identifier format in an `ID:` line, for example `REQ-<NN>-<k>`. The identifier survives both edits to the requirement and transfer to the capability spec. |
| `{{REQ_ID_PATTERN}}` | | Regular expression that recognizes a requirement ID in test code. Align it with `{{REQ_ID_FORMAT}}`. Without it, `trace.py tests` stops because it cannot distinguish orphan tests from ordinary text. |
| `{{BENCH_CMD}}` | | Performance benchmark command with filtering and repeated runs. Use `—` if there is no NFR gate. |
| `{{BENCH_METRIC}}` | | Metric and comparison method, for example median time per operation over N runs. |
| `{{BASELINE_REF}}` | | Location and collection procedure for the NFR baseline, such as a reference branch in a separate worktree or a baseline file. |

## Project invariants

Use closed lists (Standard 5). Include every member explicitly. Wording such as “and so on” is prohibited.

| Slot | Default | Meaning |
|---|---|---|
| `{{HOT_PATHS}}` | | Code paths where a change requires the NFR gate. |
| `{{NFR_THRESHOLD}}` | | Threshold above which the NFR gate returns `rejected`, for example a regression > 5% in `{{BENCH_METRIC}}`. |
| `{{INHERITED_CONSTRAINTS}}` | | Constraints inherited from the product’s history, with ADR references. Cover data formats, threading model, object model, and public contracts. Deviations require an ADR. |
| `{{PAIRED_CHANGES}}` | | Artifacts that must change together, such as serialization and deserialization, or a type registry and the code that traverses it. |
| `{{RECURRING_DEFECTS}}` | | Defect classes that have recurred in the project and the ADR that established the corresponding invariant. |
| `{{DIAGRAM_FORMAT}}` | | Text-based format for project diagrams. Version the source alongside the code. Image-only submissions are not accepted. |
| `{{DEMO_CMD}}` | | How to start an ephemeral product instance and run a before-and-after scenario. Use `—` if observability is unavailable. |
| `{{ENTITY_KINDS}}` | `type · method · header · storage-field · config · test-suite · concept` | Vocabulary for the entity registry’s `Kind` field. Extend it to fit the domain. |
| `{{SECURITY_SCOPE}}` | | The stage at which the security gate becomes active and what it checks. While the product has no network or external input, the working form uses `N/A до <этап>` (“N/A until <stage>”). |
| `{{CONFORMANCE_PRODUCTIONS}}` | | Productions that each need their own test, such as grammar alternatives, modes, or state branches. |
| `{{R1_ACTIONS}}` | | Actions that require human confirmation (R1). Include, at minimum, commits, pushes to a remote (`git push`), and edits to the build environment or dependency manifest. |
| `{{PLATFORM_FILES}}` | | Build environment and harness files whose modification routes a consultation to the agent platform owner. |
