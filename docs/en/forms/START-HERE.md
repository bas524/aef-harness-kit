# START HERE — {{PROJECT_NAME}}

Open `PROJECT.md` for project commands, then choose a role in `.aef/roles/`. Shared procedures are in `.aef/skills/` and the protocol is in `.aef/policies/HANDOFF.md`.

[Russian source](../../../openspec/schemas/aef/templates/support/START-HERE.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

This is the entry point for a new agent session with no previous context. Under Law 1, the agent can use only what has been recorded. See `PROJECT.md` for architecture and `{{TASKS_DIR}}/PLAN.md` for the plan. This file records the current state. It changes more often than `PROJECT.md`, and the gardener updates it at every task closure.

## Understand the project

In the installed project, start with the [project settings](../../../PROJECT.en.md) (`PROJECT.md` in the installed component). Once filled in, they identify the behavior reference, source documents and the location of the component map. Add links to the sources below. Link to shared definitions once and show the plan, code and acceptance for each affected feature.

- **Boundaries and purpose.** Who uses the feature, what problem does it solve and where does another component take over? Link to the product description and interface contract.
- **Terms and states.** Where are the domain terms defined? Which event changes a state that matters for acceptance, and how can you observe the outcome? Link to the definition and scenario.
- **Plan.** Link to the INT and SDD requirement. Identify the part of the feature covered by this change.
- **Code.** If the change has yet to reach the main branch, say so. For a merged change, link to the implementation at a specific revision on the main branch and to the scenario referenced by `Test:`.
- **Acceptance.** Link to the Owner decision, its revision and the accepted behavior in the current specification. If the decision is pending, say so beside the task link.

One document can answer several questions.

## Current verified commands

```sh
{{BUILD_CMD}}
{{TEST_CMD}}
{{TEST_FILTER_CMD}} <identifier>
{{BUILD_RELEASE_CMD}}
{{BENCH_CMD}}
```

If a command in `PROJECT.md` differs, use the command here and open a maintenance task for `PROJECT.md`.

## Current state

- List completed tasks with links to their reports in `{{REVIEWS_DIR}}/`.
- See `{{TASKS_DIR}}/CONTINUE-HERE.md` for the next step.

## AEF harness

The controller reads model and wrapper bindings from `.aef/policies/chain.env`. See `.aef/policies/CALIBRATION.md` for thresholds and the rationale for model selection. The handoff contract is in `.aef/policies/HANDOFF.md`.

The intent critic hands off to the author, then a reviewer using a different model and clean context, then specialist gates, then the knowledge writer who documents a delta to the current-behavior specification. The human boundary covers `archive`, status and commit.

Under Standards 15, 18 and 20:

1. `evidence` is an array of run-log paths. The router checks that the files exist.
2. The reviewer reruns the checks independently and receives none of the author's analysis.
3. The declared `target_files` limit writes. Editing outside the set stops the chain.

`status: paused` records a resumable stop under `Stop-conditions`. The SDD's `Owner` retains the decision. The router prints a consultation hint. Autonomy defaults to R2. `{{R1_ACTIONS}}` are R1. The blocking gate applies only at merge.

## Event-driven chain

With the optional Claude adapter, each stage writes `{{HANDOFF_DIR}}/<spec>/<stage>.json`. On `Stop` or `SubagentStop` the client starts `adapters/claude/hook.py`, which calls the router in `.aef/checks/route.py`. The default is dry run (`CHAIN_EXEC=0`). The harness writes `chain.log` as evidence. The agent writes the `*.json` packet as a claim. If they disagree, follow the log.

The router cannot detect a stage that exits without a packet, for example after backgrounding itself, hitting a quota or losing its stream. Look for recent changes in `git status` with no new `*.json` under `{{HANDOFF_DIR}}/<spec>/`.

## Lessons

Record what cost the most on previous tasks. Use one line per lesson with a link to evidence. Promote a lesson that recurs twice to an ADR or project invariant in `PROJECT.md`.

## Debt

Open maintenance tasks in `{{TASKS_DIR}}/` using `openspec/schemas/aef/templates/support/maintenance-task.md`. Keep only links to those tasks here.
