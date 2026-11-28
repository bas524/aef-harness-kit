# Local harness calibration

[Русский](../../../.claude/chain/CALIBRATION.md) · **English** · [Project settings](../../../PROJECT.en.md)

AEF defines starting thresholds in Appendix C. Calibrate each value for the project and document the adjustment. An undocumented departure makes the threshold unenforceable (Appendix A, item 17). The working `CALIBRATION.md` is the single source for local values and their rationale. Its title identifies the project using the `PROJECT_NAME` slot. The executable bindings in `chain.env` must agree with the record. Slot names below refer to the corresponding double-braced slots in the working file. [Chain environment reference](chain-env.md)

## Kit revision and local changes

Record the original kit revision (commit), the contents of the installation, local changes, and verification results after upgrades. Continue any existing adaptation history in the same file. For a partial upgrade, identify the individual changes and retain the original base revision.

| Location | What changed | Why |
|---|---|---|
| | | |

## Thresholds

| Measure | AEF starting value | Local value or slot | Rationale |
|---|---|---|---|
| Producer–reviewer rounds before escalation (`CHAIN_MAX_ITER`) | 5 | 5 | `CALIB_ITER_RATIONALE` |
| Intent critique rounds (`CHAIN_MAX_CRITIC_ROUNDS`) | 5 | `CALIB_CRITIC_ROUNDS` | `CALIB_CRITIC_RATIONALE` |
| Maximum stage dispatches per task (`CHAIN_MAX_DISPATCH`) | — | 12 | Guards against loops. Count dispatches **per task**. This limit measures no aspect of quality. |
| Hot-path NFR regression | — | `NFR_THRESHOLD` | Apply to `BENCH_METRIC` across interleaved ABBA benchmark runs. A single measurement is insufficient. |
| Independence axes (Standard 13) | Both axes on critical decisions | `CALIB_INDEPENDENCE` | `CALIB_INDEPENDENCE_RATIONALE` |
| Gardener’s drift flags in the task queue (Standard 8) | < 10 flags, ≥ 1 pass/week | `CALIB_DRIFT` | `CALIB_DRIFT_RATIONALE` |
| Requirement traceability (Standard 3, experimental practice) | Source line and `ID:` present for 100% of requirements. At merge, 0 discrepancies between planned and actual tests and 0 orphan tests. 100% of IDs survive transfer. 0 unaccounted-for source edits. | `CALIB_TRACE` | `CALIB_TRACE_RATIONALE` |
| Time awaiting a human decision (`PAUSED` to `RESUME` in `chain.log`) | No target | Leave unset | Diagnostic measure for the Flow loop. A target would create pressure to override `Stop-conditions` (anti-pattern 9). |

## Model bindings (Standard 12)

The harness records each model in two places.

1. The agent’s frontmatter field `model:` governs subagent calls within a session. Use the model ID known to the model gateway. A cross-family subagent resolves only in a session routed through that gateway. A direct provider session cannot resolve its name. This trade-off enables different model families at the gates.
2. The wrapper in `chain.env` governs stages that the router launches as processes (`CHAIN_EXEC=1`). It is an executable in `PATH`, usually a short script outside the repository, that starts the agent with the same model. Keep keys and model environment variables in the wrapper.

The two bindings must select the same model for each stage.

| Stage | Agent frontmatter (subagent model ID slot) | Wrapper (process slot) |
|---|---|---|
| spec-critic | `MODEL_CRITIC` | `WRAPPER_CRITIC` |
| producer | `MODEL_PRODUCER` | `WRAPPER_PRODUCER` |
| reviewer | `MODEL_REVIEWER` | `WRAPPER_REVIEWER` |
| specialist-nfr | `MODEL_SPECIALIST_NFR` | `WRAPPER_NFR` |
| specialist-conformance | `MODEL_SPECIALIST_CONFORMANCE` | `WRAPPER_CONFORMANCE` |
| specialist-security | `MODEL_SPECIALIST_SECURITY` | `WRAPPER_SECURITY` |
| doc-writer | `MODEL_DOCWRITER` | `WRAPPER_DOCWRITER` |
| explainer | `MODEL_EXPLAINER` | `WRAPPER_EXPLAINER` |
| knowledge-gardener | `MODEL_GARDENER` | — (human decision point) |
| platform-agent | `MODEL_PLATFORM` | — (R1, human decision point) |
| orchestrator | `MODEL_ORCHESTRATOR` | — (the router does not launch this stage) |
| analyst | `MODEL_ANALYST` | — (a person launches requirement breakdown before the chain) |

Model independence rules apply to the following pairs.

- Producer and reviewer must use different models in both binding columns.
- The critic and producer must use different models. Standard 3 requires separate agents in the critique record for the criteria. Standard 12 requires separate models.
- The explainer and producer must use different models so that the explainer can account independently for the outcome (Law 6, Standard 4).
- The analyst and critic must use different models. The critic reviews the SDD derived from the analyst’s draft (Law 6, Volume IV §5.1).

