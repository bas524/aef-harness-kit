# 🧰 AEF Harness Kit

[Agentic Engineering Framework on Litres (in Russian)](https://www.litres.ru/book/aleksandr-bychuk-34313214/agentic-engineering-framework-75188784/)

[Русский](README.md) · **English**

A harness for developing software with AI agents using the *Agentic Engineering Framework* (AEF).

Your team describes a change in OpenSpec. One agent writes code and tests, and another checks the result. After acceptance, an engineer can trace a requirement to its test and code without reading the chat history.

[Worked example](GETTING-STARTED.en.md#try-the-workflow-with-a-storage-charge) · [Set up a component](GETTING-STARTED.en.md) · [Open the reference](docs/en/reference.md)

## ⚙️ How it works

| Step | Who does what |
|---|---|
| Define the change | The owner describes the intended outcome and how to verify it. |
| Review the proposal | The critic looks for gaps and contradictions in the requirements. The owner approves the architecture. |
| Implement | The producer edits code and tests within the permitted set of files. |
| Verify | A reviewer using a different model runs the checks independently. |
| Accept | The owner reads the explanation of the change and decides whether to accept it. |
| Archive | The `archive` command moves the accepted requirements into the capability specification. |

## 🚀 Try a simple example

Suppose you’re adding a daily charge to a file storage service. Storing 1 GiB for an hour costs 20 cents. A customer who stores 3 GiB for one hour should be charged **60 cents**.

You need Bash, Git and Python 3.10 or later. Clone the public reader kit and run the example locally. The example does not require a model account.

```bash
git clone https://github.com/bas524/aef-harness-kit.git
cd aef-harness-kit
bash tests/native_example.sh --lang en
```

The script creates a sample project, opens a fresh clone, and runs the test linked from the accepted requirement. The test calls the billing function. A successful run prints `REQ-1: 3 × 20 = 60 cents`.

**Appendix I example.** A rate change during the day results in two charges.

- Check the calculation and trace the requirement to the code with `bash examples/usage-billing/run.sh --check`.
- Take the terminal tour with `python3 examples/usage-billing/demo.py --lang en`. Press Enter to continue or enter a file number to open it.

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

If your AI client reads `AGENTS.md` or `CLAUDE.md`, add a link to `START-HERE.md` in that file to avoid duplicating the project instructions.

## 📦 Connect your project

The kit is experimental. Start with [one component](GETTING-STARTED.en.md). To run agents, your project must provide client wrappers, an isolation adapter, a protected log and a trusted source of owner decisions.

1. Fill in [PROJECT.md](PROJECT.en.md) with your build and test commands.
2. Set `WORKFLOW_CONFIG` in [`chain.env`](docs/en/chain/chain-env.md) to the controller configuration path. The example uses `.aef/project.json`. Assign a model and wrapper to each of the eight roles the controller runs.
3. Verify the installation and activate the profile. Repeat verification and activation when you switch clients.

Already using the kit? Follow the [upgrade guide](GETTING-STARTED.en.md#upgrade-an-installed-copy).

## 🛡 What the harness checks

- **Admission.** Implementation requires an independent review of the requirements and the owner’s approval of the architecture.
- **Isolation.** The project adapter restricts writes and network access. During installation, the controller checks that child processes inherit these restrictions.
- **Recovery.** After an interruption, the controller checks the outcome against the log. It blocks retries when the outcome is unknown.

### How the controller checks models

The producer and reviewer must use different models. Aliases of a model count as one model. Enable `different_families` to require models from different families for these two roles.

| Status | Meaning |
|---|---|
| `observed` | The adapter confirmed which model did the work. |
| `declared` | Only the assigned model is known. Work can continue, but a substitution may go undetected. |
| `conflict` | The evidence contradicts the assignment or is invalid. The controller rejects the result. |

[Configuration example](GETTING-STARTED.en.md#check-model-independence) · [Checks and conflict resolution](docs/en/reference.md#model-checks)

## 📚 Documentation

| What do you want to do? | Start here |
|---|---|
| Configure a project | [Project settings](PROJECT.en.md) |
| Connect a new agent | [Connect a UI design agent](docs/en/add-agent.md) |
| Choose a role or find a template | [Instructions in English and Russian](docs/en/README.md) |
| Connect an isolation adapter | [Adapter contracts](docs/en/reference.md#installed-protection-boundary) |
| Diagnose a stopped task | [Reading the event log](docs/en/reference.md#reading-the-event-log) |
| Resume interrupted work | [Recovery](GETTING-STARTED.en.md#after-a-process-interruption) |

Kit contributors can run the full test suite with `bash tests/run_all.sh` in the GitLab source repository.

## 📄 License

Copyright 2026 Александр Бычук (Alexander Bychuk). The kit’s code, instructions and templates are licensed under the [Apache License 2.0](LICENSE).
