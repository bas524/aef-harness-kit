# Decision to pilot with an incomplete harness

[Russian source](../../../openspec/schemas/aef/templates/support/pilot-exception.md)

Create the decision record from the Russian source form linked above. This English reference explains the fields and provides examples. The source and this reference use double braces for project slots. Substitute configured values before running examples.

Standard 16 is mandatory for regular work. A limited exception allows a Phase 0–1 pilot at autonomy levels R1–R2 (Volume III, Standard 16, Appendix E, “Minimum slice”). The engineering team lead makes the Risk Acceptance decision under Standard 4. Items 1, 3 and 4 remain mandatory. If any is missing, this record cannot authorize launch. A pilot running under exception does not pass Standard 16. Record admission separately from compliance.

Copy the inclusive end date into `PILOT_UNTIL` in `chain.env`. It is interpreted in UTC. Before a new launch on the following UTC day the router stops the chain with `PILOT-EXPIRED`. If the slot differs from the record, it stops with `PILOT-RECORD-MISMATCH`. To extend the pilot, make a new decision record first, then copy its end date into the slot. Editing the slot alone cannot extend admission.

The router checks the record file, end-date agreement and the structure of two sections. A missing plan, unfilled required field, duplicate section or duplicate field gives `PILOT-PLAN-INCOMPLETE`. An invalid assessment date or one after the end date gives `PILOT-PLAN-BAD-DATE`. An incomplete review record or a result other than positive gives `PILOT-PLAN-UNREVIEWED`. Structural checks cannot establish the plan's substance, signer authority or that a review took place. Before launch, a human verifies the signers' authority, plan contents and whether the task fits the pilot.

## Filling the record

The router reads `## План оценки` (evaluation plan) and `## Проверка плана` (plan review). Preserve the heading levels, names, field names and `- **Поле:** значение` line structure (“Field: value”). Each field and section occurs once. Keep the value on the same line. Replace the whole prompt, including angle brackets. A detailed calculation can be a linked document. When unit cost is unused, enter `не используется`. Write dates as `YYYY-MM-DD`. The router accepts dates bare or in backticks. Follow the source form and put the end date in backticks. For `Результат` use only `положительный` (positive) or `отрицательный` (negative). Put explanations in `Замечания` (remarks). The router ignores fenced code and HTML comments. An unclosed fence or comment stops launch.

| Source field | What to enter in the decision record |
|---|---|
| `Решение принял:` | `<full name>`, engineering team lead who made the decision. |
| `Перечень отсутствующих пунктов подтвердил:` | `<full name>`, agent platform owner who confirmed the list of missing items. |
| `Дата решения:` | `<YYYY-MM-DD>`, decision date. |
| `Дата окончания:` | `<YYYY-MM-DD>`, end date. The canonical record uses a single line with this label and a backtick-quoted date. |

## Отсутствующие пункты Стандарта 16

**Missing Standard 16 items.** Items 1, 3 and 4 (model proxy, isolation and logging) are required even in a pilot.

| Item | Missing capability | Compensating measure in the pilot |
|---|---|---|
| <2 / 5 / 6 / 9> | <what is missing> | <compensation> |

## Граница пилота

**Pilot scope.**

| Source field | What to enter in the decision record |
|---|---|
| `Компонент:` | `{{COMPONENT}}`, the component included. |
| `Объём задач:` | `<list of SDDs or number of tasks>`. |
| `Уровни автономности:` | R1–R2 only. R3 is excluded. |

## План оценки

**Evaluation plan.** Write this before launch (Appendix E, “Pilot cost and evaluation”). Fill every field. Only the acceptable unit cost can be explicitly unused. The router treats an empty value or a remaining angle-bracket prompt as unfilled. The organization chooses the numbers.

| Source field | What to enter in the decision record |
|---|---|
| `Метрики и базовая линия:` | Metrics and baseline, for example mean cycle time for class N tasks, using the last 40 tasks as a baseline. |
| `Окно и единица наблюдения:` | Observation window and unit, for example completed tasks of one class and size observed over the pilot period. |
| `Выборки и условия сопоставимости:` | Samples and comparability conditions. Specify what is compared and under what conditions the samples are comparable. |
| `Порог результата:` | Minimum practically meaningful effect, for example at least a 15% reduction. |
| `Достаточность данных:` | Sufficiency of data, for example at least 30 completed pilot tasks. |
| `Дата оценки:` | Assessment date, `YYYY-MM-DD`, on or before the end date. The extension decision uses the result. |
| `Бюджет пилота:` | Pilot budget, including amount and full-cost categories it covers. |
| `Допустимая стоимость единицы результата:` | Acceptable cost per unit of result, or the literal `не используется`. |
| `Критерий экономического итога:` | Economic criterion defining when the total cost is acceptable. |
| `Ответственный за оценку:` | Given name and surname of the person responsible for evaluation. |
| `Если к дате оценки результата нет:` | Action if there is no result by the assessment date, such as stopping or setting a new date through a new decision. |

## Проверка плана

**Plan review.** Before admission, the engineering team lead checks that the metrics can be compared with the baseline and that data sufficiency and stop conditions are unambiguous. A recorded positive review is required. Review again if the plan changes or the pilot is extended. Provide a reviewer identifier that unambiguously identifies the employee in your organization and the date on which substantive review was completed.

| Source field | What to enter in the decision record |
|---|---|
| `Проверил:` | `<employee identifier and full name>`, engineering team lead who reviewed the plan. |
| `Дата проверки:` | Review completion date in `YYYY-MM-DD` format. |
| `Результат:` | Review result, `положительный` or `отрицательный`. |
| `Замечания:` | Any remarks. |

## Что действует и в пилоте

**Rules that still apply.**

- The router stops the chain for a change outside `target_files` (Standard 18).
- The human named in the SDD's `Owner` accepts the outcome and runs the checks personally (Standard 15).
- Critical architecture, security and release decisions require independent verification (Standards 12–13). Exclude the task if it cannot be provided.

## Итог оценки

**Assessment outcome.** Complete this section after evaluation. The router does not parse it. By the planned date record the result, or that none is ready, and the action prescribed by the plan. Evaluation may finish after admission expires. Agent work resumes only after a new recorded extension decision. Record negative and inconclusive outcomes as well as positive ones. Record why the pilot stopped separately from the comparison result.

| Source field | What to enter in the decision record |
|---|---|
| `Исход сравнения:` | Comparison outcome. Effect found, effect absent, or insufficient data. |
| `Экономический итог:` | Economic outcome. Criterion met, unmet, or undetermined. |
| `Причина остановки, если пилот остановлен:` | Reason for stopping, such as missing the threshold, budget, violation, or another reason. |
| `Измерения:` | Links to measurements. |
| `Решение руководителя инженерной команды:` | Engineering team lead's decision on next steps. |

## Продление

**Extension.** Complete this section only in a new record. Base a new decision on the recorded result of the previous period, including an “insufficient data” outcome. Set a new date, a new bounded task scope and a freshly reviewed evaluation plan. This authorizes a further pilot period only. Work stops after expiry until a new record exists, irrespective of evaluation status. Admission ends on transition to Phase 2 regardless of date. Before launching Phase 2 tasks, the agent platform owner must confirm compliance with items 1–6 and 9.

| Source field | What to enter in the decision record |
|---|---|
| `Предыдущая запись:` | Path to the previous record. |
| `Итог оценки предыдущего периода:` | Link to the `Итог оценки` section of the previous record. |