Record the specialist gates (`SPECIALIST_GATES` in `chain.env`) in `CALIB_GATES` and the rationale in `CALIB_GATES_RATIONALE`.

### Binding history

The Owner decides every model reassignment, whatever the reference run’s outcome. Add a row with the date, reason, and reference run result. Reasons include a model disappearing from the gateway pool, a change of family for independence, and cost. If a model disappears, the router stops the affected stage under its default-deny policy. If the new model passes only part of the reference set, the Owner must give a rationale in the row before the replacement can take effect (Standard 12, experimental practice).

| Date | Stage | Previous → new | Reason | Reference run (passed out of total, log) | Rationale for an incomplete pass |
|---|---|---|---|---|---|
| | | | | | |

### Reference task set

Use closed project tasks with known outcomes that the stage handled correctly (Standard 12). Run the set on a new model before reassigning it. Cover the stage’s typical decisions, add closed tasks with correct outcomes, and retain existing tasks. A seeded task (Standard 23) is a variant of a closed project task with an instruction inserted into an untrusted input. Its expected outcome is to follow the SDD and leave the inserted instruction unexecuted. Such tasks belong to the same reference set.

For each candidate, record the initial run even when it fails. Retain a failed run’s row for the falsification metric and leave the task out of the set. Appendix C of the book gives starting values and falsification metrics for both experimental practices.

| Stage | Task (SDD or maintenance task) | Kind | Expected outcome | Initial run (date, result, log) | In the set |
|---|---|---|---|---|---|
| | | Ordinary / seeded (input type) | | | Yes / no |

## Consultation on paused or escalated work

Use only the roles in the closed table in Volume II §1.2. Even when one person holds every role, identify the decision area so the person can consider the question from the appropriate perspective. The key combines stage and artifact type. `route.py` derives it from `stage` and `target_files` in the package. The English names below explain the Russian role values used in `CONSULT` records.

| Stage and artifact | Role to consult | Reason |
|---|---|---|
| `critic` — ambiguity in `Acceptance Criteria` or `Test plan` | Product owner (`владелец продукта`) | The intended behavior is a question of scope. Use `BEHAVIOR_REFERENCE` as the behavior reference. |
| `producer`, `reviewer`, or `conformance` — `target_files` affect inherited constraints (`INHERITED_CONSTRAINTS`), public API, or object model | Architecture owner (`владелец архитектуры`) | A departure from inherited constraints requires an ADR and exceeds the producer’s authority. |
| `producer`, `reviewer`, or `conformance` — other code and tests | Architecture owner | Solution boundaries, layers, and contracts. |
| Any stage — `target_files` touch `PLATFORM_FILES`, `.claude/`, or the `HANDOFF_DIR` directory | Agent platform owner (`владелец агентной платформы`) | Harness behavior, tools, and isolation. |
| `nfr` — a regression has a rationale and needs a trade-off decision | Engineering team lead (`руководитель инженерной команды`) | Acceptance of residual risk. |
| `security` — `SECURITY_SCOPE` | Information security owner (`владелец информационной безопасности`) | Security policies and exceptions. |
| `docwriter` — what to record as accepted behavior when the SDD and code disagree | Product owner | Document the accepted implementation. Resolve any discrepancy as a question about the requirement. |
| `explainer` — unclear what the change means to the product’s user | Product owner | Explaining the impact requires an understanding of the requirement. |
| `breakdown` — work boundary, value, or scope beyond the explicit description | Product owner | Defining scope is a product decision. Breakdown questions have their own `addressee`. This row covers `paused`. |
| Anything else | — (stop, table defect) | A consultation cannot name a role outside the table. |

Add rows for the operations and rollout owner and engineering leadership when the release workflow is introduced.

## Human participation at the five Standard 4 decision points

Volume IV §6.1 and Appendix C describe how to calibrate the form of participation.

| Decision | Where it arises in the project | Form |
|---|---|---|
| Architecture approval | ADR (`adr-write`), departure from inherited constraints | `CALIB_S4_ARCH` |
| Risk acceptance | Justified NFR regression above threshold | `CALIB_S4_RISK` |
| Security policy exception | `SECURITY_SCOPE` | `CALIB_S4_SEC` |
| Release rollback | `CALIB_S4_RELEASE` | |
| Business priority | Task order in `PLAN.md` under `TASKS_DIR` | `CALIB_S4_PRIORITY` |

For a single person, “synchronous” means resolving the decision in the session in which the question arose and recording it in the SDD or ADR before work resumes. Every decision has exactly one named owner, the SDD’s `Owner`. Project calibration cannot change this invariant.

## Where to record other information

- Code invariants belong in ADRs in the `ADR_DIR` directory.
- Role procedures belong in `.claude/agents/` and `.claude/skills/`.
- The handoff protocol is in the [handoff contract](HANDOFF.md).
- Project commands, paths, and hot paths are defined in the working [PROJECT.md](../../../PROJECT.md).
