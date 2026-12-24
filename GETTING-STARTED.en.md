# Set up one component and run your first task

[Русский](GETTING-STARTED.md) · **English** · [Kit guide](README.en.md)

Choose a reversible change with one verifiable outcome. Pick a component, name the person who owns the outcome (the Owner), and describe the behavior they will accept. To try the workflow first, [run the storage billing example](#try-the-workflow-with-a-storage-charge).

## 1. Connect the project

Choose the `product` profile for a product change. The project team records the component and its build and test commands in `PROJECT.md`. During installation, the team enters the applicable commands in the `product` profile in the JSON file named by `WORKFLOW_CONFIG`. In `prepare` and `build`, enter each command as an argument array. For each entry in `checks`, supply `argv` and `requirement_ids`. The controller reads the commands from JSON. It does not expand slots from `PROJECT.md`.

Name the change’s Owner in `proposal.md`. In the JSON file, bind the Owner’s authority and set the profile’s allowed write directories (`write_roots`). On the first call to `aef next`, pass each permitted target file with `--target-file`. Give a reason for each specialist gate that does not apply. If you use a product knowledge repository, check the component entry in `components.yaml` with `trace.py map <component>`. [Project settings in English](PROJECT.en.md)

Get the pinned controller revision, installed role wrappers, isolation adapter, append-only log access, and a way to read the Owner’s original decision from the platform owner. Every run with write access requires an isolated worktree that mechanically restricts writes to the target files. If the harness has yet to be installed, set up these bindings first. Each profile has its own permissions and checks. The producer and reviewer use different models. The reviewer starts with a clean context and runs the checks independently. [Installed protection boundary and adapter contracts](README.en.md#installed-protection-boundary)

Installation links the project README to its working copy of `START-HERE.md`. Fill it in using the [English template reference](docs/en/forms/START-HERE.md). Point readers to the system boundaries, the purpose of its features, domain terms and states that matter for acceptance. For each affected feature, link to the plan, the code and the acceptance outcome. Ask an engineer new to the project to pick one changed feature and follow it from intent to the code on the main branch, its test and the acceptance decision. If they have to ask the team where to look, add a link at the point where they got stuck.

### Clean installation

In the new component directory, set `KIT` to the absolute path of the pinned kit. Set `TASKS_DIR`, `REVIEWS_DIR`, `OPENSPEC_DIR`, and `WORKFLOW_CONFIG` to match the project layout. Example values are `tasks`, `reviews`, `openspec`, and `config/workflow.json`. Run the following block for a first installation in an empty directory.

```bash
schema=openspec/schemas/aef
forms=$schema/templates/support
mkdir -p "$forms" "$TASKS_DIR" "$REVIEWS_DIR" "$OPENSPEC_DIR" "$(dirname "$WORKFLOW_CONFIG")"
cp -R "$KIT/.claude" .
cp "$KIT/PROJECT.md" .
cp "$KIT/$schema/schema.yaml" "$KIT/$schema/metadata.yaml" "$schema/"
for file in proposal.md spec.md design.md tasks.md acceptance.md; do
  cp "$KIT/$schema/templates/$file" "$schema/templates/"
done
for file in adr.md intent.md maintenance-task.md knowledge-task.md pilot-exception.md product-delta.md sdd.md; do
  cp "$KIT/$forms/$file" "$forms/"
done
sed 's|^\[project\]: .*|[project]: PROJECT.md|' "$KIT/$forms/START-HERE.md" > START-HERE.md
if ! grep -Fq '](START-HERE.md)' README.md 2>/dev/null; then
  printf '\n[Start here](START-HERE.md)\n' >> README.md
fi
cp "$KIT/$forms/CONTINUE-HERE.md" "$TASKS_DIR/CONTINUE-HERE.md"
cp "$KIT/$forms/reviews-README.md" "$REVIEWS_DIR/README.md"
cp "$KIT/$forms/openspec-README.md" "$OPENSPEC_DIR/README.md"
cp "$KIT/$forms/workflow.json" "$WORKFLOW_CONFIG"
```

The English reference pages stay in the kit. Make project-specific edits in the working files copied to the component. The installed component has one AEF template directory. OpenSpec reads the five templates directly under `openspec/schemas/aef/templates/`. The additional forms live in `support/`. For example, `intent.md` describes a need shared by several changes, and `sdd.md` supports the earlier file-based workflow.

Fill in the project values in the working files. Use literal assignments in `.claude/chain/chain.env`. Set `WORKFLOW_CONFIG` to the project JSON file you created and `WORKFLOW_STORE` to an absolute path to protected storage outside the worktree. Bind models and wrappers in `chain.env`. Configure the Owner’s authority and the source of decisions in the JSON. If the transport can verify the original chat message, a link to that message is sufficient for the decision. Add the working log directory to `.gitignore`.

### Check model independence

The `workflow.json` template already includes `model_identity`. In this example the producer uses `primary` and all other roles use `secondary`. The corresponding lines in `chain.env` look like this.

```ini
MODEL_PRODUCER=primary
MODEL_CRITIC=secondary
MODEL_REVIEWER=secondary
MODEL_NFR=secondary
MODEL_CONFORMANCE=secondary
MODEL_SECURITY=secondary
MODEL_DOCWRITER=secondary
MODEL_EXPLAINER=secondary
```

In `workflow.json`, each name maps to a model ID and a family.

```json
{
  "model_identity": {
    "different_families": true,
    "bindings": {
      "primary": {"id": "a-1", "family": "a"},
      "primary-alias": {"id": "a-1", "family": "a"},
      "secondary": {"id": "b-1", "family": "b"}
    }
  }
}
```

In `workflow.json`, `primary-alias` names the same model as `primary`. If you assign that alias to the reviewer, the controller blocks the run. With `different_families=true`, the producer and reviewer must use models from different families.

The sample values `a-1`, `b-1`, `a` and `b` pass format validation. Without adapter observations, the controller cannot tell which models actually ran. Enter the actual model IDs and families in `bindings`. Check the names in both files against your project settings. Remove unused names. If some roles need other models, add them using the [binding rules](README.en.md#how-the-controller-checks-models).

The controller checks bindings during installation verification and before execution. If an older configuration lacks this section, add it between sessions, verify the installation again and activate the profile. If the section is missing, `doctor` explains what to add. The old journal remains readable.

Before acceptance, inspect `model_pair` in the `status` output. With `observed`, the adapter confirmed both models across all substantive calls. With `declared`, only the assignment is known for at least one role. Incomplete `model_observation` data from the adapter can leave a silent substitution undetected. A detected mismatch (`conflict`) blocks the result. Resolve the cause and follow the README rules for starting a new cycle.

## 2. Verify the installation and activate the profile

From the component root, run `openspec --version` (this kit revision requires 1.13.1) and `openspec schema validate aef`. Run `python3 .claude/chain/check-placeholders.py` and fill any remaining slots. If the controller still needs to be pinned, the platform owner runs `python3 .claude/chain/aef.py verify --installation --freeze "$CONTROLLER"`, where `CONTROLLER` is a new absolute path outside the worktree. For the following steps, set the same variable to the pinned controller directory.

```bash
PROJECT_ROOT=$(pwd -P)
aef() { python3 "$CONTROLLER/aef.py" --root "$PROJECT_ROOT" "$@"; }
aef doctor --profile product
```

`doctor` shows reasons for stopping and displays the activation card without calling a model. Before a paid run, use the actual wrapper to verify an allowed operation and confirm that it denies a forbidden one. For example, if a read-only role may run only the check command, the wrapper must block another command before execution. Also verify that the role cannot write to a file already modified by the producer.

The Owner confirms the displayed card. Set `SOURCE` to a reference to the original record of that decision. Installation verification runs real probes and a practice task through the project wrappers, which may consume tokens. During the practice task the test harness simulates architecture approval and acceptance of the result. Product work requires both a successful run and the Owner’s own confirmation of the card. Run `activate` with the reference to the Owner’s decision and check the `active` field.

```bash
aef verify --installation --profile product --source "$SOURCE"
aef activate --profile product --source "$SOURCE"
aef doctor --profile product
```

For regular use, meet items 1–6 and 9 of Standard 16 and items 7–8 where applicable. A pilot with an incomplete harness requires a decision specifying its scope and expiry, a reviewed evaluation plan, corporate model access, write isolation, and append-only auditing. The admission conditions apply at every start and resume. See “Условия допуска к пилоту” (pilot admission conditions) in Appendix E of the AEF book, `appendices/adoption-path.md#условия-допуска-к-пилоту`.

## 3. Take a task through to the capability spec

Create a change under `openspec/changes/` using the `aef` schema. Fill in the metadata from `metadata.yaml`. Record the complete intent (INT) in `proposal.md`, confirm its meaning with the Owner, and commit the revision to Git. In `specs/<capability>/spec.md`, record the requirement, a source reference with commit and fragment, a scenario, and `Test:`. Record architecture and rollback in `design.md`. Put the work, autonomy level, and stop conditions in `tasks.md`. The criterion and its independent critique must precede the code. [English schema and metadata reference](docs/en/forms/schema.md)

From the component root, set `CHANGE` to the path of that directory and `TARGET` to the permitted source file path relative to the root. The first `next` submits the task to the critic. `status` shows the current state, its reason, and the next action.

```bash
aef next "$CHANGE" --profile product --target-file "$TARGET"
aef status "$CHANGE"
```

When the workflow is waiting for a decision, read the card. After the Owner responds, run `aef record-decision "$CHANGE" --source "$SOURCE"` with the reference to the original record of this particular decision. Pass the returned `decision_id` to `aef resume "$CHANGE" --decision "$DECISION_ID"`. In the `ready` state, advance one step at a time with `aef next "$CHANGE"`. The independent reviewer receives the revision under review and runs the checks. If `verify` detects a change to the reviewed code, the harness sends the task back for review.

For acceptance, read the `acceptance.md` produced near the end of the workflow and the results of `aef verify "$CHANGE"`. Once the Owner decides, run `record-decision` and `resume` again using that card. Now `aef archive "$CHANGE"` moves the requirements into `openspec/specs/<capability>/spec.md` and the original change bundle into `openspec/changes/archive/`. The harness collects the operational records and evidence. Retrieve them with `aef audit "$CHANGE"`.

### After a process interruption

Run `aef status "$CHANGE"`. In the `interrupted` state run `aef next "$CHANGE"`. The controller checks the outcome by `execution_id`, finishes pending writes and stops before the next step. For an interrupted role, `verify` only retrieves the outcome. Even `resume` cannot authorize a retry if the outcome is unknown. Before dispatching the reviewer, the controller may rerun an isolated check with no recorded outcome. It reuses completed checks.

If the worktree was lost, recreate it at the original path in the same repository. Restore the base revision and local edits. The journal contains the producer’s changed files if the controller saved the outcome. Otherwise you need a backup. The controller only verifies the restored files.

From the component root, set `WORKFLOW_STORE`, `CHANGE` and the producer’s `EXECUTION_ID` in the environment. Add the pinned controller directory to `PYTHONPATH`. This example reads the record without modifying files.

```python
import os
from pathlib import Path
from workflow_journal import Store

store = Store(Path.cwd(), os.environ["WORKFLOW_STORE"], Path(os.environ["CHANGE"]).name)
event, = (ev for ev in store.events()
          if ev["kind"] == "execution-completed"
          and ev["data"]["execution_id"] == os.environ["EXECUTION_ID"])
files = {name[6:]: store.blob(key) for name, key in event["blobs"].items()
         if name.startswith("after/")}
print(sorted(files), event["data"]["deleted"])
```

Check the paths against the authorized targets. Restore the contents from `files` with the original permissions and apply the removals in `deleted`. Stop and investigate any mismatch with the recorded revision.

## Try the workflow with a storage charge

An accountant needs the total storage charge for the day. A customer stored 3 GiB for one hour at 20 cents per GiB-hour, so the charge should be 60 cents. The result line reads `REQ-1: 3 × 20 = 60 cents`. Run the commands below from the **kit root**. You need Git and Python 3.10 or later. The example script creates the `run` directory.

```bash
DEMO=$(mktemp -d)
python3 -B examples/usage-billing/native.py "$DEMO/run" --lang en
git clone --quiet --no-local "$DEMO/run/component" "$DEMO/reader"
cd "$DEMO/reader"
cat openspec/changes/archive/01-feature/proposal.md
cat openspec/specs/feature/spec.md
cat src/feature.py
python3 -B tests/feature.py
cat openspec/changes/archive/01-feature/acceptance.md
```

Find `REQ-1` in the capability spec. Its `Источник:` (“Source”) line points to the original INT revision and the `цель` (“goal”) fragment. Follow `Test: tests/feature.py::test_result` to the executable test. The test calls `daily_charge` from `src/feature.py`. It gets 0 and fails with the original implementation, then gets 60 after the fix. Before acceptance, the controller calls `daily_charge(3, 20)` directly and checks the amount against the requirement. Even if the component test only checks for a positive result, a charge of 59 cents keeps the change open. The example uses local Git, the actual test, the router, and the archiver. Its test harness simulates the installation, role executors, and Owner responses. The product profile qualifies for real work through installation verification in step 2.

## Upgrade an installed copy

Compare `PROJECT.md`, the bindings, and the change history in `.claude/chain/CALIBRATION.md` with the new revision. Finish or explicitly stop the previous session. Save the harness for rollback and record checksums for the historical archives. Apply the selected changes, check the links, and verify the old checksums. An active change migrated to the new format requires a fresh content critique. If the configuration, executors, or controller changes, verify the installation and activate the profile again. Record the revision and local adaptations in the existing section of `CALIBRATION.md`.

For a component using the older file-based chain, open `GETTING-STARTED.md` in the original kit checkout at the revision used to install the component. The legacy revision predates the public GitHub history.

### Stop hooks

Close Claude Code sessions before upgrading. From an ordinary terminal, compare the project settings with the legacy kit template. The block replaces only the unmodified template.

```bash
s=.claude/settings.json
if [ -L .claude ] || [ -L "$s" ] || [ ! -f "$s" ]; then exit 1; fi
if cmp -s "$s" "$KIT/.claude/chain/legacy-settings.json"; then
  replacement=$(mktemp .claude/settings.XXXXXX) || exit 1
  cp "$KIT/.claude/settings.json" "$replacement" && mv -f "$replacement" "$s" || exit 1
elif ! cmp -s "$s" "$KIT/.claude/settings.json"; then
  echo "Review project settings before starting Claude Code" >&2
  exit 1
fi
```

For customized settings, keep project preferences and manually remove the Stop and SubagentStop groups from hooks. Also check .claude/settings.local.json. The pinned controller checks both files before use. The platform owner checks user and organization hooks separately. Finish upgrading and verifying the installation before opening a new Claude Code session. To enable the legacy event-driven workflow, copy the `hooks` section from `.claude/chain/legacy-settings.json` into the project’s `.claude/settings.json`.

### Migrate the previous forms

Migrate between sessions in a saved worktree. Record archive checksums before starting. Set `PREVIOUS_KIT` to the previous pinned kit and `KIT` to the new one. The following block handles only the listed forms. It installs the new revision when the original is a regular file with its previous content. A modified source or occupied destination requires a decision by the installation owner. Use regular project directories without symlinks along the migration paths.

```bash
forms=openspec/schemas/aef/templates/support
mkdir -p "$forms"
for file in adr.md intent.md maintenance-task.md knowledge-task.md pilot-exception.md product-delta.md sdd.md breakdown.md change-brief.md; do
  old=templates/$file
  dest=$forms/$file
  if [ ! -e "$old" ] && [ ! -L "$old" ]; then continue; fi
  if [ -L "$old" ] || [ ! -f "$old" ] || ! cmp -s "$old" "$PREVIOUS_KIT/$old" || [ -e "$dest" ] || [ -L "$dest" ]; then
    printf 'Installation owner decision required for %s\n' "$old"
    continue
  fi
  case "$file" in
    breakdown.md|change-brief.md) rm "$old" ;;
    *) cp "$KIT/$forms/$file" "$dest" && rm "$old" ;;
  esac
done
```

Install missing forms using the clean installation list. Compare the five previous schema templates, `schema.yaml`, and `metadata.yaml` with their versions in the previous kit. Where they match, install the new revision at the same path. Agree on local modifications with the owner. If installation forms were also copied into the component, compare them both with their previous revision and with the corresponding working document. Remove only copies confirmed to be redundant. Preserve completed navigation files, configuration, unrelated files, and archive contents. Update role instructions together with the controller, verify the old checksums, and run installation verification.
