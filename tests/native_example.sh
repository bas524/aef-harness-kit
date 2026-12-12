#!/usr/bin/env bash
# NW-14. Проверяем результат по файлам учебного компонента.
set -eu
kit=$(cd "$(dirname "$0")/.." && pwd)
example=$(mktemp -d)
trap 'rm -rf "$example"' EXIT
python3 -B "$kit/examples/usage-billing/native.py" "$example/run" "$@"
git clone --quiet --no-local "$example/run/component" "$example/reader"
cd "$example/reader"
archive=openspec/changes/archive/01-feature
fact=openspec/specs/feature/spec.md
python3 -IB - "$fact" "$archive" <<'PY'
import inspect
import re
import runpy
import sys
import subprocess
from pathlib import Path

fact, archive = map(Path, sys.argv[1:])
assert not Path('openspec/changes/01-feature').exists(), 'Изменение должно быть в архиве'
delta = (archive / 'specs/feature/spec.md').read_text()
text = fact.read_text()
for pattern in (r'^ID: REQ-1$', r'^Источник: .+$', r'^- Test: .+$'):
    lines = re.findall(pattern, delta, re.MULTILINE)
    assert len(lines) == 1 and lines == re.findall(pattern, text, re.MULTILINE), pattern

ref = re.search(r'^Источник: `repo:(.*?)@([0-9a-f]+)#цель`$', text, re.MULTILINE)
assert ref, 'Факт должен ссылаться на цель INT в закреплённой редакции'
source = subprocess.check_output(['git', 'show', ref[2] + ':' + ref[1]])
assert source == (archive / 'proposal.md').read_bytes()
assert '## Цель' in source.decode() and '60 копеек' in source.decode()

explanation = (archive / 'acceptance.md').read_text()
link = re.search(r'\[Код\]\(([^)]+)\)', explanation)
assert link, 'В объяснении отсутствует ссылка «Код»'
code = (archive / link[1]).resolve(strict=True)
assert code == Path('src/feature.py').resolve(), 'Ссылка должна вести к реализации начисления в клоне'

test = re.search(r'^- Test: (tests/feature\.py)::(test_result)$', text, re.MULTILINE)
assert test, 'Сценарий должен указывать исполняемый тест начисления'
module = runpy.run_path(test[1])
assert Path(inspect.getfile(module['daily_charge'])).resolve() == code
module[test[2]]()
PY
