# AEF harness reference

[Русский](../reference.md) · **English**

Use the reference from the revision installed in your project. It identifies the role responsible for each stage, explains why a run stopped and describes what each check establishes. For a first installation, see [Getting started](../../GETTING-STARTED.en.md).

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
