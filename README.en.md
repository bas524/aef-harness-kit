# 🧰 AEF Harness Kit

[Русский](README.md) · **English**

Build software with the *Agentic Engineering Framework*. A team describes a change in OpenSpec, a producer implements it, and an independent reviewer checks the result. Once the owner accepts the change, the repository holds the code, its test and the accepted capability specification.

Copyright 2026 Александр Бычук (Alexander Bychuk). The kit’s code, instructions and templates are licensed under the [Apache License 2.0](LICENSE).

## 🚀 Try a simple example

Suppose you’re adding a daily charge to a file storage service. Storing 1 GiB for an hour costs 20 cents. A customer who stores 3 GiB for one hour should be charged **60 cents**.

You need Bash, Git and Python 3.10 or later. Clone the public reader kit and run the example locally. The example does not require a model account.

```bash
git clone https://github.com/bas524/aef-harness-kit.git
cd aef-harness-kit
bash tests/native_example.sh
```

The script creates a sample project and opens a fresh clone. It follows the link in the accepted requirement and runs the test. The test calls the billing function and checks that it returns 60. Look for `3 × 20 = 60` in the Russian output.

| What do you want to do? | Start here |
|---|---|
| Set up a component | [Installation guide](GETTING-STARTED.en.md) |
| Configure checks, paths and roles | [Project settings](PROJECT.en.md) |
| Understand a role or fill in a form | [Instruction directory · RU / EN](docs/en/README.md) |
| Look up a standard or diagnose a stopped run | [Harness reference](docs/en/reference.md) |

📖 Run `bash examples/usage-billing/run.sh --check` for the worked example in Appendix I. It calculates two charges when the tariff changes and checks the path from the SDD to the accepted capability specification.

For a guided terminal tour, run `python3 examples/usage-billing/demo.py --lang en`. Press Enter to continue or enter a file number to inspect it.

### Installed protection boundary

The installer binds the OS enforcement adapter and model wrappers to the kit's protocol. The adapter accepts protocol-1 JSON with `operation=run`, the command, role input, `root`, exact `write_files`, `output_dir`, `protected_paths`, `read_denied_paths`, `read_exception_files` and `network=false`. It starts a child process under these restrictions and returns the observed `exit_code`, `stdout` and `stderr`. The working directory is root and the runner receives JSON on stdin. Permit writes only to the output directory and named files. Block other writes, network access and access to secrets. Deny reads from audit and decision-source directories. Allow the role's own output directory and the exact executables in `read_exception_files`. The installer also blocks access to its environment's secret stores. Restrictions apply to child processes. Check commands receive `output_dir` as `AEF_OUTPUT_DIR`. Builds must write temporary results there.

The observer records execution outcomes outside the role's write scope. `observe` takes `execution_id` and `request_hash` and returns both with the original `exit_code`, `stdout` and `stderr`, without rerunning the command. An unknown outcome has `exit_code=null`. The request hash is SHA-256 over the role request's JSON with sorted keys, UTF-8 without ASCII escaping and compact separators (comma and colon, no spaces). Installation verifies exact recovery.

The decision-source adapter supports `resolve-decision` and, when the exception policy is nonempty, `resolve-debt`. A protected local journal can use `workflow_adapters.py --journal-source`. Its reference takes the form `/absolute/journal.jsonl#record-id@sha256-of-original-line`. A trusted user-input channel writes the journal. Neither the agent nor its descendants may write it. A decision record contains `record_id`, `transport_id`, `author_id`, `role=user`, `provenance=user`, the exact `text`, explicit `decision=approve` and the `card` from the current state. A message containing the card alone cannot authorize the action. The adapter checks identity against `authorities`. A debt record has `kind=debt`, `owner_id`, `status=open` and the original `text`.

Installation must demonstrate that forbidden writes, reads of a test secret and network access fail, including from a child process. It also checks that a control environment variable is absent. An adapter's claim or a comparison after execution is insufficient. Synthetic kit tests do not set verified or active in the installed project.
