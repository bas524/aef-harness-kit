#!/usr/bin/env python3
"""Guided terminal tour of a fresh, checked Appendix J run."""
import argparse
from collections import Counter
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import shutil


def terminal_table(rows, width):
    headings = rows[0]
    sizes = [max(len(row[i]) for row in rows) for i in range(len(headings))]
    available = width - 3 * len(headings) - 1
    minimum = [min(9, size) for size in sizes]
    if sum(minimum) > available:
        # At phone-sized widths keep each value beside its own label.
        cards = []
        for row in rows[1:]:
            fields = [textwrap.fill(f"{key}: {value}", width, subsequent_indent="  ")
                      for key, value in zip(headings, row)]
            cards.append("\n".join(fields))
        return ("\n" + "─" * width + "\n").join(cards)
    while sum(sizes) > available:
        i = max(range(len(sizes)), key=lambda i: sizes[i] - minimum[i])
        sizes[i] -= 1

    def rule(left, joint, right):
        return left + joint.join("─" * (size + 2) for size in sizes) + right

    output = [rule("┌", "┬", "┐")]
    for n, row in enumerate(rows):
        if n:
            output.append(rule("├", "┼", "┤"))
        cells = [textwrap.wrap(cell, size, break_on_hyphens=False) or [""]
                 for cell, size in zip(row, sizes)]
        for line in range(max(map(len, cells))):
            values = [(cell[line] if line < len(cell) else "").ljust(size)
                      for cell, size in zip(cells, sizes)]
            output.append("│ " + " │ ".join(values) + " │")
    output.append(rule("└", "┴", "┘"))
    return "\n".join(output)


