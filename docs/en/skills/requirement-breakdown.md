# requirement-breakdown

[Russian source](../../../.claude/skills/requirement-breakdown/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Use this experimental `analyst` practice for {{PROJECT_NAME}} before the SDD and before the chain starts (Volume IV §5.1). Typical requests include “break down this requirement,” “draft an SDD from the INT,” or “split this epic by component.” Expand a complete intent into a system-level draft covering functions, components, interfaces, draft SDDs and ranked questions. The draft lives in the change package. A human authors the outcome.

## Prerequisites

Start with the complete INT at a specific revision and a scope of work. A separate copy of the business requirement or user story is unnecessary. If scope is missing, continue with the core of the work and make scope the first blocking question.

## Procedure

1. In `proposal.md` record the component boundary and source revision. The human supplies the five INT fields. For a shared intent spanning components, each proposal contains one `Намерение:` (intent) reference to its Git revision and fragment. Propose the interfaces and how to divide the work between components. The human records the agreed decisions in the shared INT. Then check that each package points to the accepted INT revision.
2. Compare the request with the code, active requirements and component map. In `specs/<capability>/spec.md` record added, modified and removed requirements. Give each one an ID, pinned source, scenario and `Test`. Distinguish observations from the code from decisions the human confirmed.
   For the affected feature, check the boundaries, terminology and states relevant to acceptance against the sources in START-HERE. Distinguish the plan in the INT and SDD, the code already on the main branch and the revision accepted by the Owner. If sources disagree, include both links and a question for the owner in the draft.
3. Record the entity inventory, active ADRs and contracts in `design.md`. Submit a new interface for an architecture decision. In `tasks.md` list blocking questions, their recipients, answer options and which work can proceed independently. Ask about boundaries first if scope is unclear.
4. Give the human a link to `proposal.md` and use that path for `artifact` if the project uses a `drafted` packet. After the human confirms the meaning, the critic reviews the package. Normal admission rules apply to dependent work and acceptance of the complete SDD.
