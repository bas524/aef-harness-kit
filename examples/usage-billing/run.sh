#!/usr/bin/env bash
# Пример-проект «оплата хранилища по потреблению» — сквозной пример книги (AEF, Приложение I; образец SDD —
# Приложение H).
#
# Это демонстрация протокола, а не реальный пилот. Модели не запускаются.
#   - Пакеты стадий пишет сценарий, как их написали бы агенты.
#   - Код, тесты и проверки настоящие: тесты исполняются, trace.py и openspec.py validate запускаются,
#     их вывод лежит в logs/.
#   - Замер длительности расчёта синтетический: такой лог помечен «СИНТЕТИЧЕСКИЙ ПРИМЕР».
#   - Решения людей условные: их записи в журнале помечены simulated=true.
#   - chain.log содержит настоящие наблюдения маршрутизатора над этими пакетами. TREE ok подтверждает
#     совпадение отпечатков, но не то, что проверку выполнил агент.
#
# Прогон показывает маршрут одной SDD компонента usage-rating. Он не исполняет составное намерение, работу
# billing, слияние MR, включение списаний и исправление дефекта: эти части сюжета раскрывает текст
# Приложения I. SDD ссылается прямо на полный ИНТ-9. Его декомпозиция, карта компонентов
# и контракт стыка позволяют проверить границы работы двух сервисов.
#
#   bash examples/usage-billing/run.sh            # построить проект во временном каталоге и напечатать журнал
#   bash examples/usage-billing/run.sh <каталог>  # построить в указанном; ни он, ни соседние <каталог>.kb* и .kt не должны существовать
#   bash examples/usage-billing/run.sh --check    # то же, плюс сверка журнала с сюжетом (код 1 — расхождение)
set -euo pipefail
for dep in bash git python3; do
  command -v "$dep" >/dev/null 2>&1 || { echo "нет обязательной зависимости: $dep" >&2; exit 2; }
done
KIT="$(cd "$(dirname "$0")/../.." && pwd)"
CHECK=0; P=""
for a in "$@"; do case "$a" in --check) CHECK=1 ;; *) P="$a" ;; esac; done
[ -n "$P" ] || P="$(mktemp -d)/usage-billing"
P="$(python3 -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$P")"
KB="$P.kb"; KT="$P.kt"
for d in "$P" "$KB" "$KB.remote" "$KT"; do
  if [ -e "$d" ] || [ -L "$d" ]; then echo "путь уже существует: $d" >&2; exit 2; fi
done
gc() { git -c user.email=example@aef -c user.name="$1" "${@:2}"; }

# --- проект ---------------------------------------------------------------------------------------------------
mkdir -p "$P"/{docs/spec,docs/reviews,handoffs/0031/logs,src,tests,bin} "$P/.claude"
cp -R "$KIT/.claude/." "$P/.claude/"
rm -rf "$P/.claude/chain/__pycache__"
# Обёртки моделей — исполняемые файлы в PATH (задача сопровождения M-26); в пробном режиме они не запускаются.
for w in example-critic example-author example-reviewer example-nfr example-knowledge example-explainer; do
  printf '#!/bin/sh\n:\n' > "$P/bin/$w"; chmod +x "$P/bin/$w"
done
printf 'handoffs/\n__pycache__/\n' > "$P/.gitignore"

# Репозиторий знания продукта: удалённый и закрытый на запись клон, как в Приложении H.
git init -q --bare "$KB.remote"
git clone -q "$KB.remote" "$KB" 2>/dev/null
mkdir -p "$KB/functions"
cat > "$KB/functions/ФУНКЦИЯ-021.md" <<'EOF'
# ФУНКЦИЯ-021 Оплата хранилища по потреблению
## Сценарий S1: суточное списание за хранение
WHEN клиент с предоплатным счётом хранил данные в течение суток
THEN в выписке появляется списание за хранение: объём в ГиБ·ч, тариф и сумма
EOF
mkdir -p "$KB/intents" "$KB/contracts"
cat > "$KB/components.yaml" <<'EOF'
components:
  - name: usage-rating
    repo: git@example.invalid:store/usage-rating.git
    spec_dir: docs/spec
  - name: billing
    repo: git@example.invalid:store/billing.git
    spec_dir: docs/spec
EOF
cat > "$KB/intents/ИНТ-9.md" <<'EOF'
# ИНТ-9 Оплата хранилища по потреблению

## Цель
Сейчас клиент платит фиксированную абонентскую плату. Нужно перейти на оплату фактически использованного хранилища.

## Ограничения
В работу входят только предоплатные счета. Постоплата и недостаточный баланс вне этой задачи.
Расчётные сутки — по UTC. Предел расчёта — 10 минут на 100 000 клиентов в согласованном профиле нагрузки.

## Критерии успеха
Клиент хранил 100 ГиБ сутки по одному тарифу. В выписке одно списание на верную сумму с объёмом в ГиБ·ч и тарифом.

## Критерии отмены
Работа отменяется, если начисления и списания нельзя выпустить вместе.

## Ожидаемый бизнес-эффект
Плата соответствует использованному объёму. Клиент может проверить её по выписке.

## Декомпозиция

| Класс | Компонент | ID SDD | Граница задачи | Зависит от |
|---|---|---|---|---|
| SDD | usage-rating | 0031 | начисления за хранение по тарифу | технически: стык «формат начисления» |
| SDD | billing | 0047 | приём начислений и списание с лицевого счёта | технически: стык «формат начисления» |
| задача знания | — | — | перенос принятого описания функции в product-kb | приёмка обеих SDD |
| задача сопровождения | — | — | проверка среды сквозного сценария | — |
EOF
cat > "$KB/contracts/charge.md" <<'EOF'
# Контракт стыка «формат начисления» (ИНТ-9, usage-rating -> billing)

