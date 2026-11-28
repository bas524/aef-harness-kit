# START HERE — {{PROJECT_NAME}}

[Russian source](../../../openspec/schemas/aef/templates/support/START-HERE.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

This is the entry point for a new agent session with no previous context. Under Law 1, the agent can use only what has been recorded. See `CLAUDE.md` for architecture and `{{TASKS_DIR}}/PLAN.md` for the plan. This file records the current state. It changes more often than `CLAUDE.md`, and the gardener updates it at every task closure.

## Current verified commands

```sh
{{BUILD_CMD}}
{{TEST_CMD}}
{{TEST_FILTER_CMD}} <identifier>
{{BUILD_RELEASE_CMD}}
{{BENCH_CMD}}
```

If a command in `CLAUDE.md` differs, use the command here and open a maintenance task for `CLAUDE.md`.

## Current state

- List completed tasks with links to their reports in `{{REVIEWS_DIR}}/`.
- See `{{TASKS_DIR}}/CONTINUE-HERE.md` for the next step.

## AEF harness

The project uses agents, skills and an event-driven chain in `.claude/`. Model bindings and thresholds have one authoritative description, `.claude/chain/CALIBRATION.md`. The executable form is `chain.env`. The handoff contract is in `.claude/chain/HANDOFF.md`.

The intent critic hands off to the author, then a reviewer using a different model and clean context, then specialist gates, then the knowledge writer who documents a delta to the current-behavior specification. The human boundary covers `archive`, status and commit.

Under Standards 15, 18 and 20:

1. `evidence` is an array of run-log paths. The router checks that the files exist.
2. The reviewer reruns the checks independently and receives none of the author's analysis.
3. The declared `target_files` limit writes. Editing outside the set stops the chain.

`status: paused` records a resumable stop under `Stop-conditions`. The SDD's `Owner` retains the decision. The router prints a consultation hint. Autonomy defaults to R2. `{{R1_ACTIONS}}` are R1. The blocking gate applies only at merge.

## Event-driven chain

Each stage writes `{{HANDOFF_DIR}}/<spec>/<stage>.json`. The `Stop` or `SubagentStop` hook starts `.claude/chain/route.py`. The default is dry run (`CHAIN_EXEC=0`). The harness writes `chain.log` as evidence. The agent writes the `*.json` packet as a claim. If they disagree, follow the log.

The router cannot detect a stage that exits without a packet, for example after backgrounding itself, hitting a quota or losing its stream. Look for recent changes in `git status` with no new `*.json` under `{{HANDOFF_DIR}}/<spec>/`.

## Lessons

Record what cost the most on previous tasks. Use one line per lesson with a link to evidence. Promote a lesson that recurs twice to an ADR or project invariant in `PROJECT.md`.

## Debt

Open maintenance tasks in `{{TASKS_DIR}}/` using `openspec/schemas/aef/templates/support/maintenance-task.md`. Keep only links to those tasks here.
