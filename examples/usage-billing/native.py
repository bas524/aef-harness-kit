"""Учебное начисление. Запуск из кита в новом каталоге, без сетевых обращений."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from native_workflow import Fixture, SyntheticExecution, git, meta, put


TEST = """from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from feature import daily_charge


def test_result():
    assert daily_charge(3, 20) == 60, "REQ-1: 3 × 20 = 60 копеек"


if __name__ == "__main__":
    test_result()
"""


# The profile owns this acceptance check. It calls the implementation directly.
CHECK_CHARGE = """import sys
sys.path.insert(0, "src")
from feature import daily_charge

actual = daily_charge(3, 20)
if actual != 60:
    sys.exit(f"REQ-1: expected 60, got {actual}")
"""


def walkthrough(folder, lang="ru", *, grouped=False):
    folder.mkdir()  # Refuse an existing directory, even if empty.
    f = Fixture(folder)
    put(
        f.proposal,
        "# Начисление за хранение\n"
        + meta()
        + """Owner: Owner One

## Цель
Клиент платит за фактическое хранение по тарифу за ГиБ·ч.
## Ограничения
Один компонент рассчитывает сумму в целых копейках. Списание денег вне задачи.
## Критерии успеха
За 3 ГиБ·ч по 20 копеек клиенту начисляется 60 копеек.
## Критерии отмены
Клиенты переходят на фиксированную абонентскую плату.
## Ожидаемый бизнес-эффект
Бухгалтер получает готовую сумму начисления без ручного пересчёта.
## Problem
Компонент: demo
Для счёта бухгалтер вручную умножает объём хранения на тариф.
## Outcome
Компонент возвращает сумму начисления за сутки.
## Constraints
Входы — целые неотрицательные объём и тариф.
## Owner
Owner One
""",
    )
    git(f.root, "add", str(f.proposal))
    git(f.root, "commit", "-qm", "INT: начисление за фактическое хранение")
    revision = git(f.root, "rev-parse", "HEAD")
    f.spec.write_text(
        f"""## ADDED Requirements

### Requirement: Суточное начисление
The system SHALL вычислять сумму в копейках как произведение объёма в ГиБ·ч и тарифа.
ID: REQ-1
Источник: `repo:openspec/changes/01-feature/proposal.md@{revision}#цель`
#### Scenario: Три ГиБ·ч по двадцать копеек
- **WHEN** объём равен 3 ГиБ·ч, тариф равен 20 копейкам за ГиБ·ч
- **THEN** начисление равно 60 копейкам
- Test: tests/feature.py::test_result
"""
    )
    f.design.write_text(
        f.design.read_text().replace(
            "Один обработчик возвращает заданный результат.",
            "Функция daily_charge принимает объём и тариф и возвращает целое число копеек.",
        )
    )
    f.tasks.write_text(
        f.tasks.read_text().replace(
            "Добавить обработчик.", "Рассчитать суточное начисление."
        )
    )
    source = f.root / "src/feature.py"
    put(source, "def daily_charge(volume, rate):\n    return 0\n")
    put(f.root / "tests/feature.py", TEST)
    command = [sys.executable, "-B", "tests/feature.py"]
    profile = f.config["profiles"]["product"]
    profile["write_roots"] = ["src"]
    profile["checks"] = [
        {"requirement_ids": ["REQ-1"], "argv": command},
        {"requirement_ids": ["REQ-1"], "argv": [sys.executable, "-IB", "-c", CHECK_CHARGE]},
    ]
    f.save_config()
    git(f.root, "add", ".")
    git(f.root, "commit", "-qm", "REQ-1: критерий и тест до реализации")
    red = subprocess.run(command, cwd=f.root, capture_output=True, text=True)
    if red.returncode != 1 or "AssertionError: REQ-1" not in red.stderr:
        raise RuntimeError("Исходная реализация должна провалить критерий REQ-1")

    engine = f.engine()
    roles = SyntheticExecution(f, engine)

    def teaching_role(config, argv, request, **kw):
        role = request.get("role")
        if role == "producer":
            put(source, "def daily_charge(volume, rate):\n    return volume * rate\n")
        result = roles.run(config, argv, request, **kw)
        if role == "explainer":
            artifact = Path(json.loads(result["stdout"])["artifact"])
            put(
                artifact,
                "# Приёмка REQ-1\n\nУчебный результат: 3 ГиБ·ч × 20 копеек = 60 копеек. "
                "[Код](../../../src/feature.py) вычисляет сумму. Расчёт проверяет `tests/feature.py::test_result`. "
                "Решения Owner смоделированы.\n",
            )
        return result

    with patch.object(engine, "doctor", return_value={"active": True}), patch(
        "workflow_runtime.run_protected", side_effect=teaching_role
    ):
        engine.next(f.change, target_files=["src/feature.py"])
        roles.approve("architecture")
        if grouped:
            stop = engine.run(f.change)
        else:
            for role in ("producer", "reviewer", "docwriter", "explainer"):
                engine.next(f.change)
                if roles.calls[-1] != role:
                    raise RuntimeError(f"Ожидалась роль {role}")
            stop = engine.status(f.change)
        if stop["state"] != "waiting" or stop["decision_card"]["action"] != "accept":
            raise RuntimeError("Ожидалось решение о приёмке")
        # The two checks already passed before review. Only repeat while budget remains.
        if not stop["quota"]["exhausted"]:
            engine.verify(f.change)
        roles.approve("accept")
        if engine.archive(f.change)["state"] != "complete":
            raise RuntimeError("Учебная задача не завершена")
    git(f.root, "add", "-A", "--", "src/feature.py", "openspec/changes", "openspec/specs")
    git(f.root, "commit", "-qm", "REQ-1: сохранить принятое начисление, архив и спецификацию-факт")
    fact = f.root / "openspec/specs/feature/spec.md"
    if lang == "en":
        print(f"REQ-1: 3 × 20 = 60 cents. Accepted specification: {fact}")
    else:
        print(f"REQ-1: 3 × 20 = 60 копеек. Факт: {fact}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--lang", choices=("ru", "en"), default="ru", help="language of the result line")
    args = parser.parse_args()
    walkthrough(args.folder.resolve(), args.lang)