Начисление за сутки: client_id, объём в ГиБ·ч, тариф, сумма в копейках, charge_id. Повтор с тем же charge_id
billing не списывает второй раз.
EOF
python3 - "$KB/intents/ИНТ-9.md" <<'EOF'
from pathlib import Path
from datetime import date
import sys
p = Path(sys.argv[1])
s = p.read_text().replace("## Цель", f"Owner: А. Орлова\nVersion: 1\nReview Date: {date.today()}\nExamples: Критерии успеха\nMachine Readability: Markdown\nCross References: contracts/charge.md\n\n## Цель", 1)
p.write_text(s)
EOF
(cd "$KB" && git add -A && gc "Владелец продукта" commit -qm "ИНТ-9, ФУНКЦИЯ-021, карта компонентов и контракт стыка" \
  && git push -q origin HEAD 2>/dev/null)
KBC="$(git -C "$KB" rev-parse --short HEAD)"
python3 "$P/.claude/chain/kb-readonly.py" lock "$KB" >/dev/null

cat > "$P/.claude/chain/chain.env" <<EOF
WRAPPER_CRITIC="example-critic"; WRAPPER_PRODUCER="example-author"; WRAPPER_REVIEWER="example-reviewer"
WRAPPER_NFR="example-nfr"; WRAPPER_CONFORMANCE="example-nfr"; WRAPPER_SECURITY="example-nfr"
WRAPPER_DOCWRITER="example-knowledge"; WRAPPER_EXPLAINER="example-explainer"
MODEL_CRITIC="model-c"; MODEL_PRODUCER="model-a"; MODEL_REVIEWER="model-r"; MODEL_NFR="model-n"
MODEL_CONFORMANCE="model-n"; MODEL_SECURITY="model-n"; MODEL_DOCWRITER="model-k"; MODEL_EXPLAINER="model-e"
SPECIALIST_GATES="nfr"
SPEC_DIR="docs/spec"; HANDOFF_DIR="handoffs"; REVIEWS_DIR="docs/reviews"; OPENSPEC_DIR="openspec"
TEST_DIR="tests"; REQ_ID_PATTERN="RATING-[0-9]+"
PLATFORM_FILES=".claude/ handoffs/"
PRODUCT_KB_PATH="$KB"
PILOT_UNTIL="—"; PILOT_RECORD="—"
EOF

SDD="docs/spec/0031-daily-rating.md"
cat > "$P/$SDD" <<'EOF'
# 0031 Начисления за хранение по тарифу

## Problem
Источник: product-kb:ИНТ-9@KBC#цель
Намерение: product-kb:ИНТ-9@KBC
Компонент: usage-rating

Клиент платит абонентскую плату, хотя хранит разный объём. Стоимость фактического потребления не считается.

## Outcome
Раз в сутки usage-rating передаёт в billing начисление за хранение по каждому предоплатному клиенту.

## Constraints
- Единица учёта и округление — product-kb:adr/0015-usage-units.md@a41f9c2: ГиБ·ч, сумма каждого начисления до копейки вниз.
- Формат начисления задан стыком ИНТ-9 usage-rating -> billing (product-kb:contracts/charge.md@KBC)
  и не меняется в этой SDD.
- О лицевых счетах, балансах и списаниях usage-rating не знает.

## Architecture
DailyRating читает показания счётчика хранилища и тарифы. Контракт модуля: выход — одно начисление на клиента
за сутки: объём в ГиБ·ч, тариф, сумма в копейках, charge_id.

## Entity inventory
| ID | Вид | Имя | Доменная модель |
|----|-----|-----|-----------------|
| E1 | модуль | DailyRating | — |
| E2 | функция | daily_charges | — |
| E3 | понятие | Начисление | product-kb:domain/НАЧИСЛЕНИЕ |
| E4 | понятие | Тариф | product-kb:domain/ТАРИФ |

## Acceptance Criteria
### Requirement: Суточное начисление
The system SHALL за каждые сутки передавать в billing начисление за хранение по каждому предоплатному клиенту: объём в ГиБ·ч, тариф и сумму в копейках.

ID: RATING-1

#### Scenario: тариф не менялся
- **WHEN** клиент хранил 100 ГиБ сутки по тарифу 5 копеек за ГиБ·ч
- **THEN** одно начисление: 2400 ГиБ·ч, 12000 копеек
- Test: tests/rating_test.py::test_daily_charge

### Requirement: Округление суммы
The system SHALL округлять сумму каждого начисления до копейки вниз по ADR 0015.

ID: RATING-2

#### Scenario: дробная сумма
- **WHEN** стоимость интервала 1234,56 копейки
- **THEN** сумма начисления 1234 копейки
- Test: tests/rating_test.py::test_rounding_down

## Rollback
До включения флага usage_billing начисления не публикуются. Откат — удалить DailyRating.

## Autonomy Level
R2

## Stop-conditions
- Счётчик отдаёт объём в единице, которой нет в ADR 0015.
- Нужно знать баланс или состояние лицевого счёта: это ответственность billing.
- Расчёт за сутки дольше 10 минут.

## Evidence
- handoffs/0031/logs/verify.log

