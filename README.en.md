# 🧰 AEF Harness Kit

[Русский](README.md) · **English**

Build software with the *Agentic Engineering Framework*. A team describes a change in OpenSpec, a producer implements it, and an independent reviewer checks the result. Once the owner accepts the change, the repository holds the code, its test and the accepted capability specification.

The protected controller uses protocol 1. Change the wrapper and its binding, then verify and activate the new installation. The optional Claude adapter only handles legacy events.

Copyright 2026 Александр Бычук (Alexander Bychuk). The kit’s code, instructions and templates are licensed under the [Apache License 2.0](LICENSE).

## 🚀 Try a simple example

Suppose you’re adding a daily charge to a file storage service. Storing 1 GiB for an hour costs 20 cents. A customer who stores 3 GiB for one hour should be charged **60 cents**.

You need Bash, Git and Python 3.10 or later. Clone the public reader kit and run the example locally. The example does not require a model account.

```bash
git clone https://github.com/bas524/aef-harness-kit.git
cd aef-harness-kit
bash tests/native_example.sh --lang en
```

The script creates a sample project, opens a fresh clone, and runs the test linked from the accepted requirement. The test calls the billing function. A successful run prints `REQ-1: 3 × 20 = 60 cents`.

| What do you want to do? | Start here |
|---|---|
| Set up a component | [Installation guide](GETTING-STARTED.en.md) |
| Configure checks, paths and roles | [Project settings](PROJECT.en.md) |
| Understand a role or fill in a form | [Instruction directory · RU / EN](docs/en/README.md) |
| Look up a standard or diagnose a stopped run | [Harness reference](docs/en/reference.md) |

📖 Run `bash examples/usage-billing/run.sh --check` for the worked example in Appendix I. It calculates two charges when the tariff changes and checks the path from the SDD to the accepted capability specification.

For a guided terminal tour, run `python3 examples/usage-billing/demo.py --lang en`. Press Enter to continue or enter a file number to inspect it.

## 🧭 Harness layout

Here are the key files in a component after installation and acceptance of the first change. Start with [START-HERE.md](docs/en/forms/START-HERE.md). The team uses it to link each feature to its description, code, tests and acceptance decisions.

```text
component/
├── START-HERE.md       Project map for engineers and agents
├── PROJECT.md          Architecture, build and test commands
├── .aef/               Component harness
│   ├── checks/         The aef.py controller, router and checks
│   ├── policies/       Handoff rules and settings in chain.env
│   ├── roles/          Duties of the critic, producer and other roles
│   ├── skills/         Shared procedures such as writing an ADR
│   └── project.json    Execution profiles, write scopes and checks
├── AGENTS.md           Instructions for AI clients (optional)
├── CLAUDE.md           Instructions for Claude Code (optional)
└── openspec/           Requirements and change history
    ├── schemas/aef/    Schema and document templates
    ├── changes/        Active changes and the archive
    └── specs/          Accepted specification with links to tests
```

In the [installation example](GETTING-STARTED.en.md), the controller reads its settings from `.aef/project.json`. Your team chooses the path and sets `WORKFLOW_CONFIG` in [`chain.env`](docs/en/chain/chain-env.md) to that path. In the same file, the team specifies a model and a wrapper for each of the eight roles the controller runs.

If your AI client reads `AGENTS.md` or `CLAUDE.md`, add a link to `START-HERE.md` in that file to avoid duplicating the project instructions.

### Installed protection boundary

The installer binds the OS enforcement adapter and model wrappers to the kit's protocol. The adapter accepts protocol-1 JSON with `operation=run`, the command, role input, `root`, exact `write_files`, `output_dir`, `protected_paths`, `read_denied_paths`, `read_exception_files` and `network=false`. It starts a child process under these restrictions and returns the observed `exit_code`, `stdout` and `stderr`. The working directory is root and the runner receives JSON on stdin. Permit writes only to the output directory and named files. Block other writes, network access and access to secrets. Deny reads from audit and decision-source directories. Allow the role's own output directory and the exact executables in `read_exception_files`. The installer also blocks access to its environment's secret stores. Restrictions apply to child processes. Check commands receive `output_dir` as `AEF_OUTPUT_DIR`. Builds must write temporary results there.

The observer records execution outcomes outside the role's write scope. `observe` takes `execution_id` and `request_hash` and returns both with the original `exit_code`, `stdout` and `stderr`, without rerunning the command. An unknown outcome has `exit_code=null`. The request hash is SHA-256 over the role request's JSON with sorted keys, UTF-8 without ASCII escaping and compact separators (comma and colon, no spaces). Installation verifies exact recovery.

The decision-source adapter supports `resolve-decision` and, when the exception policy is nonempty, `resolve-debt`. A protected local journal can use `workflow_adapters.py --journal-source`. Its reference takes the form `/absolute/journal.jsonl#record-id@sha256-of-original-line`. A trusted user-input channel writes the journal. Neither the agent nor its descendants may write it. A decision record contains `record_id`, `transport_id`, `author_id`, `role=user`, `provenance=user`, the exact `text`, explicit `decision=approve` and the `card` from the current state. A message containing the card alone cannot authorize the action. The adapter checks identity against `authorities`. A debt record has `kind=debt`, `owner_id`, `status=open` and the original `text`.

Installation must demonstrate that forbidden writes, reads of a test secret and network access fail, including from a child process. It also checks that a control environment variable is absent. An adapter's claim or a comparison after execution is insufficient. Synthetic kit tests do not set verified or active in the installed project.

### How the controller checks models

During installation verification and before execution, the controller compares models using the [binding table](GETTING-STARTED.en.md#check-model-independence). This applies to the protected `product`, `harness` and `research` profiles. The legacy event chain compares only names.

In `model_identity`, set the boolean `different_families` and the `bindings` table. Each key is an exact `MODEL_<role>` name without leading or trailing whitespace. Give it an `id` and a `family`, both matching `[a-z0-9][a-z0-9._-]*`. Aliases of a model share both values. The installer is responsible for accurate mappings and gives the adapter access to the same source.

The `producer` model must differ from those assigned to `critic`, `reviewer`, `docwriter`, `explainer` and any enabled `nfr`, `conformance` and `security` gates. With `different_families=true`, the producer and reviewer must also use different families across all profiles in the installation.

The role returns the assigned name in `provenance.model`. The trusted adapter can include `model_observation` outside `stdout` in its `run` or `observe` response.

- `{"status":"observed","id":"b-1"}` confirms one assigned model for all calls contributing to the result, including retries. At least one such call is required.
- `{"status":"declared"}` or an omitted field means only the assignment is known. This applies when some calls lack data or administrative calls cannot be distinguished. Silent substitution can go undetected.
- `{"status":"conflict"}` is required if the model changed, differs from the assignment or a reported identifier cannot be mapped to the assignment. Even partial evidence is sufficient to reject that result. The controller also treats malformed observations as conflicts.

Before acceptance, `status` shows the names, IDs, families and evidence levels for the latest approved pair in `model_pair`. An overall `observed` requires both models to be confirmed. Work may proceed with `declared`. Older entries without a level establish only the assignment.

When upgrading between sessions, add the section to `WORKFLOW_CONFIG`. Without it, the journal and `doctor` guidance remain available. After changing bindings or the flag, verify the installation again and activate the profile. Retry approval cannot clear a conflict. Resolve the cause. If bindings or the contract changed, call `next` with target files. Critique and architecture approval restart within the remaining budget. If there is no reason to change inputs, stop the task.
