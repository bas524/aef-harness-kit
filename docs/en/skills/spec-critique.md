# spec-critique

[Russian source](../../../.claude/skills/spec-critique/SKILL.md)

Keep tool-readable field names and values exactly as shown. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Review the intent expressed in a {{PROJECT_NAME}} SDD before coding (Volume IV §5.3). Use for “check the specification,” “is this SDD ready?” or the `critic` stage before `implement`. Restate what is clear and unclear, check that the entity inventory is closed (Standard 5) and that acceptance criteria are complete (Standard 3). Apply default denial and bounded iterations to intent before the author/reviewer pair applies them to the result. A round of text review catches ambiguities earlier and costs less than reviewing a diff.

## Prerequisites

Select `{{SPEC_DIR}}/<NN>-*.md` before implementation. Review the text without reading implementation code, which can hide omissions in the specification.

## Procedure

1. Read the SDD, the intent at the revision in `Намерение:` (intent), and each interface contract at its pinned `product-kb:contracts/<file>@<commit>` revision. Read every requirement's source at its revision and fragment, plus `{{BEHAVIOR_REFERENCE}}`. Use the contract to check the interface. Exclude the counterpart's SDD (Volume IV §5.3).
2. Explain in your own words the purpose, observable semantics and scope you understood.
3. List each point you could not understand. Quote the text and ask a machine-readable question with a closed set of options including `other`, plus `answer_goes_to`. By default, treat anything you cannot understand as an underspecification in the SDD. Resolve disputed questions in step 8.
4. Check that `Entity inventory` is present, nonempty and machine-readable. Each row needs an ID and a `Kind` in `{{ENTITY_KINDS}}`. Flag open-ended wording (Standard 5).
5. Check the mapping in both directions between each requirement in `Acceptance Criteria`, its scenario and `Test:` (`{{TEST_ID_FORMAT}}`). Run `python3 .claude/chain/trace.py sdd <SDD>`. It checks that `Problem` starts with `Источник: <id>@<revision>` (source) and contains exactly one `Компонент:` (component, Standard 6), that each requirement has `ID:` and `Источник:`, and that each scenario has `Test:`. As critic, read the cited passages yourself. Read `repo:` sources in the component Git repository and `product-kb:` sources in `{{PRODUCT_KB}}` at the specified commits and fragments. Include the log in `evidence`. Record this independent review in `critic.json` with your `provenance.model`. The critic must differ from the implementation author.
6. Check the interface contract for consistent naming, format and error semantics. The SDD may state the other side's obligations only through its contract. If the contract lacks needed behavior or permits two interpretations, ask a question with `answer_goes_to: "contract:<file>"`. The answer enters the contract through the architecture approval decision (Утверждение архитектуры).
7. Check that `Stop-conditions` is nonempty and covers the ambiguities you found (Standard 2). Applicable NFRs belong in `Acceptance Criteria` with IDs, measurement conditions, scenarios and tests. Reference them from stop conditions without copying thresholds. For `partial` follow “Ограниченный допуск” (limited admission) in [HANDOFF.md](../chain/HANDOFF.md). In the `spec-critic` role assess each requirement and the set against Standard 7's six criteria. Record the revision, scope, conclusion and questions in the existing report.
8. Resolve open disputes (Volume IV §5.3) listed by `python3 .claude/chain/critic_dispute.py list <task>`. Read the original question and the cited passage of the current SDD. Enter `answered`, `gap` or `unresolved` with reasons for each in `dispute_decisions` using the `spec-critic` role format. An author's citation alone cannot close a question.

## Handoff verdict (Volume IV §5.2)

```text
status:    criticized
verdict:   clean | partial | needs-work | critical
questions: [ { id, quote, question, options: [..., "other"], answer_goes_to }, ... ]
```

- `clean` requires empty `questions`. The router starts the implementation author.
- `partial` requires verification that `allowed` is independent, that the questions match `blocked` and that `admission` contains the SHA-256 digest of the orchestrator's declaration.
- For `needs-work` the orchestrator answers each question by editing the SDD section named in `answer_goes_to` (Law 1). A chat reply leaves the recorded question open. A `contract:` question awaits architecture approval of the contract (Утверждение архитектуры). A new agent with fresh context conducts the next round (Standard 13).
- Escalate `critical` immediately to the `Owner`.

See [CALIBRATION.md](../chain/CALIBRATION.md) for the round limit. The critic reads the specification and names missing decisions. Design choices and SDD edits belong to the orchestrator. Code review belongs to `cross-model-review`.