## Owner
- А. Орлова
EOF
# Ссылки вверх закрепляют редакцию знания продукта, прочитанную автором SDD.
python3 - "$P/$SDD" "$KBC" <<'EOF'
from datetime import date
import sys
p, kbc = sys.argv[1], sys.argv[2]
s = open(p, encoding="utf-8").read()
assert s.count("@KBC") == 3
open(p, "w", encoding="utf-8").write(s.replace("@KBC", "@" + kbc))
EOF
python3 - "$P/$SDD" "$KBC" <<'EOF'
from pathlib import Path
from datetime import date
import re, sys
p = Path(sys.argv[1])
s = p.read_text().replace("## Problem", f"Version: 1\nReview Date: {date.today()}\nExamples: Acceptance Criteria\nMachine Readability: Markdown\nCross References: product-kb:ИНТ-9@{sys.argv[2]}\n\n## Problem", 1)
s = re.sub(r"(ID: RATING-[12]\n)", rf"\1Источник: product-kb:ИНТ-9@{sys.argv[2]}#цель\n", s)
p.write_text(s)
EOF
# Исходное поведение учебного компонента: одно нулевое начисление за сутки.
cat > "$P/src/daily_rating.py" <<'EOF'
def daily_charges(client, day, usage, unit, tariffs):
    return [{"quantity_gib_h": 0, "amount_kop": 0, "tariff_name": tariffs[0][2],
             "charge_id": f"{client}:{day}"}]
EOF
(cd "$P" && git init -q && git add -A && gc "А. Орлова" commit -qm "SDD 0031, первая редакция")