def terminal_markdown(text, width):
    lines = text.splitlines()
    output = []
    i = 0
    fenced = False
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("```"):
            fenced = not fenced
        if (not fenced and line.startswith("|") and i + 1 < len(lines)
                and re.fullmatch(r"\|(?:\s*:?-+:?\s*\|)+", lines[i + 1])):
            headings = [c.strip() for c in line.strip("|").split("|")]
            rows = [headings]
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip("|").split("|")]
                if len(cells) != len(headings):
                    break
                rows.append(cells)
                i += 1
            output.append(terminal_table(rows, width))
        else:
            output.append(line)
            i += 1
    return "\n".join(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=("ru", "en"), default="ru")
    parser.add_argument("--all", action="store_true", help="print all steps without pausing")
    parser.add_argument("--step", type=int, default=1, choices=range(1, 13), help="first step to display")
    args = parser.parse_args()

    def tr(ru, en):
        return ru if args.lang == "ru" else en

    base = Path(tempfile.mkdtemp(prefix="aef-appendix-j-"))
    project = base / "usage-billing"
    kb = base / "usage-billing.kb"
    handoff = project / "handoffs/0031"
    logs = handoff / "logs"
    sdd = project / "docs/spec/0031-daily-rating.md"
    tests = project / "tests/rating_test.py"
    src = project / "src/daily_rating.py"
    fact = project / "openspec/specs/rating/spec.md"

    print(tr("Приложение J · Стенд создаёт и проверяет учебный проект…",
             "Appendix J · Building and checking a fresh sample project…"), flush=True)
    transcript = base / "run.log"
    with transcript.open("w") as output:
        run = subprocess.run(["bash", str(Path(__file__).with_name("run.sh")), "--check", str(project)],
                             stdout=output, stderr=subprocess.STDOUT)
    if run.returncode:
        sys.exit(tr("Стенд остановился. Журнал: ", "Run failed. See ") + str(transcript))

    def git(repo, *cmd):
        return subprocess.check_output(["git", "-C", str(repo), *cmd], text=True).strip()

    def matching(path, *terms):
        return "\n".join(line for line in path.read_text().splitlines() if any(term in line for term in terms))

    # Show historical revisions for earlier steps, before later decisions entered the SDD.
    first = git(project, "rev-list", "--max-parents=0", "HEAD")
    initial = git(project, "show", first + ":docs/spec/0031-daily-rating.md")
    adr_ref = re.search(r"ID: RATING-5\nИсточник: product-kb:(.+?)@([0-9a-f]{40})#решение", fact.read_text())
    adr = kb / adr_ref[1]
    log = handoff / "chain.log"
    intent = kb / "intents/ИНТ-9.md"
    contract = kb / "contracts/charge.md"
    questions = project / "docs/reviews/0031.critic-1.md"
    brief = project / "docs/reviews/0031.brief.md"
    events = [line.split(" | ", 1)[-1].split()[0] for line in log.read_text().splitlines() if line.strip()]
    counts = Counter(events)
    stages = [
        (tr("Зачем менять оплату", "Why change billing"),
         tr("Клиент платит подписку. Бизнес хочет брать плату за фактическое хранение. INT уже подготовлен.",
            "Customers pay a subscription. The business wants to bill for actual storage. The INT is provided."),
         intent.read_text().split("## Цель\n", 1)[1].split("\n## ", 1)[0].strip(), [intent]),
        (tr("Граница задачи", "Scope of the change"),
         tr("В книге владелец уточняет границу задачи. На стенде его ответ уже записан в разделе «Ограничения» того же ИНТ-9.",
            "In the book, the owner clarifies the scope. The example starts with that decision recorded in the Constraints section of the same INT."),
         intent.read_text().split("## Ограничения\n", 1)[1].split("\n## ", 1)[0].strip(), [intent]),
        (tr("Два сервиса и один контракт", "Two services share one contract"),
         tr("usage-rating считает плату, billing списывает деньги. Здесь выполняется работа только первого сервиса.",
            "usage-rating calculates charges and billing debits accounts. This run covers the first service."),
         intent.read_text().split("## Декомпозиция", 1)[1].strip() + "\n\n" + matching(contract, "charge_id")[:500], [intent, contract]),
        (tr("Первая SDD", "The first SDD"),
         tr("В первой редакции обещано одно начисление за сутки. Что произойдёт при смене тарифа в полдень?",
            "The first revision promises one daily charge. What if the price changes at noon?"),
         git(project, "log", "-1", "--format=%h %s", first) + "\n" +
         "\n".join(line for line in initial.splitlines() if "одно начисление" in line), []),
        (tr("Вопросы критика", "Critic questions"),
         tr("Условный критик находит пробел в контракте. Настоящий маршрутизатор регистрирует спор об округлении.",
            "The simulated critic finds the gap. The real router records the dispute about rounding."),
         matching(log, "CRITIC verdict=needs-work", "DISPUTE spec="), [questions]),
        (tr("Критерии раньше кода", "Tests before code"),
         tr("Теперь каждый тарифный интервал даёт отдельное начисление. Три теста уже есть, реализации ещё нет.",
            "Each tariff interval now has its own charge. Three tests exist before implementation."),
         (logs / "criteria-before-code.log").read_text(), [logs / "criteria-before-code.log"]),
        (tr("Остановка и решение владельца", "Pause for an owner decision"),
         tr("Счётчик отдаёт ГБ, тариф задан за ГиБ·ч. Ответ владельца имитируется. ADR и ссылка на его коммит настоящие.",
            "The meter reports GB, the tariff uses GiB-hours. The owner is simulated. The ADR and its pinned commit are real."),
         matching(log, "PAUSED spec=", "RESUME spec=") + "\n" + git(kb, "log", "-1", "--format=%h %s", adr_ref[2]) +
         "\n" + matching(sdd, "product-kb:adr/0016", "ID: RATING-5"),
         [adr, sdd, logs / "conversion-before-code.log"]),
        (tr("Код и повторный запуск тестов", "Code and a separate test run"),
         tr("За 24 часа хранения 1 ГБ ожидаем 2235 копеек. Два отдельных запуска проверяют одну реализацию. Роли имитируются.",
            "One GB for 24 hours should cost 2235 kopecks. Two separate runs check the same code. The roles are simulated."),
         (logs / "review-verify.log").read_text() + (logs / "review-trace.log").read_text(),
         [src, tests, logs / "verify.log", logs / "review-verify.log", logs / "duration.log"]),
        (tr("Объяснение для приёмки", "Explanation for acceptance"),
         tr("Владелец может проверить правило пересчёта и выбрать сценарий для повторной проверки.",
            "The owner can inspect the conversion rule and choose a scenario to repeat."),
         brief.read_text(), [brief, handoff / "product-delta.md"]),
        (tr("Принятая спецификация", "Accepted capability specification"),
         tr("Решение о приёмке условное. Архиватор действительно перенёс четыре требования с источниками и тестами.",
            "Acceptance is simulated. The archiver really transferred four requirements, their sources and tests."),
         matching(fact, "ID: RATING-", "product-kb:adr/0016", "test_decimal_gb_conversion") + "\n" +
         matching(logs / "openspec-archive.log", "требований: 4"), [fact, logs / "openspec-archive.log", handoff / "knowledge-task.md"]),
        (tr("После включения: двойное списание", "After rollout: a duplicate debit"),
         tr("Эту часть рассказывает книга. Промышленного включения и запуска billing на стенде нет. Контракт содержит идентификатор начисления.",
            "The book follows the release into production. The stand does not deploy billing. The contract records the charge ID."),
         matching(contract, "charge_id")[:650], [contract]),
        (tr("Что показал этот прогон", "What this run demonstrates"),
         tr("Это события текущего запуска. Модели не вызывались. Нагрузочный замер синтетический.",
            "These event counts come from this run. No models were called. The load measurement is synthetic."),
         "  ".join(f"{tag}: {counts[tag]}" for tag in ("SEEN", "DISPUTE", "PAUSED", "RESUME", "HUMAN-GATE")) +
         "\n" + git(project, "log", "--oneline", "-4"), [log, transcript]),
    ]
    print(tr("Файлы прогона: ", "Run files: ") + str(base), flush=True)
    i = args.step - 1
    while i < len(stages):
        title, description, evidence, files = stages[i]
        width = max(1, min(110, shutil.get_terminal_size().columns - 2))
        print("\n" + "─" * width + f"\n◆ {i + 1:02}/{len(stages)}  {title}\n" + "─" * width)
        print(textwrap.fill(description, width) + "\n")
        print(terminal_markdown(evidence.rstrip(), width))
        for n, path in enumerate(files, 1):
            print(f"  [{n}] {path.relative_to(base)}")
        if args.all:
            i += 1
            continue
        hint = tr("Введите номер файла из списка и нажмите Enter.", "Type a file number from the list and press Enter.")
        if len(files) == 1:
            hint = tr(f"Чтобы открыть {files[0].name}, введите 1 и нажмите Enter.",
                      f"To open {files[0].name}, type 1 and press Enter.")
        if files:
            print("\n" + textwrap.fill(hint, width))
        print(tr("Enter — следующий шаг · b — назад · q — выход",
                 "Enter — next step · b — back · q — quit"))
        if i == 7:
            print(tr("r и Enter — запустить тест перевода гигабайтов в гибибайты.",
                     "Type r and press Enter to run the GB-to-GiB conversion test."))
        try:
            command = input("> ").strip()
            key = command.lower()
        except (EOFError, KeyboardInterrupt):
            break
        file_choices = {alias: path for n, path in enumerate(files, 1)
                        for alias in (str(n), path.name, str(path.relative_to(base)), str(path))}
        if key == "q":
            break
        if key == "b":
            i = max(0, i - 1)
        elif command in file_choices:
            path = file_choices[command]
            content = path.read_text()
            print("\n" + str(path.relative_to(base)) + "\n" + "─" * width)
            print(terminal_markdown(content, width) if path.suffix == ".md" else content)
            try:
                reply = input(tr("\nКонец файла. Enter — вернуться к шагу · q — выйти из показа > ",
                                 "\nEnd of file. Enter — return to this step · q — quit the tour > "))
            except (EOFError, KeyboardInterrupt):
                break
            if reply.strip().lower() == "q":
                break
        elif key == "r":
            command = "import runpy,sys; runpy.run_path(sys.argv[1])['test_decimal_gb_conversion']()"
            subprocess.run([sys.executable, "-IB", "-c", command, str(tests)], cwd=project, check=True)
            print("PASS test_decimal_gb_conversion · 1 GB × 24 h → 2235")
        elif key == "":
            i += 1
        else:
            print(tr("Команда не распознана.", "Unknown command."))
    print(tr("Артефакты сохранены: ", "Artifacts retained: ") + str(base))


if __name__ == "__main__":
    main()
