# Event chain handoff contract

[Русский](../../../.aef/policies/HANDOFF.md) · **English** · [Calibration](CALIBRATION.md) · [Chain environment](chain-env.md)

The task specifies the mode. Both modes use the same roles and result fields. The wrapper fills in the technical fields using the request and local tools. For protocol 1 use only the native section for delivery. For legacy events use the file locations below. In role instructions `<output_dir>` means the directory assigned to this execution, or the handoff directory of the current task in event mode. A reference to the SDD in a role means the logical contract in the request when using protocol 1.

## Native aef profile

In the native profile the pinned `aef.py` launches stages. Disable project `Stop` and `SubagentStop` hooks before opening a session. The stage/status table below still describes what each transition means. One OpenSpec change directory constitutes the logical SDD. The proposal contains the full INT or a pinned link to it. Keep one SDD and let the controller produce the admission records.

A role wrapper reads protocol version 1 JSON from standard input. The request specifies the role, model, `execution_id`, fresh context, contract, sources, `target_files`, `output_dir`, limits, and the router prompt. The wrapper returns one package in the earlier format on standard output. Use the request values for `spec` and `sdd_ref`. Evidence and `artifact` point to the wrapper’s own files in `output_dir`. After edits and checks, `fingerprint_command` returns `evidence_tree`. Checking roles have an empty `target_files` list. The explainer returns a Markdown explanation in `artifact`, which the controller publishes as `acceptance.md`. The docwriter verifies the prepared delta and preserves the reviewed criteria. A discrepancy requires fresh admission under the amended contract.

The wrapper emits a single JSON object on stdout. It lists the actual output files in `evidence`. The model need not reformat its answer or list controller receipts. A renamed copy of the response cannot prove a check ran. Every link must work even if the controller has its own log.

When the role finishes, the executor revokes write access to `output_dir` for the role and its descendants and retains the directory for recovery. The controller saves the response and artifact bytes, verifies required checks and commits the transition in a `package-consumed` event. After an interruption, `next` finishes only pending writes. An unknown outcome prevents a retry.

This transport supersedes the standalone SDD paths and manual handoff writes in the earlier role instructions. All content, independence, verification, and stop requirements still apply. The controller writes state and verified decisions. Models may never invent them.

## Output locations for legacy events

`<HANDOFF_DIR>`, `<SPEC_DIR>`, `<REVIEWS_DIR>`, and `<TEST_DIR>` below denote the configured project directories. The working contract uses double-braced project slots.

```text
<HANDOFF_DIR>/<spec>/<stage>.json     e.g. <HANDOFF_DIR>/12/producer.json
<HANDOFF_DIR>/<spec>/logs/*.log       output from the runs referenced in evidence
<HANDOFF_DIR>/<spec>/chain.log        router log written by the harness
```

The stage filenames listed for the chain are `critic`, `producer`, `reviewer`, `nfr`, `conformance`, `security`, `docwriter`, `explainer`, and `orchestrator`. The separate pre-chain `breakdown` stage appears in the transition table. The handoff directory is ephemeral and belongs in `.gitignore`.

## Package format

```json
{
  "spec": "12",
  "sdd_ref": "<SPEC_DIR>/12-<slug>.md",
  "stage": "producer",
  "status": "produced",
  "iteration": 1,
  "artifact": "git diff --stat; <files>",
  "evidence": [
    "<HANDOFF_DIR>/12/logs/verify.log",
    "<HANDOFF_DIR>/12/logs/bench-<path>.log"
  ],
  "evidence_summary": "verify: N/N passed; bench: <metric> before → after",
  "evidence_tree": "tree:<hash from .aef/checks/fingerprint.py>",
  "target_files": ["<file>", "<file>", "<TEST_DIR>/<file>"],
  "provenance": { "model": "<model-id>", "role": "Producer", "autonomy": "R2" }
}
```

The router prompts set the identifiers in `stage` and `provenance.role` (for example, `Producer`, `Reviewer`, `Specialist`). Readers use these IDs to interpret the log. The working agent instructions and kit README give Russian role names. For the `role` field of a `CONSULT` event, use the Russian role name from the table in Volume II §1.2, or `NONE` if no row matches.