# --- помощники ------------------------------------------------------------------------------------------------
H="$P/handoffs/0031"; LOG="$H/chain.log"
route() {
  local rc=0
  (cd "$P" && CHAIN_EXEC=0 PATH="$P/bin:$PATH" python3 .claude/chain/route.py) 2>>"$H/router.stderr" || rc=$?
  if [ "$rc" -ne 0 ]; then echo "маршрутизатор завершился с кодом $rc" >&2; return "$rc"; fi
}
fp() { (cd "$P" && python3 .claude/chain/fingerprint.py); }
# Запись решения человека. В примере решения условные, поэтому каждая помечена simulated=true.
human() { printf '%s | %s simulated=true\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*" >> "$LOG"; }
put() {  # $1 — имя файла в каталоге задачи, стандартный ввод — JSON
  cat > "$H/$1"
}
run_log() {  # $1 — имя лога, остальное — команда; лог — её настоящий вывод, код возврата сохраняется
  local name="$1"; shift
  (cd "$P" && "$@") > "$H/logs/$name" 2>&1
}
check_red_log() {
  local stage="$1" log="$2"
  {
    echo 'FAIL test_daily_charge: AssertionError: объём за сутки: ожидалось 2400 ГиБ·ч, получено 0'
    if [ "$stage" = conversion ]; then
      echo 'FAIL test_decimal_gb_conversion: AssertionError: после перевода ГБ ожидалось 22.351741790771484375 ГиБ·ч, получено 0'
    fi
    echo 'FAIL test_rounding_down: AssertionError: сумма: ожидалось 1234 коп., получено 0'
    echo 'FAIL test_tariff_change: AssertionError: при смене тарифа ожидалось 2 начисления, получено 1'
    if [ "$stage" = conversion ]; then echo '0 passed, 4 failed'; else echo '0 passed, 3 failed'; fi
  } | diff -u - "$log"
}
synthetic_log() { printf 'СИНТЕТИЧЕСКИЙ ПРИМЕР: не вывод реального прогона.\n%s\n' "$2" > "$H/logs/$1"; }

# --- шаг 5. критик, раунд 1 -----------------------------------------------------------------------------------
cat > "$P/docs/reviews/0031.critic-1.md" <<'EOF'
Что я понял: раз в сутки по каждому предоплатному клиенту — одно начисление по тарифу, сумма до копейки вниз.
Что я НЕ понял: Q1 — что начислять, если тариф сменился посреди суток (контракт обещает одно начисление);
Q2 — как округлять сумму, если начислений за сутки несколько.
EOF
run_log trace-sdd-1.log python3 .claude/chain/trace.py sdd "$SDD"
put critic.json <<'EOF'
{"spec":"0031","stage":"critic","status":"criticized","iteration":1,"verdict":"needs-work",
 "sdd_ref":"docs/spec/0031-daily-rating.md","artifact":"docs/reviews/0031.critic-1.md",
 "evidence":["docs/reviews/0031.critic-1.md","handoffs/0031/logs/trace-sdd-1.log"],
 "questions":[
  {"id":"Q1","quote":"Architecture: одно начисление на клиента за сутки","question":"Что начислять, если тариф сменился посреди суток?",
   "options":["A: тариф на начало суток","B: два начисления по часу смены","C: тариф на конец суток","other"],"answer_goes_to":"Acceptance Criteria"},
  {"id":"Q2","quote":"RATING-2","question":"Как округлять сумму, если начислений за сутки несколько?",
   "options":["A: каждое начисление до копейки вниз","B: сумму за сутки до копейки вниз","C: банковское округление","other"],"answer_goes_to":"Acceptance Criteria"}],
 "target_files":[],"provenance":{"model":"model-c","role":"Critic","autonomy":"R2"}}
EOF
route

# --- шаг 5–6. ответ на Q1 правкой SDD, исполняемые критерии до кода, оспаривание Q2 -----------------------------
python3 - "$P/$SDD" <<'EOF'
import sys; p=sys.argv[1]; s=open(p).read()
s=s.replace("Контракт модуля: выход — одно начисление на клиента\nза сутки:",
            "Контракт модуля: выход — по начислению на каждый интервал\nсуток с неизменным тарифом:")
s=s.replace("## Rollback","""### Requirement: Смена тарифа в течение суток
The system SHALL при смене тарифа посреди суток передавать отдельное начисление на каждый интервал с неизменным тарифом.

ID: RATING-3

#### Scenario: смена тарифа в 12:00
- **WHEN** клиент хранил 100 ГиБ сутки, тариф сменился с 5 на 4 копейки за ГиБ·ч в 12:00
- **THEN** два начисления: 1200 ГиБ·ч на 6000 копеек и 1200 ГиБ·ч на 4800 копеек
- Test: tests/rating_test.py::test_tariff_change

## Rollback""",1)
s=s.replace("- Расчёт за сутки дольше 10 минут.","- Расчёт за сутки для 100 000 клиентов дольше 10 минут на стенде нагрузки.")
import re
source = re.search(r"^Намерение: (product-kb:ИНТ-9@[^\n]+)$", s, re.M).group(1) + "#критерии-успеха"
s = s.replace("ID: RATING-3\n", "ID: RATING-3\nИсточник: " + source + "\n")
assert "RATING-3" in s and "интервал\nсуток" in s and "100 000 клиентов" in s
open(p,"w").write(s)
EOF
cat > "$P/tests/rating_test.py" <<'EOF'
"""Исполняемые критерии SDD 0031: RATING-1, RATING-2, RATING-3."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

DAY = "2026-10-11"


def test_daily_charge():        # RATING-1
    from daily_rating import daily_charges
    c = daily_charges("c1", DAY, [100] * 24, "GiB", [(0, "store-std", "Стандарт", 1, "5")])
    assert len(c) == 1
    quantity = c[0]["quantity_gib_h"]
    assert quantity == 2400, f"объём за сутки: ожидалось 2400 ГиБ·ч, получено {quantity}"
    assert c[0]["amount_kop"] == 12000
    assert c[0]["tariff_name"] == "Стандарт"   # имя тарифа идёт через стык, billing тарифов не читает


def test_rounding_down():       # RATING-2
    from daily_rating import daily_charges
    c = daily_charges("c1", DAY, [10] * 24, "GiB", [(0, "store-std", "Стандарт", 1, "5.144")])
    amount = c[0]["amount_kop"]
    assert amount == 1234, f"сумма: ожидалось 1234 коп., получено {amount}"    # 240 ГиБ·ч по 5,144 копейки — 1234,56 копейки


def test_tariff_change():       # RATING-3
    from daily_rating import daily_charges
    c = daily_charges("c1", DAY, [100] * 24, "GiB", [(0, "store-std", "Стандарт", 1, "5"), (12, "store-std", "Стандарт", 2, "4")])
    assert len(c) == 2, f"при смене тарифа ожидалось 2 начисления, получено {len(c)}"
    assert [(x["quantity_gib_h"], x["amount_kop"]) for x in c] == [(1200, 6000), (1200, 4800)]
    assert len({x["charge_id"] for x in c}) == 2
    assert [x["tariff_name"] for x in c] == ["Стандарт", "Стандарт"]   # имя тарифа в каждом начислении


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t(); print(f"PASS {t.__name__}")
        except Exception as e:                       # noqa: BLE001 — отчёт о любом провале
            failed += 1; print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
    print(f"{len(tests) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
EOF
(cd "$P" && git add -A && gc "А. Орлова" commit -qm "SDD 0031: ответ на Q1 (начисление на интервал тарифа), условия замера порога, исполняемые критерии")
# Критерии закоммичены раньше реализации: тесты сейчас красные, реализации ещё нет (Стандарт 3).
if run_log criteria-before-code.log python3 tests/rating_test.py; then
  echo "тесты не должны проходить до реализации" >&2; exit 1
else
  [ "$?" -eq 1 ] || exit 1
fi
check_red_log original "$H/logs/criteria-before-code.log"
python3 "$P/.claude/chain/critic_dispute.py" open 0031 Q2 "Acceptance Criteria, RATING-2: «сумму каждого начисления до копейки вниз»" >/dev/null

# --- шаг 5. критик, раунд 2 -----------------------------------------------------------------------------------
cat > "$P/docs/reviews/0031.critic-2.md" <<'EOF'
Что я понял: при смене тарифа посреди суток — отдельное начисление на каждый интервал.
Попытка Q2-a1: RATING-2 округляет сумму каждого начисления до копейки вниз — ответ дан. Непонятого нет.
EOF
run_log trace-sdd-2.log python3 .claude/chain/trace.py sdd "$SDD"
put critic.json <<'EOF'
{"spec":"0031","stage":"critic","status":"criticized","iteration":2,"verdict":"clean",
 "sdd_ref":"docs/spec/0031-daily-rating.md","artifact":"docs/reviews/0031.critic-2.md",
 "evidence":["docs/reviews/0031.critic-2.md","handoffs/0031/logs/trace-sdd-2.log"],"questions":[],
 "dispute_decisions":[{"attempt":"Q2-a1","decision":"answered","rationale":"RATING-2: сумма каждого начисления до копейки вниз"}],
 "target_files":[],"provenance":{"model":"model-c","role":"Critic","autonomy":"R2"}}
EOF
route

# --- шаг 7. агент-автор останавливается по Stop-conditions ----------------------------------------------------
put producer.json <<'EOF'
{"spec":"0031","stage":"producer","status":"paused","iteration":1,"sdd_ref":"docs/spec/0031-daily-rating.md",
 "artifact":"—","evidence":[],"target_files":["src/daily_rating.py"],
 "question":"счётчик хранилища на стенде отдаёт объём в GB (10^9 байт), в ADR 0015 есть только ГиБ. Переводить или остановиться?",
 "provenance":{"model":"model-a","role":"Producer","autonomy":"R2"}}
EOF
route
# Условное решение владельца сохраняется в настоящем Git-репозитории знания.
ADR="adr/0016-gb-conversion.md"
adr_work="$H/adr-work"
printf '# ADR 0016\n## Целевой набор\n- `%s`\n' "$ADR" > "$H/adr-task.md"
python3 "$P/.claude/chain/kb-task.py" open "$KB" "$adr_work" "$H/adr-task.md" >/dev/null
mkdir -p "$adr_work/adr"
cat > "$adr_work/$ADR" <<EOF
# ADR 0016. Перевод показаний счётчика из ГБ в ГиБ

- Статус: accepted
- Owner: А. Орлова
- Дата: $(date +%F)
- Review Date: $(date +%F)
- Version: 1
- Класс документа: K1
- Examples: 1 ГБ за 24 часа даёт 22,351741790771484375 ГиБ·ч.
- Machine Readability: Markdown
- Cross References: SDD 0031, RATING-5

## Контекст
Счётчик отдаёт десятичные гигабайты, а тариф задан за ГиБ·ч.

## Варианты
Остановить начисление до замены счётчика или переводить его показания при расчёте.

## Решение
Переводить ГБ в ГиБ как объём × 10^9 / 2^30 без промежуточного округления.
Количество байтов известно в обеих единицах, поэтому расчёт можно продолжить.

## Последствия
Округляется только сумма начисления. RATING-5 проверяет объём и сумму через функцию расчёта.
EOF
(cd "$adr_work" && git add -- "$ADR" && gc "А. Орлова" commit -qm "ADR 0016: перевод ГБ в ГиБ")
python3 "$P/.claude/chain/kb-task.py" check "$adr_work" > "$H/logs/adr-scope.log"
git -C "$adr_work" push -q origin HEAD
python3 "$P/.claude/chain/kb-readonly.py" update "$KB" >/dev/null
adr_ref="product-kb:$ADR@$(git -C "$adr_work" rev-parse HEAD)#решение"
python3 - "$P/$SDD" "$adr_ref" "$P/tests/rating_test.py" <<'EOF'
from pathlib import Path
import sys

sdd, ref, tests = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
requirement = f"""### Requirement: Преобразование единицы объёма
The system SHALL переводить ГБ в ГиБ без промежуточного округления.

ID: RATING-5
Источник: {ref}

#### Scenario: счётчик передаёт десятичные гигабайты
- **WHEN** клиент хранит 1 ГБ все 24 часа по тарифу 100 копеек за ГиБ·ч
- **THEN** потребление равно 24 × 10^9 / 2^30 ГиБ·ч, начисление равно 2235 копейкам
- Test: tests/rating_test.py::test_decimal_gb_conversion

"""
text = sdd.read_text().replace("## Constraints\n", f"## Constraints\n- Перевод ГБ в ГиБ: {ref}\n")
text = text.replace("которой нет в ADR 0015.", "которую не описывают ADR 0015 и ADR 0016.")
sdd.write_text(text.replace("## Rollback", requirement + "## Rollback"))
criterion = """def test_decimal_gb_conversion():  # RATING-5
    from decimal import Decimal
    from daily_rating import daily_charges
    charge, = daily_charges("c1", DAY, [1] * 24, "GB", [(0, "store-std", "Стандарт", 1, "100")])
    quantity = charge["quantity_gib_h"]
    assert quantity == Decimal("22.351741790771484375"), f"после перевода ГБ ожидалось 22.351741790771484375 ГиБ·ч, получено {quantity}"
    assert charge["amount_kop"] == 2235


"""
tests.write_text(tests.read_text().replace('if __name__ == "__main__":', criterion + 'if __name__ == "__main__":')
                 .replace("RATING-1, RATING-2, RATING-3.", "RATING-1, RATING-2, RATING-3, RATING-5."))
EOF
(cd "$P" && git add "$SDD" tests/rating_test.py && gc "А. Орлова" commit -qm "SDD 0031: ADR 0016 и критерий RATING-5 до реализации")
if run_log conversion-before-code.log python3 tests/rating_test.py; then
  echo "RATING-5 должен быть красным до реализации" >&2
  exit 1
else
  [ "$?" -eq 1 ] || exit 1
fi
check_red_log conversion "$H/logs/conversion-before-code.log"
# Пакет паузы уходит в архив под новым именем. Метка .routed хранит хеш его содержимого, поэтому повторно
# он не разбирается. Общего механизма возобновления в ките пока нет.
mv "$H/producer.json" "$H/producer.paused-1.json"
human "RESUME spec=0031 stage=producer by=А. Орлова reason=перевод GB в ГиБ внесён в SDD"
# Ответ Owner изменил SDD, а значит и вход разбора: агент-автор возобновляется после нового раунда критика
# (Том IV, §5.3). Без него маршрутизатор остановил бы цепочку на сверке входа (INPUT-CHANGED).
cat > "$P/docs/reviews/0031.critic-3.md" <<'EOF'
Что я понял: счётчик отдаёт GB, перевод в ГиБ без промежуточного округления — решение Owner в Constraints.
Непонятого нет.
EOF
run_log trace-sdd-3.log python3 .claude/chain/trace.py sdd "$SDD"
put critic.json <<'EOF'
{"spec":"0031","stage":"critic","status":"criticized","iteration":3,"verdict":"clean",
 "sdd_ref":"docs/spec/0031-daily-rating.md","artifact":"docs/reviews/0031.critic-3.md",
 "evidence":["docs/reviews/0031.critic-3.md","handoffs/0031/logs/trace-sdd-3.log"],"questions":[],
 "target_files":[],"provenance":{"model":"model-c","role":"Critic","autonomy":"R2"}}
EOF
route

# --- шаг 8. агент-автор, агент-рецензент, шлюз НФТ ------------------------------------------------------------
cat > "$P/src/daily_rating.py" <<'EOF'
"""DailyRating для SDD 0031: суточные начисления за хранение по тарифу, сумма в копейках."""
from decimal import Decimal, ROUND_FLOOR

GIB = 2**30


def to_gib(value, unit):
    """Объём в ГиБ. GB (10^9 байт) переводятся в ГиБ без промежуточного округления (решение Owner)."""
    if unit == "GiB":
        return Decimal(value)
    if unit == "GB":
        return Decimal(value) * 10**9 / GIB
    raise ValueError(f"единицы {unit} нет в ADR 0015")


def round_down_kop(amount):
    """RATING-2: сумма каждого начисления до копейки вниз (ADR 0015)."""
    return int(Decimal(amount).to_integral_value(rounding=ROUND_FLOOR))


def daily_charges(client, day, hourly, unit, tariffs):
    """hourly — объём за каждый из 24 часов; tariffs — [(с часа, tariff_id, имя, версия, копеек за ГиБ·ч)].
    По начислению на каждый интервал суток с неизменным тарифом (RATING-1, RATING-3)."""
    ends = [t[0] for t in tariffs[1:]] + [24]
    out = []
    for (start, tariff, name, version, price), end in zip(tariffs, ends):
        qty = sum(to_gib(v, unit) for v in hourly[start:end])
        out.append({"charge_id": f"{client}:{day}:{start:02d}-{end:02d}:{tariff}v{version}", "client_id": client,
                    "period_start": f"{day}T{start:02d}:00", "period_end": f"{day}T{end:02d}:00",
                    "quantity_gib_h": qty, "tariff_id": tariff, "tariff_name": name,
                    "amount_kop": round_down_kop(qty * Decimal(price))})
    return out
EOF
run_log verify.log python3 tests/rating_test.py
put producer.json <<EOF
{"spec":"0031","stage":"producer","status":"produced","iteration":1,"sdd_ref":"docs/spec/0031-daily-rating.md",
 "artifact":"git diff: src/daily_rating.py","evidence":["handoffs/0031/logs/verify.log"],
 "evidence_summary":"4 passed","target_files":["src/daily_rating.py"],
 "evidence_tree":"$(fp)","provenance":{"model":"model-a","role":"Producer","autonomy":"R2"}}
EOF
route
run_log review-verify.log python3 tests/rating_test.py
run_log review-trace.log python3 .claude/chain/trace.py tests "$SDD" tests --id-pattern 'RATING-[0-9]+'
put reviewer.json <<EOF
{"spec":"0031","stage":"reviewer","status":"approved","iteration":1,"sdd_ref":"docs/spec/0031-daily-rating.md",
 "artifact":"docs/reviews/0031.review.md","evidence":["handoffs/0031/logs/review-verify.log","handoffs/0031/logs/review-trace.log"],
 "evidence_tree":"$(fp)","provenance":{"model":"model-r","role":"Reviewer","autonomy":"R2"}}
EOF
route
synthetic_log duration.log "Условный пример замера: расчёт начислений за сутки для 100 000 клиентов занял 4 мин 12 с на стенде нагрузки. Порог — 10 минут. Это не результат выполненного измерения."
put nfr.json <<EOF
{"spec":"0031","stage":"nfr","status":"approved","iteration":1,"sdd_ref":"docs/spec/0031-daily-rating.md",
 "artifact":"docs/reviews/0031.nfr.md","evidence":["handoffs/0031/logs/duration.log"],
 "evidence_tree":"$(fp)","provenance":{"model":"model-n","role":"Specialist","autonomy":"R2"}}
EOF
route

# --- шаг 9. стадия знания и объяснение ------------------------------------------------------------------------
C="openspec/changes/0031-daily-rating"
mkdir -p "$P/$C/specs/rating"
printf 'schema: spec-driven\ncreated: 2026-10-11\ntask_ref: docs/spec/0031-daily-rating.md\n' > "$P/$C/.openspec.yaml"
cat > "$P/$C/proposal.md" <<'EOF'
# Изменение 0031: начисления за хранение по тарифу

## Зачем
Клиент платит за фактически использованное хранилище: стоимость потребления считается по тарифу (SDD 0031).

## Что меняется
Раз в сутки usage-rating передаёт в billing начисления: по одному на каждый интервал суток с неизменным тарифом,
сумма каждого начисления до копейки вниз.
EOF
# Переносим в дельту проверенные критерии из этой редакции SDD вместе с источниками и Test:.
python3 - "$P/$SDD" "$P/$C/specs/rating/spec.md" <<'EOF'
from pathlib import Path
import sys
sdd, delta = map(Path, sys.argv[1:])
criteria = sdd.read_text().split("## Acceptance Criteria\n", 1)[1].split("\n## ", 1)[0]
delta.write_text("## ADDED Requirements\n\n" + criteria.strip() + "\n")
EOF
cat > "$H/product-delta.md" <<'EOF'
# Продуктовая дельта — 0031
| Функция | Что изменилось | Тип | Требование компонента |
|---|---|---|---|
| product-kb:ФУНКЦИЯ-021 | при смене тарифа посреди суток клиент видит в выписке отдельное списание на каждый интервал | MODIFIED | RATING-3 |
## Целевой набор для задачи знания
- `functions/ФУНКЦИЯ-021.md`
EOF
run_log openspec-validate.log python3 .claude/chain/openspec.py validate 0031-daily-rating
put docwriter.json <<EOF
{"spec":"0031","stage":"docwriter","status":"documented","iteration":1,"sdd_ref":"docs/spec/0031-daily-rating.md",
 "artifact":"$C/","evidence":["handoffs/0031/logs/openspec-validate.log"],
 "target_files":["$C/.openspec.yaml","$C/proposal.md","$C/specs/rating/spec.md"],
 "product_delta":"handoffs/0031/product-delta.md","evidence_tree":"$(fp)",
 "provenance":{"model":"model-k","role":"Producer","autonomy":"R2"}}
EOF
route
cat > "$P/docs/reviews/0031.brief.md" <<'EOF'
Что изменилось: суточные начисления за хранение, при смене тарифа посреди суток — по начислению на интервал (RATING-3, tests/rating_test.py::test_tariff_change).
Неочевидный выбор: GB переводятся в ГиБ без промежуточного округления (ADR 0016, RATING-5, tests/rating_test.py::test_decimal_gb_conversion).
Откат: удалить DailyRating, пока не включён флаг usage_billing. Уже списанное по начислениям откат не возвращает (SDD Rollback).
EOF
put explainer.json <<'EOF'
{"spec":"0031","stage":"explainer","status":"explained","iteration":1,"sdd_ref":"docs/spec/0031-daily-rating.md",
 "artifact":"docs/reviews/0031.brief.md","evidence":["docs/reviews/0031.brief.md","handoffs/0031/logs/openspec-validate.log"],
 "provenance":{"model":"model-e","role":"Producer","autonomy":"R2"}}
EOF
route

# --- рубеж человека: приёмка, перенос дельты в спецификацию-факт, коммит реализации ----------------------------
human "HUMAN-GATE spec=0031 decision=accepted by=А. Орлова checked=RATING-3,RATING-5,Constraints"
run_log openspec-archive.log python3 .claude/chain/openspec.py archive 0031-daily-rating
(cd "$P" && git add -A && gc "А. Орлова" commit -qm "0031: реализация и спецификация-факт (принято на рубеже человека)")

# --- шаг 10. задача знания ------------------------------------------------------------------------------------
cat > "$H/knowledge-task.md" <<'EOF'
# Задача знания — KT-0031
## Целевой набор
- `functions/ФУНКЦИЯ-021.md`
EOF
python3 "$P/.claude/chain/kb-task.py" open "$KB" "$KT" "$H/knowledge-task.md" > "$H/logs/knowledge-task.log" 2>&1
printf 'При смене тарифа посреди суток клиент видит в выписке отдельное списание на каждый интервал (RATING-3).\n' >> "$KT/functions/ФУНКЦИЯ-021.md"
python3 "$P/.claude/chain/kb-task.py" check "$KT" >> "$H/logs/knowledge-task.log" 2>&1

echo "проект: $P"
echo "журнал: $LOG"
cat "$LOG"
[ "$CHECK" = 1 ] || exit 0

# --- сверка журнала с сюжетом -----------------------------------------------------------------------------------
set +e
fail=0
ok()  { echo "  ok   $1"; }
bad() { echo "  FAIL $1"; fail=1; }
# События сюжета в установленном порядке: каждое ищется после предыдущего.
pos=0
expect() {
  local n; n="$(awk -v p="$pos" -v rx="$1" 'NR > p && $0 ~ rx { print NR; exit }' "$LOG")"
  if [ -n "$n" ]; then pos="$n"; ok "$2"; else bad "$2 (нет /$1/ после строки $pos)"; fi
}
expect 'CRITIC verdict=needs-work questions=2 spec=0031'                           "раунд 1: два вопроса, needs-work"
expect 'DISPUTE-OPENED spec=0031 attempt=Q2-a1 question=Q2 source=critic-r1.json'  "оспаривание Q2 зарегистрировано"
expect 'DISPUTE spec=0031 attempt=Q2-a1 decision=answered resolved_by=model-c'      "раунд 2: оспаривание решено новым критиком"
expect 'CRITIC-INPUT spec=0031 digest='                                            "чистый вердикт: вход разбора записан"
expect 'INPUT ok spec=0031 point=producer'                                          "вход разбора совпал перед агентом-автором"
expect 'DISPATCH from=critic/criticized next=Producer'                             "чистый вердикт -> агент-автор"
expect 'PAUSED spec=0031 stage=producer'                                           "агент-автор остановился по Stop-conditions"
expect 'CONSULT reason=PAUSED .*owner=А. Орлова'                                   "вопрос адресован Owner"
expect 'RESUME spec=0031 .* simulated=true'                                        "возобновление — условное решение человека"
expect 'CRITIC-INPUT spec=0031 digest='                                            "ответ Owner изменил SDD: раунд 3 критика, вход записан заново"
expect 'INPUT ok spec=0031 point=producer'                                          "вход разбора совпал перед возобновлённым агентом-автором"
expect 'DISPATCH from=critic/criticized next=Producer'                             "раунд 3 чистый -> агент-автор"
expect 'TREE ok pkg=producer.json'                                                 "свидетельство агента-автора привязано к дереву"
expect 'DISPATCH from=producer/produced next=Reviewer'                             "агент-автор -> рецензент"
expect 'TREE ok pkg=reviewer.json'                                                 "свидетельство рецензента привязано к дереву"
expect 'DISPATCH from=reviewer/approved next=Specialist[(]nfr[)]'                  "рецензент -> шлюз НФТ"
expect 'DISPATCH from=nfr/approved next=DocWriter'                                 "шлюз -> стадия знания"
expect 'PRODUCT-DELTA spec=0031 path=handoffs/0031/product-delta.md'               "продуктовая дельта"
expect 'KNOWLEDGE-ACCEPTED spec=0031'                                              "принятое состояние стадии знания зафиксировано"
expect 'DISPATCH from=docwriter/documented next=Explanation'                       "стадия знания -> объяснение"
expect 'SCOPE ok pkg=explainer.json'                                               "объяснение не меняло файлы стадии знания"
expect 'INPUT ok spec=0031 point=explained'                                         "вход разбора совпал на рубеже приёмки"
expect 'EXPLAINED spec=0031'                                                       "объяснение -> рубеж человека"
expect 'KNOWLEDGE-TASK-NEEDED spec=0031'                                           "напоминание о задаче знания"
expect 'HUMAN-GATE spec=0031 decision=accepted .* simulated=true'                  "приёмка — условное решение человека"
# Неизвестных и отказных событий в журнале быть не должно.
known='SEEN|SCOPE ok|KB ok|EVIDENCE ok|TREE ok|DISPATCH|CRITIC verdict=needs-work|CRITIC-INPUT|CRITIC-ROUND|INPUT ok|CONSULT|DISPUTE-OPENED|DISPUTE spec|PAUSED|RESUME|PRODUCT-DELTA spec|KNOWLEDGE-ACCEPTED|EXPLAINED|KNOWLEDGE-TASK-NEEDED|HUMAN-GATE'
other="$(sed 's/^[^|]*| //' "$LOG" | grep -vE "^($known)" || true)"
[ -z "$other" ] && ok "в журнале только события сюжета" || bad "неожиданные события в журнале: $other"
# Сверяем маршрут по сохранённым артефактам задачи, включая принятую спецификацию.
python3 - "$P" "$KB" "$SDD" <<'PY_CHECK' || bad 'нарушена связь решения, требования и теста RATING-5'
from pathlib import Path
import re
import subprocess
import sys

project, kb = map(Path, sys.argv[1:3])
sdd = (project / sys.argv[3]).read_text()
header = sdd.split("## Problem\n", 1)[1].split("\n## ", 1)[0]
ref = re.search(r"^Источник: product-kb:ИНТ-9@([0-9a-f]{7,40})#цель$", header, re.M)
assert ref, "Источником SDD 0031 должен быть полный ИНТ-9"
def kb_files(rev):
    return subprocess.check_output(["git", "-C", str(kb), "ls-tree", "-rz", "--name-only", rev],
                                   text=True).split("\0")
for rev in (ref[1], "HEAD"):
    paths = kb_files(rev)
    assert "intents/ИНТ-9.md" in paths and not any(path.startswith("requirements/") for path in paths), paths
fact = (project / "openspec/specs/rating/spec.md").read_text()
source = r"product-kb:(adr/0016-gb-conversion\.md)@([0-9a-f]{40})#решение"
for text in (sdd, fact):
    record = re.search(r"^ID: RATING-5\nИсточник: (" + source + r")$", text, re.M)
    assert record, "RATING-5: нет закреплённой ссылки на решение ADR 0016"
    block = text[record.end():].split("\n## ", 1)[0].split("\n### Requirement:", 1)[0]
    assert "- Test: tests/rating_test.py::test_decimal_gb_conversion" in block
    if text == sdd:
        sdd_ref = record[1]
        assert sdd_ref in sdd.split("## Constraints\n", 1)[1].split("\n## ", 1)[0]
    else:
        assert sdd_ref == record[1], "После архивирования изменился источник RATING-5"
adr = subprocess.check_output(["git", "-C", str(kb), "show", record[3] + ":" + record[2]], text=True)
assert "## Решение" in adr
for name in ("verify.log", "review-verify.log"):
    assert "PASS test_decimal_gb_conversion" in (project / "handoffs/0031/logs" / name).read_text().splitlines()
PY_CHECK
# Настоящие проверки дали тот результат, о котором пишут пакеты.
grep -q '^4 passed, 0 failed' "$H/logs/verify.log" && ok "тесты после реализации: 4 passed" || bad "тесты после реализации не прошли"
check_red_log original "$H/logs/criteria-before-code.log" && ok "три причины падения проверены" || bad "неверный исходный прогон"
check_red_log conversion "$H/logs/conversion-before-code.log" && ok "критерий ГБ проверен до реализации" || bad "неверный прогон после ADR"
for f in trace-sdd-1 trace-sdd-2 trace-sdd-3 review-trace openspec-validate; do
  grep -q 'ошибок 0' "$H/logs/$f.log" && ok "$f: валидатор без ошибок" || bad "$f: валидатор нашёл ошибки"
done
grep -q 'правки в пределах целевого набора' "$H/logs/knowledge-task.log" && ok "задача знания в пределах целевого набора" || bad "задача знания вышла за целевой набор"
n_criteria="$(git -C "$P" log --format=%s | grep -n 'исполняемые критерии' | cut -d: -f1)"
n_impl="$(git -C "$P" log --format=%s | grep -n 'реализация и спецификация-факт' | cut -d: -f1)"
[ -n "$n_criteria" ] && [ -n "$n_impl" ] && [ "$n_impl" -lt "$n_criteria" ] && ok "коммит критериев раньше коммита реализации" || bad "порядок коммитов критериев и реализации"
exit "$fail"
