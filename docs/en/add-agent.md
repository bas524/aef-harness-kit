# How to connect a UI design agent

[Русский](../add-agent.md) · **English**

A customer sees a storage charge on a statement and wants to know how it was calculated. Ask a UI designer to describe the screen so the developer knows where to show the calculation and what to do when it is unavailable.

## 1. Define the role

In this example, the team keeps screen descriptions in a separate component. The designer fills the [producer](roles/producer.md) role there. This assignment applies to the entire component. The developer remains the producer in the application repository.

Add this brief to your AI client's settings for the designer. It supplements the standard producer instructions.

> You are a UI designer. Describe what the customer sees, which actions are available and how each action changes the screen. Use components from our design system. If a calculation rule is missing from the requirements, ask the owner. Leave the application code unchanged.

## 2. Specify the inputs and the deliverable

Prepare an [OpenSpec change](../../GETTING-STARTED.en.md) in `openspec/changes/statement-details/`. Explain the goal in `proposal.md`. Put the scenario and a test reference in `specs/statement/spec.md`. Give the designer access to three sources.

- The requirement says the charge must remain visible even when the breakdown is unavailable.
- The API description says the service returns usage, unit rate and total. The customer can retry a failed request.
- The design system provides an expandable row and an error message.

The designer delivers one file, `design/statement.md`. Here is an excerpt the developer can use.

| State of the Storage row | What the customer sees | Available action |
|---|---|---|
| Collapsed | The 60¢ charge and a “Show calculation” button | Request the breakdown |
| Loading | The charge with “Loading calculation” below it | Wait for a response. A second request is disabled |
| Loaded | The calculation “3 GiB·h × 20¢ per GiB·h = 60¢” below the charge | Hide the calculation |
| Error | “Could not load calculation” below the charge | Select “Retry” to return to the loading state |

## 3. Choose the model and tools

Give the designer read access to the sources, a Markdown editor and a command to check the document. Before switching models, evaluate the candidate on a familiar scenario. For example, does the designer keep the charge visible when the service fails to respond? Record the date, reason, previous and new assignments, outcome and log link in [CALIBRATION.md](chain/CALIBRATION.md). The owner decides whether to switch. Include the owner’s rationale for any incomplete evaluation.

Finish active sessions and back up the current settings and wrapper for rollback. Replace two entries in `.aef/policies/chain.env`.

```ini
MODEL_PRODUCER=ui-designer
WRAPPER_PRODUCER=bin/ui-designer
```

`bin/ui-designer` is an executable wrapper for your client under the component root. Your team supplies it according to the [handoff contract](chain/HANDOFF.md). It reads one protocol 1 request with `role=producer` from `stdin`, starts the client with a fresh context and returns one JSON package on `stdout`. Use `status=produced` on success. Save the report and evidence in `output_dir`.

`ui-designer` is the model name in this project. In the file specified by `WORKFLOW_CONFIG`, add this entry to `model_identity.bindings`. Keep the existing entries.

```json
{
  "ui-designer": {"id": "c-1", "family": "c"}
}
```

Substitute the actual model ID and family. The producer must use a different model from every other active role. With `different_families=true`, the producer and reviewer must also use different model families.

## 4. Connect the designer to the workflow

Create the `design/` directory under the component root. Set `profiles.product.write_roots` to `["design"]` in the configuration. Before running the task, add a check for all four table states to the profile's `checks`. For each affected profile, run `doctor`, obtain the owner's confirmation, run `verify --installation` and proceed to `activate` only after verification succeeds. See the [setup guide](../../GETTING-STARTED.en.md) for the full commands.

Start the task from the component root.

```bash
CHANGE=openspec/changes/statement-details
aef next "$CHANGE" --profile product --target-file design/statement.md
aef status "$CHANGE"
```

The first call sends the specification to the critic. Follow the instructions in `status`. Use `record-decision` and `resume` as described in the setup guide to record and apply the owner’s decision. After architecture approval, run `aef next "$CHANGE"` when the state is `ready`. The designer can edit only `design/statement.md`. When the controller reports `ready` again, run `aef next "$CHANGE"` to start independent review.

If the AI client fails, check `aef status "$CHANGE"`. For `rate-limited`, follow the instructions for resuming. For `conflict`, compare the [assigned and observed models](reference.md#model-checks). If the outcome is unknown, start with [recovery](../../GETTING-STARTED.en.md#after-a-process-interruption). To roll back, restore the previous wrapper and settings, then verify and reactivate the profile.

## 5. Check the design and hand it off to the developer

The automated check detects a missing Error row. The reviewer determines whether the customer can recover from a failed request. They trace the table from loading to error, then from retry to a successful response. The same 60¢ charge must stay visible throughout. If the table leaves the effect of “Retry” unclear, ask the designer to clarify it.

After `aef verify "$CHANGE"` and owner acceptance, complete the change as described in the setup guide. In the developer’s task, include the test scenario and a link to `design/statement.md` at the accepted commit. The link takes the developer to the exact version the reviewer checked.

---

## Optional extension for a separate design stage

If you want the controller to invoke the designer and then the developer on the same task, you will need to add a stage. A role file alone cannot enable this workflow.

- In the INT and SDD, specify when to involve the designer, how to pass on the reviewed document revision and who receives findings. Obtain the owner’s approval of the architecture.
- In the kit source repository, write tests for approval, rejection and recovery after interruption first. Tasks without UI changes must make no additional model calls.
- Describe the role and permissions in `.aef/roles/`, `docs/en/roles/` and `HANDOFF.md`. Set assignments in `chain.env` and explain them in `CALIBRATION.md`. Update profile settings and transitions in `route.py`, `workflow_adapters.py` and `workflow_runtime.py`. Check the distribution and test the handoff in a clean installation.
