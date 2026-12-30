# AEF harness reference

[Русский](../reference.md) · **English**

Use the reference from the revision installed in your project. It identifies the role responsible for each stage, explains why a run stopped and describes what each check establishes. For a first installation, see [Getting started](../../GETTING-STARTED.en.md).

[Change contents](#change-contents) · [Controller commands](#controller-commands) · [Installed protection boundary](#installed-protection-boundary) · [Project bindings](#project-bindings) · [Model checks](#model-checks) · [Tools and templates](#tools-and-templates) · [Glossary](#glossary)

## Who does the work

Agent instructions define roles, skills describe procedures, and OpenSpec templates define document formats. The project team supplies product settings, check commands and model bindings. The owner decides whether to accept the result. Verify each role’s project bindings before its first run. See the [handoff contract](chain/HANDOFF.md).

| Role | Responsibility |
|---|---|
| `orchestrator` | Coordinates the work. The router selects the next stage from the packet. |
| `analyst` | Drafts the change from the INT. A person confirms its meaning. |
| `spec-critic` | Reviews the specification and challenges its acceptance criteria before implementation. |
| `producer` | Makes the permitted changes and submits them for review. |
| `reviewer` | Independently verifies the change and its evidence. |
| `specialist-nfr` | Measures non-functional behaviour against the baseline. |
| `specialist-security` | Checks security boundaries. |
| `specialist-conformance` | Verifies conformance to project requirements and constraints. |
| `doc-writer` | Prepares the knowledge changes and hands off the product delta. |
| `explainer` | Prepares the change brief for the owner. |
| `knowledge-gardener` | Finds drift between documented knowledge, references and code. |
| `platform-agent` | Maintains the harness infrastructure. |

Each role instruction contains the shared role, project-specific settings and the handoff packet it must produce. Use the [role and skill index](README.md) to find the instructions. The [worked example](../../examples/usage-billing/run.sh) takes SDD 0031 through the real router in dry-run mode. It supplies simulated stage packets and runs the actual tests and validators. Templates live in [the OpenSpec schema](../../openspec/schemas/aef/schema.yaml).

## How the kit implements the standards

| Standard | Mechanism and limits |
|---|---|
| 1, 2 | The analyst drafts the proposal, requirements, inventory and questions in one OpenSpec change. An SDD names the component, owner and criteria for new behaviour. A maintenance task uses `Spec ref` to identify the requirement. A person starts the analyst on a model different from the critic’s. The chain stops for a human decision after the `drafted` packet. When looking up the owner, the router reads `Owner` from the SDD and reports an empty field as a Standard 2 violation. |
| 3 | Before implementation, the critic checks the scenarios and their `Test:` references. During verification the reviewer compares the plan with the actual tests and looks for references to unknown requirements. The gardener checks the source revision against the revision used for the SDD. |
| 4, 21 | The router stops after the explanation. The brief and successful checks inform the human decision. They do not grant approval. |
| 5 | The reviewer checks the entity inventory against code before the MR. The gardener also examines changes made outside the chain. |
| 6 | An SDD names one component. The gardener flags cross-component requirements and ADRs. The knowledge stage sets `product_delta` to a file path or `null`. The project must provide release-time knowledge verification. |
| 9 | The kit supplies an ADR form and a decision-recording skill. Review the substance of each ADR. |
| 12, 13 | Roles and model bindings are explicit. Critic and reviewer start in fresh contexts with the specification, changes and evidence paths. Re-run the role’s reference case after changing its model. |
| 15 | The router checks that each evidence file exists and is nonempty. It recomputes the working-tree fingerprint and compares it with the value in the packet. A match establishes that the covered files had the same state at the snapshot and at routing. The reviewer checks that the test ran. |
| 16 | For a pilot on an incomplete harness, configure the expiry date, risk decision, assessment plan and review record. Before launch the router checks the dates, required fields and review status. A person checks the signatory’s authority and the substance of the decision. |
| 18 | In a protected profile, the configured execution environment prevents writes outside the target files. The post-stage `target_files` check detects writes that have already occurred. A separate knowledge clone alone does not restrict filesystem or network access. |
| 19, 20 | The router checks transitions. The harness records observed events, whereas packets contain agents’ claims. To reproduce a run, retain its inputs, artifacts and environment and replay it in isolation. |
| 23 | Treat files read by agents as untrusted data. Configure read boundaries, network access and quotas for the project to protect secrets and availability. Role instructions and stage prompts include the untrusted-data rule. The calibration file includes test cases with planted instructions. |

## Checks when configuring or porting the harness

Requirement analysis. Within the component change, the analyst records scope and INT revision in `proposal.md`, scenarios in `specs/<capability>/spec.md`, the inventory in `design.md` and questions in `tasks.md`. A person decides interface contracts. For a composite intent, check dependency types and look for cycles in technical dependencies.

Traceability. The source line identifies the upstream requirement and its revision. Preserve each `ID:` when archiving the delta. For a reconstructed requirement, record the document it came from. Follow the accepted specification’s test reference in a clean clone.

Product knowledge. A component task gets read-only access to the product knowledge clone. Use a separate copy to update product knowledge. At acceptance, decide if the delta needs a separate knowledge task.

Evidence. The verifying stage fingerprints the tree before and after the run. Ignored files are excluded and submodules are unsupported. Matching fingerprints cannot detect an intermediate edit that was later reverted. The reviewer verifies independently and may rely on measurements from an instrument validated for the harness.

Pilot admission. Before a new launch, the router first checks admission through the expiry date inclusive in UTC, then checks the plan. The assessment date must fall within the admission period. The router does not read the evaluation outcome or intercept questions or briefs already addressed to a person. A person verifies authority and that the task is within the agreed pilot scope. Renewal requires a new decision stating the expiry date and scope.

Write boundary. A read-only stage must not modify any file, including files the author has already changed. Verify that the execution environment refuses a write by a real process and its child. Separately check that the scope check detects a change left on disk.

Critic disputes. Register the attempt before adjudication. The question, original fields and decision are recorded. If the critic leaves a dispute unresolved, the chain waits for the owner. Changes to the input after a verdict require a fresh critique.

**Handoff and decisions.** The packet carries `artifact`, `evidence`, `status` and `provenance`. The router uses `spec` to locate the task. From specification onwards, include `sdd_ref` and `autonomy_level`. The critic records `questions[]`. A paused stage supplies its `question`. The explainer uses a different model from the producer, starts with a fresh context and prepares a seven-section brief with links to evidence. At `explained`, the decision, commit and merge are in human hands in this implementation.

**Registering a dispute.** Each question has a closed set of options and an `answer_goes_to` destination. Outstanding questions override a clean verdict. The router registers a dispute and hashes its original fields. Only the configured critic can rule on it in a later round. An unresolved dispute waits for the owner. Restrict write access to the audit log to keep those records trustworthy.

**What can change after review.** The router fixes the inputs when the clean verdict arrives and compares their contents before dispatching the producer and at the explanation gate. A change made while the critic was reading is outside this guarantee. At the explanation gate the router reads the SDD from the task branch. It does not compare it with the MR. The explainer inherits the knowledge-stage files only as accepted. A later change stops the chain. The critic reads the intent and pinned interface contracts. Its inputs exclude the other component’s SDD. These checks do not establish admission of a successor task against its predecessor’s accepted delta or validate an interface contract within a component.

## Porting rules

- Each stage receives only its declared inputs. Use a fresh process or equivalent isolation to exclude the author’s reasoning history.
- The session-end hook invokes the router. Its code chooses the transition by stage and status. By default it prints the command. Enable dispatch explicitly to run the next stage. An unknown status, unknown gate or incomplete packet stops the chain. A missing launch wrapper also blocks dispatch. If a stopped stage has no consultation row, the owner must decide.
- Set each executable role’s model and wrapper in `.aef/policies/chain.env`. Record the rationale in `.aef/policies/CALIBRATION.md`. If you also run the role as a subagent, select the same model in the client settings.
- A stage finishes by writing its packet. Starting a background command does not complete the stage.
- A review report (K4) belongs to the revision reviewed. Keep its original references and execution conditions.

## Reading the event log

Open the task’s `chain.log`. The table covers common events. The explanations in each row follow the order of the event names. For example, after `SCOPE-VIOLATION`, compare the changed files with the stage’s target files. This event records a detected violation. It does not establish that the write was prevented.

| Event | What happened |
|---|---|
| `SEEN` | The router read a packet and recorded the stage, status, iteration and model. |
| `EVIDENCE` / `FABRICATED` | All listed evidence files exist and are nonempty, or at least one is missing or empty. |
| `TREE` / `BAD-EVIDENCE-TREE` / `STALE-EVIDENCE` / `FINGERPRINT-FAILED` | The fingerprint matches the current tree. The other events identify an invalid or missing packet fingerprint, a changed tree, or a fingerprint calculation failure, respectively. |
| `KNOWLEDGE-ACCEPTED` / `KNOWLEDGE-CHANGED` / `KNOWLEDGE-RECORD-CHANGED` | The harness recorded the accepted state. The next two events record detected changes to the knowledge-stage files and to the acceptance record, respectively. |
| `DISPUTE-OPENED` / `DISPUTE` / `DISPUTE-UNRESOLVED` | A dispute was registered, the critic recorded a ruling, or the question was referred to the owner. The chain waits for a human decision in the last case. |
| `BAD-DISPUTE` / `DISPUTE-MISSING` / `DISPUTE-UNREGISTERED` / `DISPUTE-TAMPERED` | The ruling is incomplete or inconsistent. The other three events distinguish a deleted record, an unregistered record and tampering with protected fields or recording a ruling outside the router. |
| `SCOPE` / `SCOPE-VIOLATION` | The changed paths are inside or outside the stage’s target files. |
| `KB` / `KB-WRITE` | The product knowledge clone is clean, or it has changes or unpushed commits. In the latter case the router stops. |
| `PRODUCT-DELTA` / `BAD-PRODUCT-DELTA` / `KNOWLEDGE-TASK-NEEDED` | The knowledge stage supplied a delta or explicitly reported none. An invalid field stops the chain. An accepted delta requiring a product knowledge change calls for a separate task at the human gate. |
| `PILOT` / `PILOT-UNBOUND` / `PILOT-BAD-DATE` / `PILOT-UNRECORDED` / `PILOT-RECORD-MISMATCH` / `PILOT-EXPIRED` | The pilot admission passed the structural checks. The failure events distinguish an unset expiry date, invalid date, missing or empty record, ambiguous or mismatched expiry, and expired admission. |
| `PILOT-PLAN-INCOMPLETE` / `PILOT-PLAN-BAD-DATE` / `PILOT-PLAN-UNREVIEWED` | The plan is missing, incomplete or unreadable. The other two failures identify an invalid evaluation date and the absence of a single complete positive plan review. |
| `KB-UNBOUND` / `KB-MISSING` | The knowledge clone path is unset or the clone is missing at that path. Both conditions block the transition. |
| `CRITIC` | The critic’s verdict and question count were recorded. |
| `CRITIC-CONTRACT` | A critic question concerns an interface contract. The router points to the architecture decision. |
| `CRITIC-INPUT` / `INPUT` / `INPUT-CHANGED` / `INPUT-UNREADABLE` / `NO-CRITIC-INPUT` | The critic’s clean verdict fixed the inputs. A subsequent check found matching, changed or unreadable inputs. The last event means the input record itself is missing, invalid or could not be saved. |
| `DISPATCH` | The next stage was dispatched. The entry identifies the model, prompt, log and execution mode. |
| `EXIT` / `INFRA-FAIL` | The harness recorded the exit code and whether the packet exists. A nonzero exit produces a separate launch or execution failure record. Consult the process log for the cause. |
| `PAUSED` / `CONSULT` | A stop condition prompted a request for a decision. The consultation hint identifies the role to contact, or NONE if no role is assigned for the stage. |
| `ESCALATE` / `CEILING` | The round limit or the overall task dispatch limit was reached. |
| `MISMATCH` | An agent claim conflicts with the harness observation. |
| `EXPLAINED` | The change brief was recorded. The stage is complete and a person decides. |
| `NOT-READY` / `BAD-EVIDENCE` | The packet lacks required fields, or evidence is not an array of paths. |
| `NO-WRAPPER` / `UNKNOWN-STATUS` / `UNKNOWN-GATE` | The launch wrapper is missing, the status is unknown or the gate is unknown. The router stops. |
| `RESUME` / `HUMAN-DECISION` / `HUMAN-GATE` | These entries record a person’s decision to resume, resolve a stop or pass a human gate. The harness records observable events itself. |
| `DRAFTED` | The draft is ready for a person. Execution waits for the decision. |
| `ROUTER-ERROR` | The router hit an internal error. Check the phase and exception type in the entry. |

## Change contents

The `aef` profile keeps the INT in `proposal.md`, architecture in `design.md`, criteria in `specs/<capability>/spec.md` and the plan in `tasks.md`. The workflow creates no separate copy of the SDD. The independent explanation produces `acceptance.md` late in the workflow. A shared INT remains a separate document. Each proposal references the INT by Git revision and fragment. Preserve historical SDDs and archives.

Set `WORKFLOW_CONFIG` to a single project JSON file and `WORKFLOW_STORE` to protected storage outside the worktree. Models and wrappers stay in `chain.env`. The native profile accepts only literal assignments in this file, without shell commands. See `openspec/schemas/aef/templates/support/workflow.json` for the closed configuration and `openspec/schemas/aef` for the schema and templates. OpenSpec CLI 1.13.1 is the verified version. Its ready status confirms that artifacts exist. AEF checks admission separately.

## Controller commands

Run the pinned copy of `aef.py` with `--root <worktree>` and one of these subcommands.

| Command | Result |
|---|---|
| `status <change>` | Shows the state, reason for stopping and pending decision card. |
| `next <change> --target-file <file>` | Sets the initial scope and runs one permitted stage. Later invocations reuse the scope. Repeating the command while execution or a human decision is pending does not launch another model. |
| `run <change>` | Runs ready roles in a prepared change until the first stop. |
| `record-decision <change> --source <reference>` | Verifies the original human record. An agent’s paraphrase or submitted JSON cannot replace it. |
| `resume <change> --decision <ID>` | Resumes work using the verified decision. |
| `verify <change>` | Runs mechanical checks. If reviewed code changes, sends the task back for independent review. |
| `archive <change>` | Moves the accepted change into the capability specification. |
| `audit <change>` | Exports the original inputs and evidence with a manifest. |
| `doctor` | Reports missing installation prerequisites. |

The `verify <change>`, `archive`, `audit` and `doctor` commands do not call a model. The separate installation check, `verify --installation --profile`, may call models.

### Running up to the next decision

Prepare the change with `aef next "$CHANGE" --profile product --target-file "$TARGET"`. If the critic clears it and the Owner approves the architecture, record the original decision with `aef record-decision "$CHANGE" --source "$SOURCE"`. Pass the returned ID to `aef resume "$CHANGE" --decision "$DECISION_ID"`.

At **R1**, the first `next` asks for permission to run the critic. Before each role launch, read `decision_card.r1_step` in `status`. Check the role, iteration and writable files. The reviewer step includes outstanding mandatory checks. After a human approves this step, use `record-decision` and `resume`, then `next` or `run`. Approval covers one launch. Architecture approval and acceptance remain separate decisions.

When the next action is a ready role, use `aef run "$CHANGE"`. The command reuses the profile and file scope. It returns one `status` snapshot. A normal pass stops at `decision_action=accept`. Read the card before recording a new decision. Recovery from `interrupted` requires a separate `next`. Archiving requires a separate `archive`. If another client advances the journal between stages, inspect the returned status before continuing. Finish active changes on the previous installation before switching controllers.

- Exit 0 means a status was returned, even for `blocked`.
- Exit 1 reports a read or validation error with `state=blocked` and `reason`.
- Both return one JSON object. Place `--root DIR` and `--json` before `run`. The latter selects compact output.
- Exit 2 indicates invalid arguments. Supply the change path only. `--profile` and `--target-file` belong to the initial `next`.

### Recovery after an interruption

After a process interruption, run `status`, then `next`. In the `interrupted` state the controller checks the outcome by `execution_id`. With valid authorization and unchanged inputs it finishes the confirmed transition and returns the next state without restarting the role. Use `verify` to retrieve the outcome without advancing. Never retry an execution whose outcome is unknown. If a human decision is pending, use `record-decision` and `resume` as before. After `PARTIAL-COMPLETE`, correct the contract and obtain full admission.

### One budget across attempts

R2 requires both quotas. Each `quotas` row (R1, R2, R3) sets `time_ms` and optionally `tokens`. Each configured number is an integer from 1 to 2147483647. Only R1 and R3 allow unlimited tokens. Omit the field on those levels to keep counting without a cap. Explicit zero or null is invalid.

1. Implement protocol 1 `operation=quota-capabilities` without a model call. Return `{"version":1,"hard_time":true,"hard_tokens":true,"observe_usage":true}`. When R2 omits `tokens`, also return `r2_default` with exactly `{"source":"session","scope":"change","unit":"input_plus_output","tokens":50000}` using `account`, `session` or `platform` as source. Use an allocated per-change limit only. A manual value wins. Without either, set `quotas.R2.tokens` before activation.
2. Confirm `quotas` and `r2_source` on the card. Finish active changes before installing a new table. Recheck and reactivate. Retries, restarts and session changes never refill the budget. Switching levels keeps the stricter limit on each axis. The installation rehearsal uses a separate R2 budget. Synthetic measurements do not establish platform enforcement.
3. Every metered `run` carries `execution_id`, `request_hash` and `budget`. Limit the process group by monotonic time rounded up to milliseconds. Human wait time is free. For roles, `budget.tokens` is the remaining allowance or null for uncapped use. Reserve input bounds and cap generation atomically across concurrent calls and retries. Refuse requests without a guaranteed bound. Respect tighter platform limits. For checks, zero forbids model access for the command and its children.
4. Both `run` and `observe` return the same ID, hash, outcome and `usage` with nonnegative integer `time_ms`, `input_tokens` and `output_tokens`, including on failure. Count cached input once. An aborted check with no usable outcome sets `aborted=true`. For a check the hash covers `execution_id`, `command`, `inputs_hash`, `code_hash`, `profile` and `budget`. The role request includes the budget.

Read `status.quota` for `level`, `limit`, `spent`, `reserved`, `available`, `pending_id` and `exhausted`. At `quota exhausted` no new execution may start. Acceptance of a complete result is still possible. Unknown usage holds the reservation. Use `verify` to reconcile without repeating the attempt. For embedded checks `next` can do the same. An overrun or conflicting measurements block acceptance.

## Installed protection boundary

### Process execution

The installer binds the OS enforcement adapter and model wrappers to the kit's protocol. The adapter accepts protocol-1 JSON with `operation=run`, the command, role input, `root`, exact `write_files`, `output_dir`, `protected_paths`, `read_denied_paths`, `read_exception_files` and `network=false`. It starts a child process under these restrictions and returns the observed `exit_code`, `stdout` and `stderr`. The working directory is root and the runner receives JSON on stdin. Permit writes only to the output directory and named files. Block other writes, network access and access to secrets. Deny reads from audit and decision-source directories. Allow the role's own output directory and the exact executables in `read_exception_files`. The installer also blocks access to its environment's secret stores. Restrictions apply to child processes. Check commands receive `output_dir` as `AEF_OUTPUT_DIR`. Builds must write temporary results there.

### Recovering an outcome without a retry

The observer records execution outcomes outside the role's write scope. `observe` takes `execution_id` and `request_hash` and returns both with the original `exit_code`, `stdout` and `stderr`, without rerunning the command. An unknown outcome has `exit_code=null`. The request hash is SHA-256 over the role request's JSON with sorted keys, UTF-8 without ASCII escaping and compact separators (comma and colon, no spaces). Installation verifies exact recovery.

### Source of owner decisions

The decision-source adapter supports `resolve-decision` and, when the exception policy is nonempty, `resolve-debt`. A protected local journal can use `workflow_adapters.py --journal-source`. Its reference takes the form `/absolute/journal.jsonl#record-id@sha256-of-original-line`. A trusted user-input channel writes the journal. Neither the agent nor its descendants may write it. A decision record contains `record_id`, `transport_id`, `author_id`, `role=user`, `provenance=user`, the exact `text`, explicit `decision=approve` and the `card` from the current state. A message containing the card alone cannot authorize the action. The adapter checks identity against `authorities`. A debt record has `kind=debt`, `owner_id`, `status=open` and the original `text`.

### Verifying isolation

Installation must demonstrate that forbidden writes, reads of a test secret and network access fail, including from a child process. It also checks that a control environment variable is absent. An adapter's claim or a comparison after execution is insufficient. Synthetic kit tests do not set verified or active in the installed project.

## Project bindings

`profiles` contains product, harness and research. Set a disabled profile to `{"enabled": false}`. An enabled profile defines `prepare` and `build` commands, `checks` with `requirement_ids` and `argv`, `write_roots`, `research_roots`, and `gates` for NFR, conformance and security. An empty prepare or build requires `no_build_reason`. A disabled gate requires `reason`. The reviewer is always enabled. Research writes only in disjoint research directories. The harness profile modifies a candidate harness under a separately frozen controller. See `workflow_adapters.validate_config` for types and errors.

Required top-level keys are `schema_version=1`, `sandbox`, `decision_source`, `authorities`, `profiles`, `model_identity`, `quotas` and `exceptions`. Adapters specify `protocol=1`, `argv` and `executable_sha256`. The decision source also declares `transport_id` and `roots`. Authorities map `owner_id` to `author_id`, `transport_id` and allowed `actions`. The default exceptions policy is empty. Unknown keys, types or versions block startup. Keep secrets out of wrapper and adapter arguments recorded in the audit.

### What belongs in the MR

Include the task, code, criteria, delta and final explanation in the MR. Stage packets, raw logs, admission and decision records stay in the protected journal. Preserve links to the durable audit at acceptance instead of copying these records into new documents.

`role_launches` counts role starts. Provider calls and tokens are unknown unless the runner reports a measurement.

### Exceptions

If policy allows a particular risk, `record-decision <change> --exception-action archive` displays an exception card. Repeating with `--source <reference>` checks the original human decision, conditions and open debt. The technical result remains negative. Independent review, full admission and eventual acceptance still apply. For merge and release the command admits only the exact action. The delivery system carries it out.

## Model checks

During installation verification and before execution, the controller compares models using the [binding table](../../GETTING-STARTED.en.md#check-model-independence). This applies to the protected `product`, `harness` and `research` profiles. The legacy event chain compares only names.

In `model_identity`, set the boolean `different_families` and the `bindings` table. Each key is an exact `MODEL_<role>` name without leading or trailing whitespace. Give it an `id` and a `family`, both matching `[a-z0-9][a-z0-9._-]*`. Aliases of a model share both values. The installer is responsible for accurate mappings and gives the adapter access to the same source.

The `producer` model must differ from those assigned to `critic`, `reviewer`, `docwriter`, `explainer` and any enabled `nfr`, `conformance` and `security` gates. With `different_families=true`, the producer and reviewer must also use different families across all profiles in the installation.

### Observations

The role returns the assigned name in `provenance.model`. The trusted adapter can include `model_observation` outside `stdout` in its `run` or `observe` response.

- `{"status":"observed","id":"b-1"}` confirms one assigned model for all calls contributing to the result, including retries. At least one such call is required.
- `{"status":"declared"}` or an omitted field means only the assignment is known. This applies when some calls lack data or administrative calls cannot be distinguished. Silent substitution can go undetected.
- `{"status":"conflict"}` is required if the model changed, differs from the assignment or a reported identifier cannot be mapped to the assignment. Even partial evidence is sufficient to reject that result. The controller also treats malformed observations as conflicts.

Before acceptance, `status` shows the names, IDs, families and evidence levels for the latest approved pair in `model_pair`. An overall `observed` requires both models to be confirmed. Work may proceed with `declared`. Older entries without a level establish only the assignment.

### Upgrades and conflicts

When upgrading between sessions, add the section to `WORKFLOW_CONFIG`. Without it, the journal and `doctor` guidance remain available. After changing bindings or the flag, verify the installation again and activate the profile. Retry approval cannot clear a conflict. Resolve the cause. If bindings or the contract changed, call `next` with target files. Critique and architecture approval restart within the remaining budget. If there is no reason to change inputs, stop the task.

## Tools and templates

The project team supplies the domain, stack, commands and model assignments. Fill the `{{…}}` placeholders using [PROJECT.md](../../PROJECT.en.md) (class K1). Keep role, procedure and file names unchanged when translating instructions. The harness uses them as identifiers.

| Location | Purpose |
|---|---|
| `.aef/roles/` and `.aef/skills/` | Instructions for 12 roles and three shared procedures, `verify`, `milestone-status` and `adr-write` |
| `.aef/policies/` | `chain.env` sets model names, wrappers and paths. `CALIBRATION.md` explains the settings and thresholds. `HANDOFF.md` defines the stage packet. |
| `adapters/claude/` | Optional adapter for legacy events. Protected runs use the shared controller. |
| `openspec/schemas/aef/` | Schema, metadata and change templates. Installation and supporting forms are in `templates/support/`. |
| `examples/usage-billing/` | `native.py` runs the training charge. `run.sh` reproduces the Appendix I example (SDD 0031) with the actual router, tests and validators. It simulates role packets and decisions. |

### Programs in `.aef/checks/`

| File | Purpose |
|---|---|
| `aef.py`, `route.py` | Protected controller and routing based on transition conditions |
| `openspec.py` | Validate capability specifications and apply deltas while retaining requirement IDs |
| `trace.py` | Check sources, component maps, upward and downward links, `Test:` pointers and orphan tests |
| `fingerprint.py` | Bind evidence to a worktree revision |
| `critic_dispute.py` | Open a dispute about a critic’s question, record an owner decision or list attempts |
| `check-placeholders.py` | Detect unfilled installation slots |
| `kb-readonly.py` | Update and check the knowledge clone, prevent writes |
| `kb-task.py` | Create a separate checkout for a knowledge task and check the permitted changes |
| `intent-flags.py` | Record one drift flag per line of `trace.py intent` output, writing only to the task directory |

## Glossary

The kit and book use the following terms. See also Appendix D.

| Russian | English |
|---|---|
| оснастка | harness |
| шлюз | gate |
| маршрутизатор | router |
| навык | skill |
| агент-автор / агент-рецензент | producer / reviewer |
| агент знания | Knowledge |
| садовник | Knowledge Gardener |
| пакет передачи | handoff |
| свидетельство | evidence |
| целевой набор | Target files |
| спецификация-факт | capability spec |
| задача сопровождения | maintenance task |
| прокси моделей | gateway |
| запрет по умолчанию | default-deny |
| рабочая копия | worktree |
| слияние | merge |
| пробный режим | dry-run |
| доработка | feature |
| возможность (раздел спецификаций-фактов, `<capability>` в путях) | capability |
| описание задним числом | backfill |
| опорный документ | reference document |
| безголовый процесс, безголовая сессия | headless |
| критерий «сделано» | contract of done |
| сначала спецификация | spec-first |
| разбор требования | requirement breakdown |
| составное намерение | composite intent |
| продукт с историей | brownfield |
| компромисс | trade-off |
| сдерживание входного потока | back-pressure |
| соответствие (агент-специалист) | conformance |
| заголовок агента | frontmatter |
| контрольная точка | checkpoint |
| замер производительности | benchmark |
| срочное исправление | hotfix |
| агент-специалист по НФТ, НФТ-шлюз (в книге — «агент производительности», Том IV, гл. 5) | specialist-nfr, nfr-gate |