The required core consists of `spec`, `status`, `artifact`, `evidence`, and `provenance`. A package missing any core field is **not ready**. The router leaves it pending without launching a stage or triggering a blocking gate. This boundary checks only the package format. Blocking gates apply only at irreversible decision points (Standard 21).

Every stage that runs checks must supply `evidence_tree` (Standard 15). This includes `producer`, `reviewer`, `nfr`, `conformance`, `security`, and `docwriter`. Each stage fingerprints the worktree with `.aef/checks/fingerprint.py` before running any checks and again after its last run. If the fingerprints match, it puts the second one in the package. The router recomputes the fingerprint. A missing field yields `BAD-EVIDENCE-TREE`, a different tree yields `STALE-EVIDENCE`, and a failed fingerprint calculation yields `FINGERPRINT-FAILED`. Matching values establish that the covered state at sampling matches the state at routing. Linking a log to that state also requires stable inputs throughout the check. Each checking stage confirms execution and input stability through its own independent rerun. The router cannot establish either fact. The header of `fingerprint.py` describes coverage and exclusions, including ignored files and submodules.

Stage-specific fields have the following rules.

- The critic supplies `dispute_decisions` when there are open challenges (Volume IV §5.3). Include one decision per open attempt, with fields `attempt`, `decision` (one of `answered`, `gap`, `unresolved`), and `rationale`.
- The docwriter must provide `product_delta`, a path to a product delta or `null` (Volume IV §10.6).
- Only `critic` and `breakdown` may supply `questions`. The singular `question` is allowed only with `status: paused`. Only `critic` may supply `verdict`.
- A `breakdown` question includes `addressee` (a role from Volume II §1.2) and `blocking` (whether it blocks work or asks for clarification). Supply all five fields, `id`, `question`, `options`, `addressee`, and `blocking`. Any omission stops the chain with `BAD-QUESTIONS`. Neither the rank nor the addressee may be inferred by default.

### Evidence from real runs (Standard 15)

`evidence` is an array of paths to files containing output from actual runs. Each path must exist and identify a nonempty file. An absent file is fabricated verification and stops the chain with `FABRICATED`. A non-string element stops it with `BAD-EVIDENCE … element=<type>`.

The optional `evidence_summary` helps a person read the package. It carries no evidentiary weight and cannot support a verdict.

### Target files (Standard 18)

Declare the session’s `target_files` before the stage starts. The router compares the worktree with this set. Any out-of-scope write stops the chain with `SCOPE-VIOLATION`. Product knowledge (`PRODUCT_KB_PATH`) is always read-only and may never appear in `target_files`. Changes or unpushed commits in that clone also stop the chain (`KB-WRITE`).

The producer’s work remains uncommitted until the human decision point, so its target set becomes the baseline for all later stages (Volume IV §5.2). Read-only stages (`critic`, `reviewer`, `nfr`, `conformance`, and `security`) may add nothing. Later stages that can write (`docwriter`, `explainer`) are checked against their own scope on top of that baseline. Chain artifacts in the handoff and review directories are excluded from the comparison.

The docwriter’s delta also remains uncommitted until the human decision point. When the router accepts the `docwriter` package, it records its target set and a snapshot of those files in `knowledge.accepted.json` and writes `KNOWLEDGE-ACCEPTED` with the record hash. Only the explainer inherits that set, and only in the recorded state. A modified file yields `KNOWLEDGE-CHANGED`. An altered record yields `KNOWLEDGE-RECORD-CHANGED`. A docwriter package the router has never accepted cannot extend anyone’s scope. The orchestrator decides whether to expand scope mid-task and records the decision with the SDD revision in `chain.log`.

## Stage and status transitions

| Stage or checkpoint | Status | Router action |
|---|---|---|
| critic | `criticized` | An open challenge without a decision in `dispute_decisions` stops the chain (`BAD-DISPUTE`). An `unresolved` decision stops for the Owner (`DISPUTE-UNRESOLVED`). The router appends the decisions to the records (`DISPUTE`). For `verdict: clean` or admissible `partial`, it records the critique input in `critic.input.json` (`CRITIC-INPUT`) and dispatches the producer. Otherwise it stops. The orchestrator edits the SDD sections named by `answer_goes_to`. A `contract:` question yields `CRITIC-CONTRACT` and the answer goes into the contract through architecture approval. |
| producer | `produced` | Dispatch the reviewer (`cross-model-review`). |
| Any | `rejected` | If `iteration < CHAIN_MAX_ITER`, send back to the producer for rework at `iteration + 1`. Otherwise escalate. |
| Before producer dispatch and on `explained` | — | Compare the recorded critique input with the current input. A match gives `INPUT ok`. A change stops work with `INPUT-CHANGED what=<sdd\|intent\|contract:<path>>` and requires another critique round. Unreadable input yields `INPUT-UNREADABLE`. An absent or unparseable record yields `NO-CRITIC-INPUT`. |
| reviewer | `approved` | Dispatch the first gate in `SPECIALIST_GATES`. If the list is empty, dispatch the knowledge agent, or stop with `PARTIAL-COMPLETE` for partial admission. |
| nfr / conformance / security | `approved` | Dispatch the next gate. After the last one, dispatch the knowledge agent, or stop with `PARTIAL-COMPLETE` for partial admission. |
| Any | `paused` | Stop at a `Stop-conditions` condition, present the question to the Owner, and name a role to consult. The work can resume. |
| docwriter | `documented` | If `product_delta` is neither `null` nor a nonempty string, stop with `BAD-PRODUCT-DELTA`. If the path fails to identify a nonempty regular file, stop with `FABRICATED`. Otherwise dispatch the explainer with the delta and gate reports as input. |
| explainer | `explained` | Stop at the human decision point (R1). Read the explanation, then run `openspec.py archive`, use `milestone-status`, and commit. A product delta from the knowledge stage triggers a reminder to open a knowledge task (`KNOWLEDGE-TASK-NEEDED`). If its package or field is missing, emit `PRODUCT-DELTA-UNKNOWN`. |
| breakdown | `drafted` | Stop and present the draft to a person. Print questions in rank order. Dispatch nothing. This stage precedes the chain, which starts with the critic once there is a signed SDD. Deny `drafted` from any other stage by default. |
| Any | `escalated` | Stop for a human decision. |
| Other | Other | Default-deny. Stop. |

`iteration` counts producer–reviewer rounds. Checking stages copy it from the incoming package. The producer increments it on rework.

The critic has a separate limit, `CHAIN_MAX_CRITIC_ROUNDS`, set from `CALIB_CRITIC_ROUNDS`. If it is unset, the starting limit is 5. This leaves `CHAIN_MAX_ITER` unchanged. The router records the round number and package hash in a `CRITIC-ROUND` event in the task’s `chain.log`. A new package advances the number by at least one. The critic’s `iteration` may raise the number but cannot lower it. Replaying identical content does not count as another round. Process restarts and challenges do not reset the count. On upgrade, previously recorded critic round numbers in `SEEN` provide a lower bound. Corrupt counter records prevent continuation.

New `SEEN` records for the critic retain `critic_digest`. If a crash occurs before `CRITIC-ROUND`, replaying the same bytes preserves the number. A different package gets the next number. Events from other stages are excluded. Corrupt numbers or hashes, different numbers for the same package, or non-increasing numbers for different packages all prevent continuation. A complete `CRITIC-ROUND` suffices for recovery without `SEEN`. An exact duplicate is allowed. Calendar validation and a full audit of links between events fall outside this check. Challenges use the saved round number, including in `resolution.critic_iteration`. The queue excludes the operational record `critic.input.json` so a retry after a crash continues processing the critic’s package.

A clean result on the final allowed round proceeds through the normal checks. Remaining questions, including a contradictory `clean` verdict with questions, cause `CRITIC-LIMIT` and escalation to the Owner on that round. Beyond the limit, no verdict can dispatch the producer. Continuation requires a human decision on further work. Lowering `iteration` or deleting history cannot authorize it. The router enforces this limit when processing results. It cannot prevent someone from manually launching an external model.

### Rejection, pause, and failure

- `rejected` means the work has a defect and requires rework.
- `paused` means a stage encountered ambiguity covered by `Stop-conditions`. The work so far is valid and can resume from the same point.
- Agent or infrastructure failure produces `INFRA-FAIL` in the log. Resume from the saved worktree.

### Consultation on paused or escalated work

The SDD’s `Owner` makes the decision (Standard 2). The router reads `Owner` from `sdd_ref` and prints the role the Owner should consult from the closed table in Volume II §1.2. The key combines stage and artifact type. The consultation leaves decision authority with the Owner and produces a `CONSULT` event in `chain.log`. [Local consultation mapping](CALIBRATION.md#consultation-on-paused-or-escalated-work)

## Stage inputs (Standard 13, context independence)

Checking stages (`reviewer`, `nfr`, `conformance`, `security`) receive only `sdd_ref`, the diff against the main branch, the paths in `evidence` so they can rerun the checks, and `target_files`. The router withholds the producer’s description in `artifact` and its `evidence_summary`.

The explainer receives the delta, gate reports, ADRs, and log first. These artifacts have already been produced and checked. It then receives the diff to cite code locations. The router withholds the producer’s reasoning so that the explanation describes the observed result (Law 6). The explainer’s `evidence` substantiates claims in the explanation. Other stages establish correctness. The explainer issues no verdict (Standard 4).

## Router log and agent claims (Standard 20)

The harness writes `chain.log` with time, stage, status, model, check results, launch command, and completion of the launched stage (`EXIT` with exit code and whether a package exists, plus `INFRA-FAIL` for a nonzero exit). Each agent’s `*.json` package contains its own claims. Where they disagree, the log takes precedence and the router records `MISMATCH`.

Human entries (`HUMAN-DECISION`, `RESUME`, `HUMAN-GATE`) record decisions only a person can make. A handwritten record of an event the harness could observe itself, such as an exit code, missing package, or a 429 or 400 response, indicates a router defect and cannot serve as evidence. The harness reference for this kit revision explains the events.

### Critic questions and where to record answers

For a verdict other than `clean`, `critic.json` includes `questions[]` with `id`, `quote`, `question`, `options` (a closed set including `"other"`), and `answer_goes_to`. Return the answer to the specification so it survives the conversation (Law 1). A nonempty `questions` with `verdict: clean` is inconsistent. The router treats it as `needs-work`. A `questions` value that is not an array of objects stops the chain with `BAD-QUESTIONS`, for any verdict.

### Harness record of the critique input

On `clean` or `partial`, the router writes `critic.input.json` in the task directory. Its fields are `package`, `sdd`, `sdd_snapshot` (from `fingerprint.py --paths`), `intent` (`null` or an object with `ref`, `path`, and `pinned`), `contracts` and `sources` (arrays of such objects), and `admission` (`null` for full admission or the object described below). The input comes from `trace.py input <SDD>`. It reads the intent from the literal SDD field `Намерение:` (“Intent”), the individual requirement sources, and contracts from references of the form `product-kb:contracts/<file>@<commit>`. The `pinned` value is the file’s Git object at the referenced commit. Before each producer launch and on `explained`, the router compares the recorded SDD snapshot, references, and pinned objects with the current state, including files at the knowledge clone’s `HEAD`. Preserve this harness observation without manual edits.

For a source, `ref` contains the full `repo:<path>@<commit>#<fragment>` or `product-kb:<ID or path>@<commit>#<fragment>` reference. Different fragments produce separate records. Each distinct reference gets one record. Records appear in the order in which the references first occur. The `path` is the resolved document path and `pinned` identifies its Git blob. `trace.py input` also returns `head`, which is recomputed on comparison and omitted from the record. Read `repo` sources in the component repository and `product-kb` sources in `PRODUCT_KB_PATH`. An old record missing `sources` or `admission` requires a new critique round.

## Limited admission

Resolve known questions before undertaking dependent work. The orchestrator can identify an independent subset in the same SDD’s `Stop-conditions`. Include the question, the rationale for independence, and one block such as the following.

```aef-admission
{"allowed":["REQ-1"],"blocked":{"Q1":["REQ-2"]},"stop_when":"Implementing REQ-1 requires a decision on Q1"}
```

`allowed` and the union of `blocked` must partition all IDs in `Acceptance Criteria` exactly. Both parts must be nonempty and disjoint. An ID can depend on more than one question. The critic’s questions must match the keys in `blocked` exactly. Always stop when work on an allowed ID requires a decision on at least one blocked question. The text in `stop_when` may clarify this condition but cannot narrow it.

Before critique, the orchestrator writes the declaration into the task directory’s existing `orchestrator.json`.

```json
{"spec":"01","sdd_ref":"docs/spec/01-demo.md","admission":{"target_files":["src/a.py","tests/test_a.py"]}}
```

This declaration is stage input. It does not mark a stage complete. The critic preserves the declaration, checks whether `allowed` is sufficient, whether it is independent of `blocked`, and whether the target set fits. It returns `verdict: partial`, questions, and `admission: {"scope_sha256":"<SHA-256 of the bytes of orchestrator.json>"}`. Take the target set solely from the declaration. The critic’s top-level `target_files` is empty. The declaration must stay unchanged until partial work finishes.

The target set may contain only unique relative paths to files inside the component. Exclude directories, globs, paths that escape through `..` or a symlink, operational directories, the SDD, and its local sources. A file shared by several requirements cannot establish their independence. Verify independence by reviewing the requirements and the diff.

For partial admission, the input record’s `admission` contains `allowed`, `blocked`, `stop_when`, `target_files`, and `scope_sha256`. A changed input or declaration prevents continuation. The producer and checking stages send `requirement_ids` exactly equal to `allowed`. The producer must stay within the declared target files. The reviewer independently verifies the allowed behavior and checks that no blocked behavior was implemented, including within shared files. Specialists check the same scope.

| Result | Transition |
|---|---|
| `clean` without questions or an admission block | Normal cycle for the entire SDD. |
| `partial` with a verified boundary | Producer, reviewer, and mandatory specialists work within `allowed`. |
| All checks for the partial work pass | Stop with `PARTIAL-COMPLETE` before docwriter and explainer. |
| Direct `documented` or `explained` under partial admission | `PARTIAL-NOT-ACCEPTED`. Full acceptance is blocked. |
| A `Stop-conditions` condition is met | `paused`, followed by an Owner decision. |
| Question resolved and SDD updated | Obtain a new `clean` verdict on the entire SDD, then run the normal cycle. |

The round limit still applies. An admissible `partial` on the final round can proceed. Any result beyond that round is blocked. After full `clean`, the declaration no longer participates in admission and the file may serve as an orchestrator package again. Rejection codes include `BAD-ADMISSION`, `ADMISSION-SCOPE`, `INPUT-CHANGED`, and `NO-CRITIC-INPUT`.

The router detects out-of-scope changes after the stage. The installation must mechanically restrict writes before execution and protect the task definition, declaration, and admission record. A sandbox is still required. Archiving follows a human decision and separately checks for fresh, full admission. Removing the admission block from the SDD alone cannot authorize archive. [Rules for task_ref and archive](../forms/openspec-README.md)

The router enforces the same field types when reading other packages for the task. This covers `target_files` from `producer.json` during scope verification, `product_delta` from `docwriter.json` during explanation, and `critic_iteration` from `disputes/<attempt>.json` during a challenge. A type mismatch stops the chain with `BAD-SOURCE pkg=<package> field=<field>`.

## Starting the chain

1. The orchestrator or a person runs `spec-critic` on the SDD, producing `critic.json`.
2. On `clean`, the router launches the producer, which writes `producer.json` and run logs.
3. The hook invokes `route.py`, followed by the reviewer, specialist gates, knowledge agent, and explainer. On `explained`, the chain stops at the R1 human decision point.
4. `rejected` sends the task back to the producer, up to `CHAIN_MAX_ITER` rounds.

Only the optional event adapter uses `CHAIN_EXEC=1`. It defaults to a dry run. Safeguards include `*.routed` and `*.notready` markers, `CHAIN_MAX_ITER`, the **per-task** `CHAIN_MAX_DISPATCH` ceiling, evidence and target-set checks, and stops on `explained`, `paused`, and `escalated`. Each marker records the hash of the processed package’s contents. Renaming the package does not reprocess it. New content under an existing filename is processed.
